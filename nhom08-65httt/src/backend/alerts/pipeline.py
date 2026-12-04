"""Evaluate a stored rule and persist an actionable event through CF-003H."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import DecimalException

from django.utils import timezone

from cafeflow.alert_dedup import build_alert_dedup_key
from cafeflow.alert_priority import PriorityPolicy, resolve_alert_priority
from cafeflow.alert_records import AlertContext, AlertNormalizationError, AlertType, normalize_alert_evidence
from cafeflow.budget_alerts import evaluate_budget_alert
from cafeflow.data_quality_alerts import DataCondition, DataKind, DataQualityRule, evaluate_data_quality
from cafeflow.price_alerts import (
    PriceChangeRule, PriceThresholdRule, ThresholdStatus, evaluate_price_change_for_series,
    evaluate_price_threshold, evaluate_price_threshold_crossing, price_pair_as_of,
)
from procurement.models import ScenarioSnapshot

from .ingestion import AlertIngestionError, record_alert_event
from .models import AlertRule
from .snapshot_inputs import aware_datetime, read_snapshot_inputs, snapshot_decimal


@dataclass(frozen=True)
class AlertRunResult:
    status: str
    reason_code: str
    evaluation_status: ThresholdStatus | None = None
    event_id: int | None = None
    created: bool = False


_PRICE_FIELDS = {"series_id", "threshold", "operator", "currency", "unit", "price_type"}
_QUALITY_TARGET_FIELDS = {
    DataKind.PRICE: {"series_code"},
    DataKind.FX: {"currency_code", "rate_type"},
    DataKind.NEWS: set(),
}
_PRICE_TYPES = {
    AlertType.MARKET_PRICE_THRESHOLD, AlertType.MARKET_PRICE_THRESHOLD_CROSSING, AlertType.MARKET_PRICE_CHANGE,
}
_DATA_ERRORS = (TypeError, ValueError, KeyError, OverflowError, DecimalException)


def _positive_id(value):
    return type(value) is int and 0 < value <= 2**63 - 1


def _configured_price(alert_type, config, identity, evaluated_at):
    change = alert_type == AlertType.MARKET_PRICE_CHANGE
    expected = _PRICE_FIELDS | ({"metric"} if change else set())
    if config.keys() != expected or not _positive_id(config["series_id"]):
        raise ValueError("Invalid price configuration.")
    if not all(isinstance(config[name], str) and config[name].strip() for name in expected - {"series_id"}):
        raise ValueError("Invalid price configuration.")
    values = config | {"threshold": snapshot_decimal(config["threshold"])} | identity
    if change:
        return evaluate_price_change_for_series(PriceChangeRule(**values), evaluated_at=evaluated_at)
    rule = PriceThresholdRule(**values)
    current, previous = price_pair_as_of(rule.series_id, evaluated_at=evaluated_at)
    if alert_type == AlertType.MARKET_PRICE_THRESHOLD_CROSSING:
        return evaluate_price_threshold_crossing(rule, current, previous, evaluated_at=evaluated_at)
    return evaluate_price_threshold(rule, current, evaluated_at=evaluated_at)


def _configured_quality(alert_type, config, identity, evaluated_at):
    kind = DataKind(config["kind"])
    stale = alert_type == AlertType.DATA_QUALITY_STALE
    measure = ("threshold_days" if kind == DataKind.PRICE else "threshold_seconds") if stale else "expected_at"
    target = {"source_code"} | _QUALITY_TARGET_FIELDS[kind]
    if config.keys() != {"kind", measure} | target:
        raise ValueError("Invalid quality configuration.")
    if not all(isinstance(config[name], str) and config[name].strip() for name in target):
        raise ValueError("Invalid quality configuration.")
    params = {name: config[name] for name in target}
    value = config[measure]
    if stale:
        if type(value) is not int or value < 0:
            raise ValueError("Invalid staleness threshold.")
        params["threshold"] = value if kind == DataKind.PRICE else timedelta(seconds=value)
    else:
        params["expected_at"] = aware_datetime(value)
    rule = DataQualityRule(
        DataCondition.STALE if stale else DataCondition.MISSING, kind, **params, **identity,
    )
    return evaluate_data_quality(rule, evaluated_at=evaluated_at)


def run_alert_rule(
    rule_id: int, *, evaluated_at: datetime, priority_policy: PriorityPolicy | None,
    snapshot_id: int | None = None,
) -> AlertRunResult:
    """Run one stored rule. Call internally with a scoped snapshot ID for budgets."""
    if not _positive_id(rule_id):
        return AlertRunResult("error", "invalid_rule_id")
    rule = AlertRule.objects.filter(pk=rule_id).first()
    if rule is None:
        return AlertRunResult("error", "rule_not_found")
    if not rule.enabled:
        return AlertRunResult("skipped", "rule_disabled")
    if not isinstance(evaluated_at, datetime) or timezone.is_naive(evaluated_at):
        return AlertRunResult("error", "invalid_evaluation_time")
    if (
        not isinstance(rule.configuration, dict)
        or not rule.code.strip() or rule.code != rule.code.strip()
        or not rule.rule_version.strip() or rule.rule_version != rule.rule_version.strip()
    ):
        return AlertRunResult("error", "invalid_rule_configuration")

    alert_type = AlertType(rule.alert_type)
    identity = {"rule_id": rule.code, "rule_version": rule.rule_version}
    scenario = None
    if alert_type == AlertType.PROCUREMENT_BUDGET_EXCEEDED:
        if rule.configuration:
            return AlertRunResult("error", "invalid_rule_configuration")
        if not _positive_id(snapshot_id):
            return AlertRunResult("error", "snapshot_required")
        scenario = ScenarioSnapshot.objects.filter(pk=snapshot_id, created_at__lte=evaluated_at).first()
        if scenario is None:
            return AlertRunResult("unavailable", "snapshot_not_available", ThresholdStatus.UNAVAILABLE)
        try:
            inputs = read_snapshot_inputs(scenario.snapshot)
        except _DATA_ERRORS:
            return AlertRunResult("error", "invalid_snapshot")
        result = evaluate_budget_alert(inputs, **identity)
        context = AlertContext(
            **identity, plan_id=scenario.plan_id, scenario_id=scenario.pk, scenario_revision=scenario.revision,
        )
    else:
        if snapshot_id is not None:
            return AlertRunResult("error", "unexpected_snapshot")
        evaluator = _configured_price if alert_type in _PRICE_TYPES else _configured_quality
        try:
            result = evaluator(alert_type, rule.configuration, identity, evaluated_at)
        except _DATA_ERRORS:
            return AlertRunResult("error", "invalid_rule_configuration")
        context = AlertContext(**identity)

    if result.status != ThresholdStatus.MET:
        return AlertRunResult(result.status.value, result.reason_code, result.status)
    try:
        evidence = normalize_alert_evidence(result, context=context)
    except AlertNormalizationError as error:
        return AlertRunResult("error", error.code, result.status)
    priority = resolve_alert_priority(evidence, priority_policy)
    if priority.priority is None:
        return AlertRunResult("error", priority.reason_code, result.status)
    identity_result = build_alert_dedup_key(evidence)
    if identity_result.dedup_key is None:
        return AlertRunResult("error", identity_result.reason_code, result.status)
    try:
        event, created = record_alert_event(
            rule=rule, evidence=evidence, priority=priority.priority,
            dedup_key=identity_result.dedup_key, scenario=scenario,
        )
    except AlertIngestionError:
        return AlertRunResult("error", "ingestion_rejected", result.status)
    return AlertRunResult("created" if created else "existing", result.reason_code, result.status, event.pk, created)
