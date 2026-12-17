"""Normalize pure alert evaluation results into immutable JSON-safe evidence."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from enum import StrEnum

from django.utils import timezone

from cafeflow.budget_alerts import BudgetAlertResult
from cafeflow.data_quality_alerts import DataCondition, DataKind, DataQualityResult
from cafeflow.price_alerts import (
    PriceChangeResult,
    PriceThresholdEvidence,
    PriceThresholdResult,
    PriceThresholdCrossingResult,
    ThresholdStatus,
)


EVIDENCE_SCHEMA_VERSION = "1.0"
_MAX_BIGINT = 2**63 - 1


class AlertType(StrEnum):
    MARKET_PRICE_THRESHOLD = "market_price_threshold"
    MARKET_PRICE_THRESHOLD_CROSSING = "market_price_threshold_crossing"
    MARKET_PRICE_CHANGE = "market_price_change"
    PROCUREMENT_BUDGET_EXCEEDED = "procurement_budget_exceeded"
    DATA_QUALITY_STALE = "data_quality_stale"
    DATA_QUALITY_MISSING = "data_quality_missing"


class AlertNormalizationError(ValueError):
    """Raised when an alert output or caller context cannot be normalized safely."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class AlertContext:
    plan_id: str | int | None = None
    scenario_id: str | int | None = None
    scenario_revision: int | None = None
    evaluated_at: datetime | None = None
    rule_id: str | None = None
    rule_version: str | None = None


@dataclass(frozen=True)
class AlertTarget:
    target_type: str
    series_id: int | None = None
    series_code: str | None = None
    commodity: str | None = None
    market: str | None = None
    contract_code: str | None = None
    plan_id: str | int | None = None
    scenario_id: str | int | None = None
    scenario_revision: int | None = None
    source_code: str | None = None
    source_name: str | None = None
    stream_kind: str | None = None
    currency_code: str | None = None
    rate_type: str | None = None

    def to_dict(self) -> dict[str, str | int | None]:
        return {
            "target_type": self.target_type,
            "series_id": self.series_id,
            "series_code": self.series_code,
            "commodity": self.commodity,
            "market": self.market,
            "contract_code": self.contract_code,
            "plan_id": self.plan_id,
            "scenario_id": self.scenario_id,
            "scenario_revision": self.scenario_revision,
            "source_code": self.source_code,
            "source_name": self.source_name,
            "stream_kind": self.stream_kind,
            "currency_code": self.currency_code,
            "rate_type": self.rate_type,
        }


@dataclass(frozen=True)
class AlertMetric:
    observed_value: str | None = None
    threshold_value: str | None = None
    operator: str | None = None
    unit: str | None = None
    delta: str | None = None
    details: tuple[tuple[str, str | int | bool | None], ...] = ()

    def to_dict(self) -> dict[str, object]:
        return {
            "observed_value": self.observed_value,
            "threshold_value": self.threshold_value,
            "operator": self.operator,
            "unit": self.unit,
            "delta": self.delta,
            "details": dict(self.details),
        }


@dataclass(frozen=True)
class AlertSourceRecord:
    role: str
    observation_id: int | None
    revision: int | None
    value: str | None
    unit: str | None
    effective_at: str | None
    collected_at: str | None
    source_code: str | None
    source_name: str | None
    source_url: str | None
    run_id: int | None
    raw_document_id: int | None
    content_hash: str | None

    def to_dict(self) -> dict[str, str | int | None]:
        return {
            "role": self.role,
            "observation_id": self.observation_id,
            "revision": self.revision,
            "value": self.value,
            "unit": self.unit,
            "effective_at": self.effective_at,
            "collected_at": self.collected_at,
            "source_code": self.source_code,
            "source_name": self.source_name,
            "source_url": self.source_url,
            "run_id": self.run_id,
            "raw_document_id": self.raw_document_id,
            "content_hash": self.content_hash,
        }


@dataclass(frozen=True)
class AlertLatestRun:
    run_id: int
    status: str
    started_at: str
    collected_at: str | None

    def to_dict(self) -> dict[str, str | int | None]:
        return {
            "run_id": self.run_id,
            "status": self.status,
            "started_at": self.started_at,
            "collected_at": self.collected_at,
        }


@dataclass(frozen=True)
class NormalizedAlertEvidence:
    """Immutable, JSON-safe alert evidence; is_actionable does not imply event persistence."""

    schema_version: str
    alert_type: AlertType
    rule_id: str | None
    rule_version: str | None
    status: ThresholdStatus
    reason_code: str
    is_actionable: bool
    evaluated_at: str | None
    target: AlertTarget
    metric: AlertMetric
    records: tuple[AlertSourceRecord, ...] = ()
    latest_run: AlertLatestRun | None = None
    missing_context: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": self.schema_version,
            "alert_type": self.alert_type.value,
            "rule_id": self.rule_id,
            "rule_version": self.rule_version,
            "status": self.status.value,
            "reason_code": self.reason_code,
            "is_actionable": self.is_actionable,
            "evaluated_at": self.evaluated_at,
            "target": self.target.to_dict(),
            "metric": self.metric.to_dict(),
            "records": [record.to_dict() for record in self.records],
            "latest_run": self.latest_run.to_dict() if self.latest_run is not None else None,
            "missing_context": list(self.missing_context),
        }


def _is_positive_id(value: object) -> bool:
    return type(value) is int and 0 < value <= _MAX_BIGINT


def _clean_text(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    stripped = value.strip()
    return stripped or None


def _clean_identifier(value: object, name: str) -> str | int | None:
    if value is None:
        return None
    if _is_positive_id(value):
        return value
    if isinstance(value, str) and value.strip():
        return value.strip()
    raise AlertNormalizationError("invalid_context", f"{name} must be a positive int or non-empty string.")


def _format_decimal(value: Decimal | None) -> str | None:
    if value is None:
        return None
    if not isinstance(value, Decimal) or not value.is_finite():
        raise AlertNormalizationError("non_finite_value", "Decimal values in alert evidence must be finite.")
    return str(value)


def _format_date_or_datetime(value: date | datetime | None) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        if timezone.is_naive(value):
            raise AlertNormalizationError("invalid_evaluation_time", "Datetime values must be timezone-aware.")
        return value.isoformat()
    if type(value) is date:
        return value.isoformat()
    raise AlertNormalizationError("invalid_evaluation_time", "Expected date or timezone-aware datetime.")


def _format_timedelta_seconds(value: timedelta) -> str:
    total_us = ((value.days * 86400) + value.seconds) * 1_000_000 + value.microseconds
    return str(Decimal(total_us).scaleb(-6))


def _validated_context(context: AlertContext | None) -> AlertContext:
    if context is None:
        return AlertContext()
    if not isinstance(context, AlertContext):
        raise AlertNormalizationError("invalid_context", "context must be an AlertContext instance.")
    plan_id = _clean_identifier(context.plan_id, "plan_id")
    scenario_id = _clean_identifier(context.scenario_id, "scenario_id")
    if context.scenario_revision is not None and not _is_positive_id(context.scenario_revision):
        raise AlertNormalizationError("invalid_context", "scenario_revision must be a positive integer.")
    if context.evaluated_at is not None and (
        not isinstance(context.evaluated_at, datetime) or timezone.is_naive(context.evaluated_at)
    ):
        raise AlertNormalizationError("invalid_evaluation_time", "context.evaluated_at must be timezone-aware.")
    for field_name, raw_val in (("rule_id", context.rule_id), ("rule_version", context.rule_version)):
        if raw_val is not None and (not isinstance(raw_val, str) or not raw_val.strip()):
            raise AlertNormalizationError("invalid_context", f"{field_name} must be a non-empty string.")
    return AlertContext(
        plan_id=plan_id,
        scenario_id=scenario_id,
        scenario_revision=context.scenario_revision,
        evaluated_at=context.evaluated_at,
        rule_id=_clean_text(context.rule_id),
        rule_version=_clean_text(context.rule_version),
    )


def _merge_field(existing, override, field_name: str):
    if existing is not None and override is not None and existing != override:
        raise AlertNormalizationError("context_conflict", f"context.{field_name} conflicts with service output.")
    return existing if existing is not None else override


def _reject_plan_context(ctx: AlertContext) -> None:
    if ctx.plan_id is not None or ctx.scenario_id is not None or ctx.scenario_revision is not None:
        raise AlertNormalizationError(
            "context_conflict", "Plan/scenario context is only valid for procurement budget alerts.",
        )


def _record_from_price_evidence(role: str, ev: PriceThresholdEvidence) -> AlertSourceRecord:
    return AlertSourceRecord(
        role=role,
        observation_id=ev.observation_id,
        revision=ev.revision,
        value=_format_decimal(ev.price),
        unit=ev.unit,
        effective_at=_format_date_or_datetime(ev.effective_date),
        collected_at=_format_date_or_datetime(ev.collected_at),
        source_code=ev.source_code,
        source_name=ev.source_name,
        source_url=ev.source_url or None,
        run_id=ev.run_id,
        raw_document_id=ev.raw_document_id,
        content_hash=ev.content_hash,
    )


def _safe_rule_threshold(threshold: object, *, status: ThresholdStatus, reason_code: str) -> str | None:
    if isinstance(threshold, Decimal) and threshold.is_finite():
        return str(threshold)
    if status == ThresholdStatus.UNAVAILABLE and reason_code in ("invalid_threshold", "invalid_rule"):
        return None
    raise AlertNormalizationError("non_finite_value", "Threshold must be a finite Decimal.")


def _price_target(rule, ev: PriceThresholdEvidence | None) -> AlertTarget:
    series_id = ev.series_id if ev is not None else (rule.series_id if _is_positive_id(rule.series_id) else None)
    return AlertTarget(
        target_type="price_series",
        series_id=series_id,
        series_code=ev.series_code if ev is not None else None,
        commodity=ev.commodity if ev is not None else None,
        market=ev.market if ev is not None else None,
        contract_code=(ev.contract_code or None) if ev is not None else None,
        source_code=ev.source_code if ev is not None else None,
        source_name=ev.source_name if ev is not None else None,
        stream_kind="price",
        currency_code=ev.currency if ev is not None else _clean_text(rule.currency),
    )


def _normalize_price_threshold(result: PriceThresholdResult, ctx: AlertContext) -> NormalizedAlertEvidence:
    _reject_plan_context(ctx)
    rule = result.rule
    rule_id = _merge_field(_clean_text(rule.rule_id), ctx.rule_id, "rule_id")
    rule_version = _merge_field(_clean_text(rule.rule_version), ctx.rule_version, "rule_version")
    evaluated_at = _format_date_or_datetime(_merge_field(result.evaluated_at, ctx.evaluated_at, "evaluated_at"))
    ev = result.evidence
    records = (_record_from_price_evidence("current", ev),) if ev is not None else ()
    missing = () if ev is not None else ("observation",)
    metric = AlertMetric(
        observed_value=_format_decimal(ev.price) if ev is not None else None,
        threshold_value=_safe_rule_threshold(rule.threshold, status=result.status, reason_code=result.reason_code),
        operator=_clean_text(rule.operator),
        unit=ev.unit if ev is not None else _clean_text(rule.unit),
        delta=_format_decimal(result.delta),
    )
    return NormalizedAlertEvidence(
        schema_version=EVIDENCE_SCHEMA_VERSION,
        alert_type=AlertType.MARKET_PRICE_THRESHOLD,
        rule_id=rule_id,
        rule_version=rule_version,
        status=result.status,
        reason_code=result.reason_code,
        is_actionable=result.status == ThresholdStatus.MET,
        evaluated_at=evaluated_at,
        target=_price_target(rule, ev),
        metric=metric,
        records=records,
        missing_context=missing,
    )


def _normalize_price_crossing(result: PriceThresholdCrossingResult, ctx: AlertContext) -> NormalizedAlertEvidence:
    _reject_plan_context(ctx)
    rule = result.rule
    rule_id = _merge_field(_clean_text(rule.rule_id), ctx.rule_id, "rule_id")
    rule_version = _merge_field(_clean_text(rule.rule_version), ctx.rule_version, "rule_version")
    evaluated_at = _format_date_or_datetime(_merge_field(result.evaluated_at, ctx.evaluated_at, "evaluated_at"))
    records: list[AlertSourceRecord] = []
    missing: list[str] = []
    if result.current_evidence is not None:
        records.append(_record_from_price_evidence("current", result.current_evidence))
    else:
        missing.append("current_observation")
    if result.previous_evidence is not None:
        records.append(_record_from_price_evidence("previous", result.previous_evidence))
    else:
        missing.append("previous_observation")

    primary_ev = result.current_evidence or result.previous_evidence
    details = (
        ("current_status", result.current_status.value if result.current_status is not None else None),
        ("previous_status", result.previous_status.value if result.previous_status is not None else None),
        ("previous_delta", _format_decimal(result.previous_delta)),
    )
    metric = AlertMetric(
        observed_value=_format_decimal(result.current_evidence.price) if result.current_evidence is not None else None,
        threshold_value=_safe_rule_threshold(rule.threshold, status=result.status, reason_code=result.reason_code),
        operator=_clean_text(rule.operator),
        unit=primary_ev.unit if primary_ev is not None else _clean_text(rule.unit),
        delta=_format_decimal(result.current_delta),
        details=details,
    )
    return NormalizedAlertEvidence(
        schema_version=EVIDENCE_SCHEMA_VERSION,
        alert_type=AlertType.MARKET_PRICE_THRESHOLD_CROSSING,
        rule_id=rule_id,
        rule_version=rule_version,
        status=result.status,
        reason_code=result.reason_code,
        is_actionable=result.status == ThresholdStatus.MET,
        evaluated_at=evaluated_at,
        target=_price_target(rule, primary_ev),
        metric=metric,
        records=tuple(records),
        missing_context=tuple(missing),
    )


def _normalize_price_change(result: PriceChangeResult, ctx: AlertContext) -> NormalizedAlertEvidence:
    _reject_plan_context(ctx)
    rule = result.rule
    rule_id = _merge_field(_clean_text(rule.rule_id), ctx.rule_id, "rule_id")
    rule_version = _merge_field(_clean_text(rule.rule_version), ctx.rule_version, "rule_version")
    evaluated_at = _format_date_or_datetime(_merge_field(result.evaluated_at, ctx.evaluated_at, "evaluated_at"))
    records: list[AlertSourceRecord] = []
    missing: list[str] = []
    if result.current_evidence is not None:
        records.append(_record_from_price_evidence("current", result.current_evidence))
    else:
        missing.append("current_observation")
    if result.previous_evidence is not None:
        records.append(_record_from_price_evidence("previous", result.previous_evidence))
    else:
        missing.append("previous_observation")

    primary_ev = result.current_evidence or result.previous_evidence
    metric_name = rule.metric.value if isinstance(rule.metric, StrEnum) else _clean_text(rule.metric)
    default_unit = "percent" if metric_name == "percentage" else _clean_text(rule.unit)
    details = (
        ("change_metric", metric_name),
        ("period_days", result.period_days),
        ("absolute_change", _format_decimal(result.absolute_change)),
        ("percentage_change", _format_decimal(result.percentage_change)),
        ("percentage_change_display", _format_decimal(result.percentage_change_display)),
    )
    metric = AlertMetric(
        observed_value=_format_decimal(result.evaluated_value),
        threshold_value=_safe_rule_threshold(rule.threshold, status=result.status, reason_code=result.reason_code),
        operator=_clean_text(rule.operator),
        unit=result.evaluated_unit or default_unit,
        delta=_format_decimal(result.delta),
        details=details,
    )
    return NormalizedAlertEvidence(
        schema_version=EVIDENCE_SCHEMA_VERSION,
        alert_type=AlertType.MARKET_PRICE_CHANGE,
        rule_id=rule_id,
        rule_version=rule_version,
        status=result.status,
        reason_code=result.reason_code,
        is_actionable=result.status == ThresholdStatus.MET,
        evaluated_at=evaluated_at,
        target=_price_target(rule, primary_ev),
        metric=metric,
        records=tuple(records),
        missing_context=tuple(missing),
    )


def _normalize_budget_alert(result: BudgetAlertResult, ctx: AlertContext) -> NormalizedAlertEvidence:
    rule_id = _merge_field(_clean_text(result.rule_id), ctx.rule_id, "rule_id")
    rule_version = _merge_field(_clean_text(result.rule_version), ctx.rule_version, "rule_version")
    inputs = result.inputs
    cost = result.cost

    evaluated_dt = _merge_field(inputs.reference_at if inputs is not None else None, ctx.evaluated_at, "evaluated_at")
    evaluated_at = _format_date_or_datetime(evaluated_dt)

    records: list[AlertSourceRecord] = []
    missing: list[str] = []
    if inputs is not None:
        p = inputs.price
        records.append(
            AlertSourceRecord(
                role="price",
                observation_id=p.price_observation_id,
                revision=p.revision,
                value=_format_decimal(p.value),
                unit=p.unit,
                effective_at=_format_date_or_datetime(p.effective_date),
                collected_at=_format_date_or_datetime(p.trace.collected_at),
                source_code=p.trace.source_code,
                source_name=p.trace.source_name,
                source_url=p.trace.source_url or None,
                run_id=p.trace.run_id,
                raw_document_id=p.trace.raw_document_id,
                content_hash=p.trace.content_hash,
            )
        )
        if inputs.fx is not None:
            f = inputs.fx
            records.append(
                AlertSourceRecord(
                    role="fx",
                    observation_id=f.fx_observation_id,
                    revision=f.revision,
                    value=_format_decimal(f.value),
                    unit=f"VND/{f.currency_code}",
                    effective_at=_format_date_or_datetime(f.effective_at),
                    collected_at=_format_date_or_datetime(f.trace.collected_at),
                    source_code=f.trace.source_code,
                    source_name=f.trace.source_name,
                    source_url=f.trace.source_url or None,
                    run_id=f.trace.run_id,
                    raw_document_id=f.trace.raw_document_id,
                    content_hash=f.trace.content_hash,
                )
            )
    else:
        missing.append("procurement_inputs")

    if evaluated_at is None:
        missing.append("evaluated_at")
    if ctx.plan_id is None:
        missing.append("plan_id")
    if ctx.scenario_id is None:
        missing.append("scenario_id")
    if cost is None:
        missing.append("procurement_cost")

    details_items: list[tuple[str, str | int | bool | None]] = []
    if cost is not None:
        details_items.extend([
            ("quantity_kg", _format_decimal(cost.quantity_kg)),
            ("reference_price_vnd_per_kg", _format_decimal(cost.reference_price_vnd_per_kg)),
            ("budget_delta_pct", _format_decimal(cost.budget_delta_pct)),
            ("over_budget", cost.over_budget),
        ])
    if inputs is not None:
        details_items.extend([
            ("selection_mode", inputs.selection_mode.value),
            ("price_freshness_status", inputs.price_freshness.status),
            ("fx_freshness_status", inputs.fx_freshness.status if inputs.fx_freshness is not None else None),
        ])
    if result.error_field is not None:
        details_items.append(("error_field", result.error_field))

    metric = AlertMetric(
        observed_value=_format_decimal(cost.reference_cost_vnd) if cost is not None else None,
        threshold_value=_format_decimal(cost.budget_vnd) if cost is not None else None,
        operator="gt",
        unit="VND",
        delta=_format_decimal(cost.budget_delta_vnd) if cost is not None else None,
        details=tuple(details_items),
    )
    target = AlertTarget(
        target_type="procurement_plan",
        series_id=inputs.price.price_series_id if inputs is not None else None,
        series_code=inputs.price.series_code if inputs is not None else None,
        commodity=inputs.price.commodity if inputs is not None else None,
        market=inputs.price.market if inputs is not None else None,
        contract_code=(inputs.price.contract_code or None) if inputs is not None else None,
        plan_id=ctx.plan_id,
        scenario_id=ctx.scenario_id,
        scenario_revision=ctx.scenario_revision,
        source_code=inputs.price.trace.source_code if inputs is not None else None,
        source_name=inputs.price.trace.source_name if inputs is not None else None,
        stream_kind="procurement",
        currency_code="VND",
    )
    return NormalizedAlertEvidence(
        schema_version=EVIDENCE_SCHEMA_VERSION,
        alert_type=AlertType.PROCUREMENT_BUDGET_EXCEEDED,
        rule_id=rule_id,
        rule_version=rule_version,
        status=result.status,
        reason_code=result.reason_code,
        is_actionable=result.status == ThresholdStatus.MET,
        evaluated_at=evaluated_at,
        target=target,
        metric=metric,
        records=tuple(records),
        missing_context=tuple(missing),
    )


def _format_quality_quantity(value: object, kind: DataKind) -> str | None:
    if value is None:
        return None
    if kind == DataKind.PRICE and type(value) is int:
        return str(value)
    if kind != DataKind.PRICE and isinstance(value, timedelta):
        return _format_timedelta_seconds(value)
    return None


def _normalize_data_quality(result: DataQualityResult, ctx: AlertContext) -> NormalizedAlertEvidence:
    _reject_plan_context(ctx)
    rule = result.rule
    if rule.condition == DataCondition.STALE:
        alert_type = AlertType.DATA_QUALITY_STALE
    elif rule.condition == DataCondition.MISSING:
        alert_type = AlertType.DATA_QUALITY_MISSING
    else:
        raise AlertNormalizationError("unsupported_alert_result", "Unsupported data quality condition.")
    rule_id = _merge_field(_clean_text(rule.rule_id), ctx.rule_id, "rule_id")
    rule_version = _merge_field(_clean_text(rule.rule_version), ctx.rule_version, "rule_version")
    evaluated_at = _format_date_or_datetime(_merge_field(result.evaluated_at, ctx.evaluated_at, "evaluated_at"))

    unit = "calendar_days" if rule.kind == DataKind.PRICE else "seconds"
    observed = _format_quality_quantity(result.age, rule.kind)
    threshold = _format_quality_quantity(rule.threshold, rule.kind) if rule.condition == DataCondition.STALE else None

    delta_str: str | None = None
    if rule.condition == DataCondition.STALE and observed is not None and threshold is not None:
        if rule.kind == DataKind.PRICE and type(result.age) is int and type(rule.threshold) is int:
            delta_str = str(result.age - rule.threshold)
        elif rule.kind != DataKind.PRICE and isinstance(result.age, timedelta) and isinstance(rule.threshold, timedelta):
            delta_str = _format_timedelta_seconds(result.age - rule.threshold)

    missing: list[str] = []
    records: tuple[AlertSourceRecord, ...] = ()
    if result.evidence is not None:
        ev = result.evidence
        records = (
            AlertSourceRecord(
                role="current",
                observation_id=ev.observation_id,
                revision=ev.revision,
                value=None,
                unit=None,
                effective_at=_format_date_or_datetime(ev.effective_at),
                collected_at=_format_date_or_datetime(ev.collected_at),
                source_code=rule.source_code,
                source_name=None,
                source_url=ev.source_url or None,
                run_id=ev.run_id,
                raw_document_id=ev.raw_document_id,
                content_hash=ev.content_hash,
            ),
        )
    else:
        missing.append("observation")

    if rule.condition == DataCondition.STALE and threshold is None:
        missing.append("threshold")
    if rule.condition == DataCondition.MISSING and rule.expected_at is None:
        missing.append("expected_at")

    latest_run = None
    if result.latest_run is not None:
        lr = result.latest_run
        latest_run = AlertLatestRun(
            run_id=lr.run_id,
            status=lr.status,
            started_at=_format_date_or_datetime(lr.started_at),
            collected_at=_format_date_or_datetime(lr.collected_at),
        )

    expected_at_str = None
    if isinstance(rule.expected_at, datetime) and timezone.is_aware(rule.expected_at):
        expected_at_str = rule.expected_at.isoformat()

    details = (
        ("condition", rule.condition.value if isinstance(rule.condition, StrEnum) else str(rule.condition)),
        ("age_unit", result.age_unit),
        ("expected_at", expected_at_str),
        ("availability_reason", result.availability_reason),
    )
    metric = AlertMetric(
        observed_value=observed,
        threshold_value=threshold,
        operator="gt" if rule.condition == DataCondition.STALE else None,
        unit=unit if result.age_unit is not None else None,
        delta=delta_str,
        details=details,
    )
    target = AlertTarget(
        target_type="data_stream",
        series_code=rule.series_code,
        source_code=rule.source_code,
        stream_kind=rule.kind.value if isinstance(rule.kind, StrEnum) else str(rule.kind),
        currency_code=rule.currency_code,
        rate_type=rule.rate_type,
    )
    return NormalizedAlertEvidence(
        schema_version=EVIDENCE_SCHEMA_VERSION,
        alert_type=alert_type,
        rule_id=rule_id,
        rule_version=rule_version,
        status=result.status,
        reason_code=result.reason_code,
        is_actionable=result.status == ThresholdStatus.MET,
        evaluated_at=evaluated_at,
        target=target,
        metric=metric,
        records=records,
        latest_run=latest_run,
        missing_context=tuple(missing),
    )


def normalize_alert_evidence(
    result: object,
    *,
    context: AlertContext | None = None,
) -> NormalizedAlertEvidence:
    """Convert any supported pure alert evaluation result into NormalizedAlertEvidence."""
    ctx = _validated_context(context)
    if isinstance(result, PriceThresholdResult):
        return _normalize_price_threshold(result, ctx)
    if isinstance(result, PriceThresholdCrossingResult):
        return _normalize_price_crossing(result, ctx)
    if isinstance(result, PriceChangeResult):
        return _normalize_price_change(result, ctx)
    if isinstance(result, BudgetAlertResult):
        return _normalize_budget_alert(result, ctx)
    if isinstance(result, DataQualityResult):
        return _normalize_data_quality(result, ctx)
    raise AlertNormalizationError("unsupported_alert_result", "Unsupported alert evaluation result.")
