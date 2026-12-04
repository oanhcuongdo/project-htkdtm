from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from enum import StrEnum

from cafeflow.alert_records import AlertType, NormalizedAlertEvidence
from cafeflow.price_alerts import ThresholdStatus


class AlertPriority(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class PriorityMetricField(StrEnum):
    OBSERVED_VALUE = "observed_value"
    DELTA = "delta"
    BUDGET_DELTA_PCT = "budget_delta_pct"
    ABSOLUTE_CHANGE = "absolute_change"
    PERCENTAGE_CHANGE = "percentage_change"


_PRIORITY_RANK: dict[AlertPriority, int] = {
    AlertPriority.LOW: 1,
    AlertPriority.MEDIUM: 2,
    AlertPriority.HIGH: 3,
}

_SUPPORTED_OPERATORS: frozenset[str] = frozenset({"gt", "gte", "lt", "lte"})
_SUPPORTED_METRIC_FIELDS: frozenset[str] = frozenset(field.value for field in PriorityMetricField)


@dataclass(frozen=True)
class PriorityEscalationRule:
    """Explicit threshold escalation condition attached to an AlertTypePriorityRule."""

    metric_field: PriorityMetricField | str
    operator: str
    threshold: Decimal
    unit: str
    priority: AlertPriority
    use_abs: bool = False


@dataclass(frozen=True)
class AlertTypePriorityRule:
    """Explicit priority mapping for a single AlertType (no implicit thresholds)."""

    alert_type: AlertType
    base_priority: AlertPriority
    escalations: tuple[PriorityEscalationRule, ...] = ()


@dataclass(frozen=True)
class PriorityPolicy:
    """Versioned, caller-supplied priority policy across alert types."""

    policy_version: str
    rules: tuple[AlertTypePriorityRule, ...] = ()


@dataclass(frozen=True)
class AlertPriorityResult:
    """Immutable priority resolution outcome without side effects."""

    alert_type: AlertType | None
    priority: AlertPriority | None
    reason_code: str
    policy_version: str | None = None
    base_priority: AlertPriority | None = None
    matched_escalation_count: int = 0
    evaluated_field: str | None = None
    evaluated_value: str | None = None
    evaluated_unit: str | None = None

    def to_dict(self) -> dict[str, str | int | None]:
        return {
            "alert_type": self.alert_type.value if self.alert_type is not None else None,
            "priority": self.priority.value if self.priority is not None else None,
            "reason_code": self.reason_code,
            "policy_version": self.policy_version,
            "base_priority": self.base_priority.value if self.base_priority is not None else None,
            "matched_escalation_count": self.matched_escalation_count,
            "evaluated_field": self.evaluated_field,
            "evaluated_value": self.evaluated_value,
            "evaluated_unit": self.evaluated_unit,
        }


def _policy_version_or_none(policy: PriorityPolicy | None) -> str | None:
    if isinstance(policy, PriorityPolicy) and isinstance(policy.policy_version, str):
        stripped = policy.policy_version.strip()
        if stripped:
            return stripped
    return None


def _non_actionable_result(
    *,
    alert_type: AlertType | None,
    reason_code: str,
    policy_version: str | None = None,
    base_priority: AlertPriority | None = None,
) -> AlertPriorityResult:
    return AlertPriorityResult(
        alert_type=alert_type,
        priority=None,
        reason_code=reason_code,
        policy_version=policy_version,
        base_priority=base_priority,
        matched_escalation_count=0,
    )


def _validate_escalation_rule(rule: PriorityEscalationRule) -> str | None:
    if not isinstance(rule, PriorityEscalationRule):
        return "invalid_policy"

    field_name = (
        rule.metric_field.value
        if isinstance(rule.metric_field, PriorityMetricField)
        else rule.metric_field
    )
    if not isinstance(field_name, str) or field_name not in _SUPPORTED_METRIC_FIELDS:
        return "invalid_policy"

    if not isinstance(rule.operator, str) or rule.operator not in _SUPPORTED_OPERATORS:
        return "invalid_policy"

    if not isinstance(rule.unit, str) or not rule.unit.strip():
        return "invalid_policy"

    if not isinstance(rule.priority, AlertPriority):
        return "invalid_policy"

    if type(rule.use_abs) is not bool:
        return "invalid_policy"

    if type(rule.threshold) is not Decimal or not rule.threshold.is_finite():
        return "invalid_threshold"

    return None


def _build_rule_index(
    policy: PriorityPolicy,
) -> tuple[dict[AlertType, AlertTypePriorityRule] | None, str | None]:
    if not isinstance(policy, PriorityPolicy):
        return None, "invalid_policy"

    if not isinstance(policy.policy_version, str) or not policy.policy_version.strip():
        return None, "invalid_policy"

    if not isinstance(policy.rules, tuple):
        return None, "invalid_policy"

    rules_by_type: dict[AlertType, AlertTypePriorityRule] = {}
    for rule in policy.rules:
        if not isinstance(rule, AlertTypePriorityRule):
            return None, "invalid_policy"
        if not isinstance(rule.alert_type, AlertType):
            return None, "invalid_policy"
        if not isinstance(rule.base_priority, AlertPriority):
            return None, "invalid_policy"
        if not isinstance(rule.escalations, tuple):
            return None, "invalid_policy"
        if rule.alert_type in rules_by_type:
            return None, "invalid_policy"
        for escalation in rule.escalations:
            err = _validate_escalation_rule(escalation)
            if err is not None:
                return None, err
        rules_by_type[rule.alert_type] = rule

    return rules_by_type, None


def _extract_details_map(
    evidence: NormalizedAlertEvidence,
) -> tuple[dict[str, str | int | bool | None] | None, bool]:
    details = evidence.metric.details
    if not isinstance(details, tuple):
        return None, False
    details_map: dict[str, str | int | bool | None] = {}
    for item in details:
        if not isinstance(item, tuple) or len(item) != 2 or not isinstance(item[0], str):
            return None, False
        details_map[item[0]] = item[1]
    return details_map, True


def _resolve_absolute_change_unit(
    evidence: NormalizedAlertEvidence,
    details_map: dict[str, str | int | bool | None],
) -> str | None:
    if details_map.get("change_metric") == "absolute" and evidence.metric.unit:
        return evidence.metric.unit
    record_units = {record.unit for record in evidence.records if record.unit}
    if len(record_units) == 1:
        return next(iter(record_units))
    return None


def _extract_metric_value_and_unit(
    evidence: NormalizedAlertEvidence,
    details_map: dict[str, str | int | bool | None],
    field_name: str,
) -> tuple[object, str | None]:
    if field_name == PriorityMetricField.OBSERVED_VALUE.value:
        return evidence.metric.observed_value, evidence.metric.unit
    if field_name == PriorityMetricField.DELTA.value:
        return evidence.metric.delta, evidence.metric.unit
    if field_name == PriorityMetricField.BUDGET_DELTA_PCT.value:
        if "budget_delta_pct" not in details_map:
            return None, None
        return details_map.get("budget_delta_pct"), "percent"
    if field_name == PriorityMetricField.ABSOLUTE_CHANGE.value:
        if "absolute_change" not in details_map:
            return None, None
        return details_map.get("absolute_change"), _resolve_absolute_change_unit(
            evidence, details_map
        )
    if field_name == PriorityMetricField.PERCENTAGE_CHANGE.value:
        if "percentage_change" not in details_map:
            return None, None
        return details_map.get("percentage_change"), "percent"
    return None, None


def _parse_finite_decimal(raw_value: object) -> Decimal | None:
    if not isinstance(raw_value, str):
        return None
    stripped = raw_value.strip()
    if not stripped:
        return None
    try:
        parsed = Decimal(stripped)
    except (InvalidOperation, ValueError):
        return None
    if not parsed.is_finite():
        return None
    return parsed


def _compare_decimal(value: Decimal, operator: str, threshold: Decimal) -> bool:
    if operator == "gt":
        return value > threshold
    if operator == "gte":
        return value >= threshold
    if operator == "lt":
        return value < threshold
    if operator == "lte":
        return value <= threshold
    raise ValueError(f"Unsupported operator: {operator}")


def _format_decimal_plain(value: Decimal) -> str:
    return str(value)


def resolve_alert_priority(
    evidence: NormalizedAlertEvidence,
    policy: PriorityPolicy | None,
) -> AlertPriorityResult:
    """Resolve AlertPriority purely from NormalizedAlertEvidence and an explicit PriorityPolicy."""
    if not isinstance(evidence, NormalizedAlertEvidence) or not isinstance(
        evidence.alert_type, AlertType
    ):
        return _non_actionable_result(
            alert_type=None,
            reason_code="invalid_evidence",
            policy_version=_policy_version_or_none(policy),
        )

    details_map, details_valid = _extract_details_map(evidence)
    if not details_valid or details_map is None:
        return _non_actionable_result(
            alert_type=evidence.alert_type,
            reason_code="invalid_evidence",
            policy_version=_policy_version_or_none(policy),
        )

    if evidence.status != ThresholdStatus.MET:
        return _non_actionable_result(
            alert_type=evidence.alert_type,
            reason_code="not_actionable",
            policy_version=_policy_version_or_none(policy),
        )

    if policy is None:
        return _non_actionable_result(
            alert_type=evidence.alert_type,
            reason_code="policy_unconfigured",
        )

    rules_by_type, policy_error = _build_rule_index(policy)
    policy_version = _policy_version_or_none(policy)
    if policy_error is not None or rules_by_type is None:
        return _non_actionable_result(
            alert_type=evidence.alert_type,
            reason_code=policy_error or "invalid_policy",
            policy_version=policy_version,
        )

    type_rule = rules_by_type.get(evidence.alert_type)
    if type_rule is None:
        return _non_actionable_result(
            alert_type=evidence.alert_type,
            reason_code="policy_unconfigured",
            policy_version=policy_version,
        )

    base_priority = type_rule.base_priority
    if not type_rule.escalations:
        return AlertPriorityResult(
            alert_type=evidence.alert_type,
            priority=base_priority,
            reason_code="base_priority_applied",
            policy_version=policy_version,
            base_priority=base_priority,
            matched_escalation_count=0,
        )

    matched: list[tuple[int, str, str, Decimal, bool, AlertPriority, Decimal, str]] = []
    for escalation in type_rule.escalations:
        field_name = (
            escalation.metric_field.value
            if isinstance(escalation.metric_field, PriorityMetricField)
            else escalation.metric_field
        )
        raw_value, actual_unit = _extract_metric_value_and_unit(
            evidence, details_map, field_name
        )
        if raw_value is None:
            return _non_actionable_result(
                alert_type=evidence.alert_type,
                reason_code="missing_metric",
                policy_version=policy_version,
                base_priority=base_priority,
            )

        if not isinstance(actual_unit, str) or not actual_unit.strip() or actual_unit != escalation.unit:
            return _non_actionable_result(
                alert_type=evidence.alert_type,
                reason_code="unit_mismatch",
                policy_version=policy_version,
                base_priority=base_priority,
            )

        parsed_value = _parse_finite_decimal(raw_value)
        if parsed_value is None:
            return _non_actionable_result(
                alert_type=evidence.alert_type,
                reason_code="invalid_metric_value",
                policy_version=policy_version,
                base_priority=base_priority,
            )

        compared_value = parsed_value.copy_abs() if escalation.use_abs else parsed_value
        if _compare_decimal(compared_value, escalation.operator, escalation.threshold):
            matched.append(
                (
                    _PRIORITY_RANK[escalation.priority],
                    field_name,
                    escalation.operator,
                    escalation.threshold,
                    escalation.use_abs,
                    escalation.priority,
                    compared_value,
                    actual_unit,
                )
            )

    if not matched:
        return AlertPriorityResult(
            alert_type=evidence.alert_type,
            priority=base_priority,
            reason_code="base_priority_applied",
            policy_version=policy_version,
            base_priority=base_priority,
            matched_escalation_count=0,
        )

    best_rank = max(item[0] for item in matched)
    base_rank = _PRIORITY_RANK[base_priority]
    if best_rank <= base_rank:
        return AlertPriorityResult(
            alert_type=evidence.alert_type,
            priority=base_priority,
            reason_code="base_priority_applied",
            policy_version=policy_version,
            base_priority=base_priority,
            matched_escalation_count=len(matched),
        )

    # Deterministic tie-break independent of rule declaration order
    chosen = min(
        (item for item in matched if item[0] == best_rank),
        key=lambda item: (item[1], item[2], item[3], item[4]),
    )
    return AlertPriorityResult(
        alert_type=evidence.alert_type,
        priority=chosen[5],
        reason_code="escalated_by_policy",
        policy_version=policy_version,
        base_priority=base_priority,
        matched_escalation_count=len(matched),
        evaluated_field=chosen[1],
        evaluated_value=_format_decimal_plain(chosen[6]),
        evaluated_unit=chosen[7],
    )
