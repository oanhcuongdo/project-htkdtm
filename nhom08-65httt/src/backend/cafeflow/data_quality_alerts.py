"""Read-only checks for stale or missing observations on configured market streams."""

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from enum import StrEnum

from django.db import DatabaseError, transaction
from django.db.models import Q
from django.utils import timezone

from cafeflow.data_freshness import calendar_age, elapsed_age, freshness_status, valid_market_observations, vietnam_date
from cafeflow.price_alerts import ThresholdStatus
from market.giacaphe_news import FEED_URL
from market.models import CollectionRun, ExchangeRateObservation, NewsArticle, PriceObservation, Source


class DataKind(StrEnum):
    PRICE = "price"
    FX = "fx"
    NEWS = "news"


class DataCondition(StrEnum):
    STALE = "stale"
    MISSING = "missing"


_INTEGRATED_SOURCES = {
    (DataKind.PRICE, "ico"), (DataKind.PRICE, "giacaphe"),
    (DataKind.FX, "vietcombank"), (DataKind.NEWS, "giacaphe"),
}


@dataclass(frozen=True)
class DataQualityRule:
    condition: DataCondition
    kind: DataKind
    source_code: str
    series_code: str | None = None
    currency_code: str | None = None
    rate_type: str | None = None
    threshold: int | timedelta | None = None
    expected_at: datetime | None = None
    rule_id: str | None = None
    rule_version: str | None = None


@dataclass(frozen=True)
class DataQualityEvidence:
    observation_id: int
    revision: int | None
    effective_at: date | datetime
    collected_at: datetime | None
    source_url: str
    run_id: int | None
    raw_document_id: int | None
    content_hash: str | None


@dataclass(frozen=True)
class LatestCollectionRun:
    run_id: int
    status: str
    started_at: datetime
    collected_at: datetime | None


@dataclass(frozen=True)
class DataQualityResult:
    rule: DataQualityRule
    evaluated_at: datetime
    status: ThresholdStatus
    reason_code: str
    age_unit: str | None = None
    age: int | timedelta | None = None
    evidence: DataQualityEvidence | None = None
    latest_run: LatestCollectionRun | None = None
    availability_reason: str | None = None


def _aware(value):
    return isinstance(value, datetime) and timezone.is_aware(value)


def _target_is_valid(rule):
    if rule.kind == DataKind.PRICE:
        return (
            isinstance(rule.series_code, str) and bool(rule.series_code)
            and rule.currency_code is None and rule.rate_type is None
        )
    if rule.kind == DataKind.FX:
        return (
            isinstance(rule.currency_code, str) and len(rule.currency_code) == 3
            and rule.series_code is None and rule.rate_type in ExchangeRateObservation.RateType.values
        )
    return rule.series_code is None and rule.currency_code is None and rule.rate_type is None


def _valid_threshold(threshold, kind):
    if kind == DataKind.PRICE:
        return type(threshold) is int and threshold >= 0
    return isinstance(threshold, timedelta) and threshold >= timedelta()


def _observation_query(rule, source, reference, reference_day):
    if rule.kind == DataKind.PRICE:
        rows = PriceObservation.objects.filter(series__source=source, series__code=rule.series_code)
        eligible = valid_market_observations(rows, "series__source_id")
        effective_field = "effective_date"
        cutoff = reference_day
    elif rule.kind == DataKind.FX:
        rows = ExchangeRateObservation.objects.filter(
            source=source, currency_code=rule.currency_code, rate_type=rule.rate_type,
        )
        eligible = valid_market_observations(rows, "source_id")
        effective_field = "effective_at"
        cutoff = reference
    else:
        rows = NewsArticle.objects.filter(source=source)
        eligible = rows.filter(quality_status__in=NewsArticle.QualityStatus.values, published_at__isnull=False)
        effective_field = "published_at"
        cutoff = reference

    collected_field = "collected_at" if rule.kind == DataKind.NEWS else "run__collected_at"
    known_at_reference = Q(**{f"{collected_field}__isnull": True}) | Q(**{f"{collected_field}__lte": reference})
    if rule.kind != DataKind.NEWS:
        known_at_reference &= Q(run__started_at__lte=reference)
        known_at_reference &= Q(run__finished_at__isnull=True) | Q(run__finished_at__lte=reference)
    latest = eligible.filter(known_at_reference, **{f"{effective_field}__lte": cutoff})
    if rule.kind == DataKind.NEWS:
        latest = latest.only("published_at", "collected_at", "original_url", "content_hash")
    else:
        latest = latest.select_related("run__raw_document").defer("run__error", "run__raw_document__payload")
    visible_rows = rows.filter(
        known_at_reference, Q(**{f"{effective_field}__isnull": True}) | Q(**{f"{effective_field}__lte": cutoff}),
    )
    return visible_rows, eligible, latest.order_by(f"-{effective_field}", "-pk"), effective_field


def _latest_run(rule, source, reference):
    runs = CollectionRun.objects.filter(source=source, started_at__lte=reference)
    # Giacaphe uses one Source row for HTML prices and RSS news.
    if rule.kind == DataKind.NEWS:
        runs = runs.filter(source_url=FEED_URL)
    elif rule.source_code == "giacaphe":
        runs = runs.exclude(source_url=FEED_URL)
    row = runs.order_by("-pk").values_list("pk", "status", "started_at", "collected_at", "finished_at").first()
    if row is None:
        return None
    run_id, status, started_at, collected_at, finished_at = row
    if collected_at is not None and collected_at > reference:
        collected_at = None
        status = CollectionRun.Status.RUNNING
    if finished_at is not None and finished_at > reference:
        status = CollectionRun.Status.RUNNING
    return LatestCollectionRun(run_id, status, started_at, collected_at)


def _get_evidence(kind, observation, effective):
    if kind == DataKind.NEWS:
        return DataQualityEvidence(
            observation.pk, None, effective, observation.collected_at, observation.original_url,
            None, None, observation.content_hash,
        )
    run = observation.run
    return DataQualityEvidence(
        observation.pk, observation.revision, effective, run.collected_at, run.source_url,
        run.pk, run.raw_document_id, run.raw_document.content_hash if run.raw_document_id is not None else None,
    )


def _evaluate_source(rule, source, reference, reference_day, result):
    rows, eligible, latest, effective_field = _observation_query(rule, source, reference, reference_day)
    recent_run = _latest_run(rule, source, reference)
    observation = latest.first()
    if observation is None:
        if eligible.exists():
            return result("future_observation", latest_run=recent_run)
        reason = "no_valid_observation" if rows.exists() else "no_observation"
        details = {"latest_run": recent_run, "availability_reason": reason}
        if rule.condition == DataCondition.MISSING:
            if rule.expected_at is None:
                return result("expectation_unconfigured", **details)
            if reference < rule.expected_at:
                return result("expectation_not_due", **details)
            return result(reason, ThresholdStatus.MET, **details)
        return result("threshold_unconfigured" if rule.threshold is None else reason, **details)

    effective = getattr(observation, effective_field)
    age = calendar_age(reference, effective) if rule.kind == DataKind.PRICE else elapsed_age(reference, effective)
    details = {
        "evidence": _get_evidence(rule.kind, observation, effective), "age": age, "latest_run": recent_run,
    }
    if rule.condition == DataCondition.MISSING:
        return result("observation_available", ThresholdStatus.NOT_MET, **details)
    reason = freshness_status(age, rule.threshold)
    status = {
        "stale": ThresholdStatus.MET, "within_threshold": ThresholdStatus.NOT_MET,
        "threshold_unconfigured": ThresholdStatus.UNAVAILABLE,
    }[reason]
    return result(reason, status, **details)


def evaluate_data_quality(rule: DataQualityRule, *, evaluated_at: datetime) -> DataQualityResult:
    """Check the latest valid row as of the reference. Reports evidence without writing events."""
    age_unit = None

    def result(reason, status=ThresholdStatus.UNAVAILABLE, **details):
        return DataQualityResult(rule, evaluated_at, status, reason, age_unit=age_unit, **details)

    if not _aware(evaluated_at):
        return result("invalid_evaluation_time")
    try:
        reference = evaluated_at.astimezone(UTC)
        reference_day = vietnam_date(reference)
    except (ValueError, OverflowError):
        return result("invalid_evaluation_time")
    if rule.condition not in tuple(DataCondition) or rule.kind not in tuple(DataKind):
        return result("unsupported_rule")
    if not isinstance(rule.source_code, str) or not rule.source_code or not _target_is_valid(rule):
        return result("invalid_target")
    if (rule.kind, rule.source_code) not in _INTEGRATED_SOURCES:
        return result("source_not_integrated")
    age_unit = "calendar_days" if rule.kind == DataKind.PRICE else "elapsed_duration"
    if rule.condition == DataCondition.STALE and rule.threshold is not None and not _valid_threshold(rule.threshold, rule.kind):
        return result("invalid_threshold")
    if rule.condition == DataCondition.MISSING and rule.expected_at is not None and not _aware(rule.expected_at):
        return result("invalid_expectation")
    try:
        # A savepoint lets callers continue their transaction after a failed query.
        with transaction.atomic():
            source = Source.objects.filter(code=rule.source_code).first()
            if source is None:
                return result("source_unconfigured")
            return _evaluate_source(rule, source, reference, reference_day, result)
    except DatabaseError:
        return result("query_failed")
