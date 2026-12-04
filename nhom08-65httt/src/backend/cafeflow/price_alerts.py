"""Evaluate prices, threshold crossings, and price changes without creating an alert."""

from dataclasses import dataclass, replace
from datetime import date, datetime
from decimal import Context, Decimal, DecimalException, ROUND_HALF_EVEN, ROUND_HALF_UP
from enum import StrEnum
from fractions import Fraction
from operator import ge, gt, le, lt
from zoneinfo import ZoneInfo

from django.db.models import Q
from django.utils import timezone

from cafeflow.data_freshness import valid_market_observations
from cafeflow.price_conversion import PriceConversionError, validate_price_metadata
from market.models import CollectionRun, PriceObservation


_OPERATORS = {"gt": gt, "gte": ge, "lt": lt, "lte": le}
_VIETNAM = ZoneInfo("Asia/Ho_Chi_Minh")
_MAX_BIGINT = 2**63 - 1
_CALC_CONTEXT = Context(prec=34, rounding=ROUND_HALF_EVEN)
_PERCENT_DISPLAY_QUANTUM = Decimal("0.0001")


class ThresholdStatus(StrEnum):
    MET = "met"
    NOT_MET = "not_met"
    UNAVAILABLE = "unavailable"


@dataclass(frozen=True)
class PriceThresholdRule:
    rule_id: str
    series_id: int
    threshold: Decimal
    operator: str
    currency: str
    unit: str
    price_type: str
    rule_version: str | None = None


@dataclass(frozen=True)
class PriceThresholdEvidence:
    observation_id: int
    revision: int
    series_id: int
    series_code: str
    commodity: str
    market: str
    contract_code: str
    currency: str
    unit: str
    price_type: str
    price: Decimal
    effective_date: date
    source_code: str
    source_name: str
    source_url: str
    collected_at: datetime | None
    run_id: int
    raw_document_id: int | None
    content_hash: str | None


@dataclass(frozen=True)
class PriceThresholdResult:
    rule: PriceThresholdRule
    evaluated_at: datetime
    status: ThresholdStatus
    reason_code: str
    observation_id: int | None = None
    evidence: PriceThresholdEvidence | None = None
    delta: Decimal | None = None
    alert_type: str = "market_price_threshold"


@dataclass(frozen=True)
class PriceThresholdCrossingResult:
    rule: PriceThresholdRule
    evaluated_at: datetime
    status: ThresholdStatus
    reason_code: str
    current_observation_id: int | None = None
    previous_observation_id: int | None = None
    current_status: ThresholdStatus | None = None
    previous_status: ThresholdStatus | None = None
    current_evidence: PriceThresholdEvidence | None = None
    previous_evidence: PriceThresholdEvidence | None = None
    current_delta: Decimal | None = None
    previous_delta: Decimal | None = None
    alert_type: str = "market_price_threshold_crossing"


class PriceChangeMetric(StrEnum):
    ABSOLUTE = "absolute"
    PERCENTAGE = "percentage"


_CHANGE_METRICS = {metric.value: metric for metric in PriceChangeMetric}


@dataclass(frozen=True)
class PriceChangeRule:
    rule_id: str
    series_id: int
    metric: PriceChangeMetric | str
    threshold: Decimal
    operator: str
    currency: str
    unit: str
    price_type: str
    rule_version: str | None = None


@dataclass(frozen=True)
class PriceChangeResult:
    rule: PriceChangeRule
    evaluated_at: datetime
    status: ThresholdStatus
    reason_code: str
    current_observation_id: int | None = None
    previous_observation_id: int | None = None
    current_evidence: PriceThresholdEvidence | None = None
    previous_evidence: PriceThresholdEvidence | None = None
    period_days: int | None = None
    absolute_change: Decimal | None = None
    percentage_change: Decimal | None = None
    percentage_change_display: Decimal | None = None
    evaluated_value: Decimal | None = None
    evaluated_unit: str | None = None
    delta: Decimal | None = None
    alert_type: str = "market_price_change"


def _is_finite_decimal(value):
    return isinstance(value, Decimal) and value.is_finite()


def _is_positive_decimal(value):
    return _is_finite_decimal(value) and value > 0


def _is_id(value):
    return type(value) is int and 0 < value <= _MAX_BIGINT


def _validate_rule_and_time(rule, evaluated_at, *, positive_threshold: bool, require_metric: bool):
    if not isinstance(evaluated_at, datetime) or timezone.is_naive(evaluated_at):
        return None, None, "invalid_evaluation_time"
    if not isinstance(rule.rule_id, str) or not rule.rule_id.strip() or not _is_id(rule.series_id):
        return None, None, "invalid_rule"
    metric = None
    if require_metric:
        if not isinstance(rule.metric, str) or rule.metric not in _CHANGE_METRICS:
            return None, None, "unsupported_change_metric"
        metric = _CHANGE_METRICS[rule.metric]
    if not isinstance(rule.operator, str) or rule.operator not in _OPERATORS:
        return None, None, "unsupported_operator"
    valid_threshold = _is_positive_decimal(rule.threshold) if positive_threshold else _is_finite_decimal(rule.threshold)
    if not valid_threshold:
        return None, None, "invalid_threshold"
    try:
        validate_price_metadata(currency=rule.currency, unit=rule.unit, price_type=rule.price_type)
        evaluation_date = evaluated_at.astimezone(_VIETNAM).date()
    except PriceConversionError as error:
        return None, None, error.code
    except (ValueError, OverflowError):
        return None, None, "invalid_evaluation_time"
    return evaluation_date, metric, None


def _validate_observation(
    observation: PriceObservation | None,
    *,
    series_id: int,
    currency: str,
    unit: str,
    price_type: str,
    evaluation_date: date,
    evaluated_at: datetime,
) -> tuple[PriceThresholdEvidence | None, str | None]:
    if observation is None:
        return None, "observation_not_found"
    observation_id = observation.pk
    if (
        not _is_id(observation_id)
        or not _is_id(observation.revision)
        or type(observation.effective_date) is not date
        or not _is_positive_decimal(observation.value)
    ):
        return None, "invalid_observation"
    if not observation.is_current:
        return None, "observation_not_current"
    if observation.series_id != series_id:
        return None, "series_mismatch"

    series = observation.series
    if series.currency != currency:
        return None, "currency_mismatch"
    if series.unit != unit:
        return None, "unit_mismatch"
    if series.price_type != price_type:
        return None, "price_type_mismatch"

    run = observation.run
    if run.status != CollectionRun.Status.SUCCEEDED or run.source_id != series.source_id:
        return None, "invalid_collection_run"
    if (
        observation.effective_date > evaluation_date
        or (run.started_at is not None and run.started_at > evaluated_at)
        or (run.finished_at is not None and run.finished_at > evaluated_at)
        or (run.collected_at is not None and run.collected_at > evaluated_at)
    ):
        return None, "future_observation"

    raw = run.raw_document
    evidence = PriceThresholdEvidence(
        observation_id=observation_id, revision=observation.revision, series_id=series.pk,
        series_code=series.code, commodity=series.commodity, market=series.market, contract_code=series.contract_code,
        currency=series.currency, unit=series.unit, price_type=series.price_type,
        price=observation.value, effective_date=observation.effective_date,
        source_code=series.source.code, source_name=series.source.name, source_url=run.source_url,
        collected_at=run.collected_at, run_id=run.pk, raw_document_id=run.raw_document_id,
        content_hash=raw.content_hash if raw is not None else None,
    )
    return evidence, None


def _validate_pair_relation(current_observation: PriceObservation, previous_observation: PriceObservation) -> str | None:
    if current_observation.pk == previous_observation.pk:
        return "duplicate_observation"
    if previous_observation.series.source_id != current_observation.series.source_id:
        return "previous_series_mismatch"
    if previous_observation.effective_date >= current_observation.effective_date:
        return "invalid_observation_order"
    return None


def _fetch_observations_by_ids(ids: list[int]) -> dict[int, PriceObservation]:
    if not ids:
        return {}
    return {
        obs.pk: obs
        for obs in (
            PriceObservation.objects.select_related("series__source", "run__raw_document")
            .defer("run__raw_document__payload", "run__error")
            .filter(pk__in=ids)
        )
    }


def _safe_subtract(left: Decimal, right: Decimal) -> Decimal | None:
    try:
        return _CALC_CONTEXT.subtract(left, right)
    except DecimalException:
        return None


def evaluate_price_threshold(
    rule: PriceThresholdRule, observation: PriceObservation | None, *, evaluated_at: datetime,
) -> PriceThresholdResult:
    """Evaluate an already selected observation; no writes or observation fallback."""
    observation_id = observation.pk if observation is not None else None

    def unavailable(reason):
        return PriceThresholdResult(rule, evaluated_at, ThresholdStatus.UNAVAILABLE, reason, observation_id)

    evaluation_date, _, rule_error = _validate_rule_and_time(
        rule, evaluated_at, positive_threshold=True, require_metric=False,
    )
    if rule_error is not None:
        return unavailable(rule_error)

    evidence, obs_error = _validate_observation(
        observation,
        series_id=rule.series_id,
        currency=rule.currency,
        unit=rule.unit,
        price_type=rule.price_type,
        evaluation_date=evaluation_date,
        evaluated_at=evaluated_at,
    )
    if obs_error is not None:
        return unavailable(obs_error)

    price = evidence.price
    matched = _OPERATORS[rule.operator](price, rule.threshold)
    # A threshold can be compared even when its distance exceeds the Decimal context.
    delta = _safe_subtract(price, rule.threshold)
    return PriceThresholdResult(
        rule, evaluated_at, ThresholdStatus.MET if matched else ThresholdStatus.NOT_MET,
        "condition_met" if matched else "condition_not_met", observation_id, evidence, delta,
    )


def evaluate_price_threshold_by_id(
    rule: PriceThresholdRule, observation_id: int | None, *, evaluated_at: datetime,
) -> PriceThresholdResult:
    """Load a specific database observation without fetching the raw payload."""
    if observation_id is not None and not _is_id(observation_id):
        return PriceThresholdResult(rule, evaluated_at, ThresholdStatus.UNAVAILABLE, "invalid_observation_id")
    if observation_id is None:
        return evaluate_price_threshold(rule, None, evaluated_at=evaluated_at)
    observation = (
        PriceObservation.objects.select_related("series__source", "run__raw_document")
        .defer("run__raw_document__payload", "run__error")
        .filter(pk=observation_id).first()
    )
    if observation is None:
        result = evaluate_price_threshold(rule, None, evaluated_at=evaluated_at)
        return PriceThresholdResult(rule, evaluated_at, result.status, result.reason_code, observation_id)
    return evaluate_price_threshold(rule, observation, evaluated_at=evaluated_at)


def evaluate_price_threshold_crossing(
    rule: PriceThresholdRule,
    current_observation: PriceObservation | None,
    previous_observation: PriceObservation | None,
    *,
    evaluated_at: datetime,
) -> PriceThresholdCrossingResult:
    """Detect a threshold transition from not_met (previous) to met (current)."""
    current_id = current_observation.pk if current_observation is not None else None
    previous_id = previous_observation.pk if previous_observation is not None else None

    current_result = evaluate_price_threshold(rule, current_observation, evaluated_at=evaluated_at)
    if current_result.status == ThresholdStatus.UNAVAILABLE:
        return PriceThresholdCrossingResult(
            rule,
            evaluated_at,
            ThresholdStatus.UNAVAILABLE,
            current_result.reason_code,
            current_id,
            previous_id,
            current_status=ThresholdStatus.UNAVAILABLE,
        )

    previous_result = evaluate_price_threshold(rule, previous_observation, evaluated_at=evaluated_at)
    if previous_result.status == ThresholdStatus.UNAVAILABLE:
        return PriceThresholdCrossingResult(
            rule,
            evaluated_at,
            ThresholdStatus.UNAVAILABLE,
            f"previous_{previous_result.reason_code}",
            current_result.observation_id,
            previous_id,
            current_status=current_result.status,
            previous_status=ThresholdStatus.UNAVAILABLE,
            current_evidence=current_result.evidence,
            current_delta=current_result.delta,
        )

    pair_error = _validate_pair_relation(current_observation, previous_observation)
    if pair_error is not None:
        return PriceThresholdCrossingResult(
            rule,
            evaluated_at,
            ThresholdStatus.UNAVAILABLE,
            pair_error,
            current_result.observation_id,
            previous_result.observation_id,
            current_status=current_result.status,
            previous_status=previous_result.status,
        )

    if previous_result.status == ThresholdStatus.NOT_MET and current_result.status == ThresholdStatus.MET:
        status = ThresholdStatus.MET
        reason_code = "threshold_crossed"
    elif previous_result.status == ThresholdStatus.MET and current_result.status == ThresholdStatus.MET:
        status = ThresholdStatus.NOT_MET
        reason_code = "already_met"
    elif previous_result.status == ThresholdStatus.MET and current_result.status == ThresholdStatus.NOT_MET:
        status = ThresholdStatus.NOT_MET
        reason_code = "condition_exited"
    else:
        status = ThresholdStatus.NOT_MET
        reason_code = "condition_not_met"

    return PriceThresholdCrossingResult(
        rule,
        evaluated_at,
        status,
        reason_code,
        current_result.observation_id,
        previous_result.observation_id,
        current_status=current_result.status,
        previous_status=previous_result.status,
        current_evidence=current_result.evidence,
        previous_evidence=previous_result.evidence,
        current_delta=current_result.delta,
        previous_delta=previous_result.delta,
    )


def _evaluate_pair_by_id(
    rule,
    current_observation_id: int | None,
    previous_observation_id: int | None,
    *,
    evaluated_at: datetime,
    evaluator,
    result_type,
):
    if current_observation_id is not None and not _is_id(current_observation_id):
        return result_type(rule, evaluated_at, ThresholdStatus.UNAVAILABLE, "invalid_observation_id")
    if previous_observation_id is not None and not _is_id(previous_observation_id):
        return result_type(
            rule,
            evaluated_at,
            ThresholdStatus.UNAVAILABLE,
            "invalid_previous_observation_id",
            current_observation_id,
        )

    ids = list(dict.fromkeys(obs_id for obs_id in (current_observation_id, previous_observation_id) if obs_id is not None))
    observations = _fetch_observations_by_ids(ids)
    current_obs = observations.get(current_observation_id) if current_observation_id is not None else None
    previous_obs = observations.get(previous_observation_id) if previous_observation_id is not None else None
    result = evaluator(rule, current_obs, previous_obs, evaluated_at=evaluated_at)
    if (
        result.current_observation_id != current_observation_id
        or result.previous_observation_id != previous_observation_id
    ):
        return replace(
            result,
            current_observation_id=current_observation_id,
            previous_observation_id=previous_observation_id,
        )
    return result


def evaluate_price_threshold_crossing_by_id(
    rule: PriceThresholdRule,
    current_observation_id: int | None,
    previous_observation_id: int | None,
    *,
    evaluated_at: datetime,
) -> PriceThresholdCrossingResult:
    """Load current and previous observations in one query without raw payloads."""
    return _evaluate_pair_by_id(
        rule,
        current_observation_id,
        previous_observation_id,
        evaluated_at=evaluated_at,
        evaluator=evaluate_price_threshold_crossing,
        result_type=PriceThresholdCrossingResult,
    )


def evaluate_price_change(
    rule: PriceChangeRule,
    current_observation: PriceObservation | None,
    previous_observation: PriceObservation | None,
    *,
    evaluated_at: datetime,
) -> PriceChangeResult:
    """Evaluate signed absolute and percentage price change between two observations."""
    current_id = current_observation.pk if current_observation is not None else None
    previous_id = previous_observation.pk if previous_observation is not None else None

    def unavailable(reason, *, current_evidence=None):
        return PriceChangeResult(
            rule,
            evaluated_at,
            ThresholdStatus.UNAVAILABLE,
            reason,
            current_id,
            previous_id,
            current_evidence=current_evidence,
        )

    evaluation_date, metric, rule_error = _validate_rule_and_time(
        rule, evaluated_at, positive_threshold=False, require_metric=True,
    )
    if rule_error is not None:
        return unavailable(rule_error)

    current_evidence, current_error = _validate_observation(
        current_observation,
        series_id=rule.series_id,
        currency=rule.currency,
        unit=rule.unit,
        price_type=rule.price_type,
        evaluation_date=evaluation_date,
        evaluated_at=evaluated_at,
    )
    if current_error is not None:
        return unavailable(current_error)

    previous_evidence, previous_error = _validate_observation(
        previous_observation,
        series_id=rule.series_id,
        currency=rule.currency,
        unit=rule.unit,
        price_type=rule.price_type,
        evaluation_date=evaluation_date,
        evaluated_at=evaluated_at,
    )
    if previous_error is not None:
        return unavailable(f"previous_{previous_error}", current_evidence=current_evidence)

    pair_error = _validate_pair_relation(current_observation, previous_observation)
    if pair_error is not None:
        return unavailable(pair_error)

    current_price = current_evidence.price
    previous_price = previous_evidence.price
    exact_abs = Fraction(current_price) - Fraction(previous_price)
    exact_pct = (exact_abs / Fraction(previous_price)) * 100
    exact_evaluated = exact_abs if metric == PriceChangeMetric.ABSOLUTE else exact_pct
    matched = _OPERATORS[rule.operator](exact_evaluated, Fraction(rule.threshold))

    absolute_change = _safe_subtract(current_price, previous_price)
    try:
        percentage_change = (
            _CALC_CONTEXT.divide(_CALC_CONTEXT.multiply(absolute_change, Decimal("100")), previous_price)
            if absolute_change is not None
            else None
        )
    except DecimalException:
        percentage_change = None

    percentage_change_display = None
    if percentage_change is not None:
        try:
            percentage_change_display = percentage_change.quantize(_PERCENT_DISPLAY_QUANTUM, rounding=ROUND_HALF_UP)
        except DecimalException:
            percentage_change_display = None

    evaluated_value = absolute_change if metric == PriceChangeMetric.ABSOLUTE else percentage_change
    evaluated_unit = current_evidence.unit if metric == PriceChangeMetric.ABSOLUTE else "percent"
    delta = _safe_subtract(evaluated_value, rule.threshold) if evaluated_value is not None else None
    period_days = (current_evidence.effective_date - previous_evidence.effective_date).days

    return PriceChangeResult(
        rule=rule,
        evaluated_at=evaluated_at,
        status=ThresholdStatus.MET if matched else ThresholdStatus.NOT_MET,
        reason_code="condition_met" if matched else "condition_not_met",
        current_observation_id=current_evidence.observation_id,
        previous_observation_id=previous_evidence.observation_id,
        current_evidence=current_evidence,
        previous_evidence=previous_evidence,
        period_days=period_days,
        absolute_change=absolute_change,
        percentage_change=percentage_change,
        percentage_change_display=percentage_change_display,
        evaluated_value=evaluated_value,
        evaluated_unit=evaluated_unit,
        delta=delta,
    )


def evaluate_price_change_by_id(
    rule: PriceChangeRule,
    current_observation_id: int | None,
    previous_observation_id: int | None,
    *,
    evaluated_at: datetime,
) -> PriceChangeResult:
    """Load explicit current and previous observations in one query without raw payloads."""
    return _evaluate_pair_by_id(
        rule,
        current_observation_id,
        previous_observation_id,
        evaluated_at=evaluated_at,
        evaluator=evaluate_price_change,
        result_type=PriceChangeResult,
    )


def evaluate_price_change_for_series(
    rule: PriceChangeRule,
    *,
    evaluated_at: datetime,
) -> PriceChangeResult:
    """Select the latest two valid observations for rule.series_id as of evaluated_at."""
    _, _, rule_error = _validate_rule_and_time(
        rule, evaluated_at, positive_threshold=False, require_metric=True,
    )
    if rule_error is not None:
        return PriceChangeResult(rule, evaluated_at, ThresholdStatus.UNAVAILABLE, rule_error)

    current, previous = price_pair_as_of(rule.series_id, evaluated_at=evaluated_at)
    return evaluate_price_change(rule, current, previous, evaluated_at=evaluated_at)


def price_pair_as_of(
    series_id: int, *, evaluated_at: datetime,
) -> tuple[PriceObservation | None, PriceObservation | None]:
    """Select the two most recent current revisions visible at an aware reference time."""
    known_at_evaluation = (
        Q(run__started_at__lte=evaluated_at)
        & (Q(run__finished_at__isnull=True) | Q(run__finished_at__lte=evaluated_at))
        & (Q(run__collected_at__isnull=True) | Q(run__collected_at__lte=evaluated_at))
    )
    observations = list(
        valid_market_observations(
            PriceObservation.objects.filter(
                series_id=series_id,
                revision__gte=1,
                effective_date__lte=evaluated_at.astimezone(_VIETNAM).date(),
            ).filter(known_at_evaluation),
            "series__source_id",
        )
        .select_related("series__source", "run__raw_document")
        .defer("run__raw_document__payload", "run__error")
        .order_by("-effective_date", "-pk")[:2]
    )
    current, previous = (observations + [None, None])[:2]
    return current, previous
