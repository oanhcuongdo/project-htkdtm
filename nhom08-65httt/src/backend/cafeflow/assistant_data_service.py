"""Permission-checked, read-only data access for the development Assistant."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Literal
from urllib.parse import urlsplit, urlunsplit

from django.core.exceptions import ValidationError
from django.conf import settings
from django.core.validators import URLValidator
from django.db import DatabaseError
from django.db.models import F, Q, Window
from django.db.models.functions import RowNumber
from django.utils import timezone

from market.models import CollectionRun, ExchangeRateObservation
from market.views import current_prices

from .assistant_question_groups import get_question_group
from .assistant_selection import SelectionError, select_question
from .data_freshness import (
    VIETNAM_TIME_ZONE,
    calendar_age,
    elapsed_age,
    freshness_limit as _freshness_limit,
    freshness_status,
    valid_market_observations,
    vietnam_date,
)
from .news_read import can_read_news
from .price_alerts import price_pair_as_of
from .price_history import price_change
from .assistant_news_fixture import ASSISTANT_MARKET_NEWS_FIXTURE


class AssistantAccessDenied(PermissionError):
    """The caller is not allowed to read the requested Assistant data."""


class AssistantDataServiceError(RuntimeError):
    """A safe, stable data access error that contains no database details."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


class AssistantInputError(ValueError):
    """The internal service received an invalid or unsupported parameter."""


@dataclass(frozen=True)
class AssistantDataRecord:
    """Internal source record; this is not a contract evidence schema."""

    label: str
    value: str | None
    unit: str | None
    source: str
    source_url: str | None
    observed_at: date | datetime | None
    retrieved_at: datetime | None
    is_stale: bool | None
    freshness_status: str | None
    attributes: tuple[tuple[str, str], ...] = ()
    record_id: int | str | None = None


@dataclass(frozen=True)
class AssistantDataResult:
    """Internal availability result, kept separate from API contract statuses."""

    group_id: str
    availability: Literal["available", "no_data", "policy_pending", "needs_clarification"]
    records: tuple[AssistantDataRecord, ...] = ()
    reason_code: str | None = None
    as_of: datetime | None = None


_MARKET_PERMISSIONS = {
    "coffee_prices": (
        "market.view_source", "market.view_priceseries", "market.view_priceobservation",
        "market.view_collectionrun",
    ),
    "exchange_rates": (
        "market.view_source", "market.view_exchangerateobservation", "market.view_collectionrun",
    ),
    "market_movements": (
        "market.view_source", "market.view_priceseries", "market.view_priceobservation",
        "market.view_collectionrun",
    ),
    "market_news": (),
    "data_freshness": (
        "market.view_source", "market.view_priceseries", "market.view_priceobservation",
        "market.view_exchangerateobservation", "market.view_collectionrun",
    ),
}
_SOURCE_DOMAINS = {
    "ico": "ico.org",
    "giacaphe": "giacaphe.com",
    "vietcombank": "vietcombank.com.vn",
    "frankfurter": "frankfurter.dev",
}
_HTTPS_URL = URLValidator(schemes=["https"])
MAX_ASSISTANT_OBSERVATIONS = 24


def assert_assistant_data_access(user, group_id: str) -> None:
    """Apply the shared role and per-group model permissions without querying market data."""
    if not can_read_news(user):
        raise AssistantAccessDenied("assistant_access_denied")
    if group_id not in _MARKET_PERMISSIONS:
        raise AssistantInputError("unsupported_group")
    required_permissions = _MARKET_PERMISSIONS[group_id]
    if not all(user.has_perm(permission) for permission in required_permissions):
        raise AssistantAccessDenied("assistant_data_permission_denied")


def _safe_source_url(source_code: str, url: str | None) -> str | None:
    domain = _SOURCE_DOMAINS.get(source_code)
    if not domain or not url:
        return None
    try:
        _HTTPS_URL(url)
        parsed = urlsplit(url)
        if (
            not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.port not in (None, 443)
            or not (parsed.hostname == domain or parsed.hostname.endswith(f".{domain}"))
        ):
            return None
    except (ValidationError, ValueError, TypeError):
        return None
    return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, "", ""))


def _reference_time(as_of: datetime | None) -> datetime:
    reference = timezone.now() if as_of is None else as_of
    if not isinstance(reference, datetime) or timezone.is_naive(reference):
        raise AssistantInputError("invalid_reference_time")
    return reference


def _validate_call(group_id: object, question: object, filters: object) -> str:
    if not isinstance(group_id, str) or get_question_group(group_id) is None:
        raise AssistantInputError("unsupported_group")
    if not isinstance(question, str) or not question.strip() or len(question) > 1000:
        raise AssistantInputError("invalid_question")
    # No public filters are approved yet. Never pass caller-provided ORM criteria through.
    if filters is not None and (not isinstance(filters, dict) or filters):
        raise AssistantInputError("unsupported_filters")
    return group_id


def _known_at(reference: datetime):
    return (
        Q(run__started_at__lte=reference)
        & (Q(run__finished_at__isnull=True) | Q(run__finished_at__lte=reference))
        & (Q(run__collected_at__isnull=True) | Q(run__collected_at__lte=reference))
    )


def _price_observations(reference: datetime, selection=None):
    query = current_prices().select_related(None).select_related(
        "series__source", "run",
    ).defer("run__error").filter(
        (
            Q(series__commodity__iexact="coffee")
            | Q(
                series__source__code="ico",
                series__commodity__in=("robusta", "arabica"),
            )
        ),
        effective_date__lte=vietnam_date(reference),
    ).filter(_known_at(reference))
    if selection and selection.source:
        query = query.filter(series__source__code=selection.source)
    if selection and selection.series:
        market, currency, unit = ("vietnam_national_average", "VND", "vnd_per_kg") if (
            selection.price_type == "domestic"
        ) else ("global", "USD", "usd_cent_per_lb")
        query = query.filter(series__code=selection.series, series__price_type=selection.price_type,
                             series__market=market, series__currency=currency,
                             series__unit=unit, series__contract_code="")
    if selection and selection.start:
        query = query.filter(effective_date__range=(selection.start, selection.end))
    query = valid_market_observations(query, "series__source_id")
    if selection is not None:
        query = query.annotate(assistant_latest_rank=Window(
            expression=RowNumber(), partition_by=("series_id",),
            order_by=(F("effective_date").desc(), F("pk").desc()),
        )).filter(assistant_latest_rank=1)
    return query.order_by(
        "series__source__code", "series__code", "-effective_date", "-pk",
    )


def _fx_observations(reference: datetime, selection=None):
    if selection is None:
        source_filter = {"source__code": "vietcombank"}
    elif selection.source:
        source_filter = {"source__code": selection.source}
    else:
        source_filter = {"source__code__in": ("vietcombank", "frankfurter")}
    query = ExchangeRateObservation.objects.filter(
        **source_filter,
        effective_at__lte=reference,
    ).filter(_known_at(reference))
    if selection and selection.currencies:
        query = query.filter(currency_code__in=selection.currencies)
    if selection and selection.rate_type:
        query = query.filter(rate_type=selection.rate_type)
    if selection and selection.start:
        query = query.filter(
            effective_at__gte=datetime.combine(selection.start, time.min, VIETNAM_TIME_ZONE),
            effective_at__lt=datetime.combine(selection.end + timedelta(days=1), time.min, VIETNAM_TIME_ZONE),
        )
    query = valid_market_observations(query, "source_id").annotate(
        assistant_latest_rank=Window(
            expression=RowNumber(),
            partition_by=("source_id", "currency_code", "rate_type"),
            order_by=(F("effective_at").desc(), F("pk").desc()),
        ),
    ).filter(assistant_latest_rank=1)
    return query.select_related("source", "run").defer(
        "run__error",
    ).order_by("currency_code", "rate_type")


def _price_record(row, reference: datetime) -> AssistantDataRecord | None:
    value = row.value
    if (
        type(getattr(row, "pk", None)) is not int or row.pk < 1
        or
        not isinstance(value, Decimal) or not value.is_finite() or value <= 0
        or type(row.effective_date) is not date
    ):
        return None
    series = row.series
    source = series.source
    if not source or not source.code or not source.name or not series.unit or not series.currency:
        return None
    retrieved_at = row.run.collected_at
    if retrieved_at is not None and (not isinstance(retrieved_at, datetime) or timezone.is_naive(retrieved_at)):
        return None
    age = calendar_age(reference, row.effective_date)
    threshold = (_freshness_limit("CAFEFLOW_ASSISTANT_ICO_MAX_AGE_DAYS")
                 if source.code == "ico" and series.code == "robustas" else None)
    freshness = freshness_status(age, threshold)
    return AssistantDataRecord(
        label=series.name,
        value=format(value, "f"),
        unit=series.unit,
        source=source.name,
        source_url=_safe_source_url(source.code, row.run.source_url),
        observed_at=row.effective_date,
        retrieved_at=retrieved_at,
        is_stale=(freshness == "stale") if freshness != "threshold_unconfigured" else None,
        freshness_status=freshness,
        record_id=row.pk,
        attributes=(
            ("series_id", str(series.pk)),
            ("series", series.code),
            ("commodity", series.commodity),
            ("price_type", series.price_type),
            ("currency", series.currency),
            ("source_code", source.code),
            ("revision", str(row.revision)),
        ),
    )


def _fx_record(row, reference: datetime) -> AssistantDataRecord | None:
    value = row.value
    if (
        type(getattr(row, "pk", None)) is not int or row.pk < 1
        or
        not isinstance(value, Decimal) or not value.is_finite() or value <= 0
        or not isinstance(row.effective_at, datetime) or timezone.is_naive(row.effective_at)
    ):
        return None
    source = row.source
    if not source or not source.code or not source.name or not row.currency_code or not row.currency_name:
        return None
    retrieved_at = row.run.collected_at
    if retrieved_at is not None and (not isinstance(retrieved_at, datetime) or timezone.is_naive(retrieved_at)):
        return None
    hours = _freshness_limit("CAFEFLOW_ASSISTANT_VCB_MAX_AGE_HOURS") if source.code == "vietcombank" else None
    freshness = freshness_status(elapsed_age(reference, row.effective_at),
                                 timedelta(hours=hours) if hours is not None else None)
    return AssistantDataRecord(
        label=f"{row.currency_name} · {row.get_rate_type_display()}",
        value=format(value, "f"),
        unit=f"VND/{row.currency_code}",
        source=source.name,
        source_url=_safe_source_url(source.code, row.run.source_url),
        observed_at=row.effective_at,
        retrieved_at=retrieved_at,
        is_stale=(freshness == "stale") if freshness != "threshold_unconfigured" else None,
        freshness_status=freshness,
        record_id=row.pk,
        attributes=(
            ("currency_code", row.currency_code),
            ("currency_name", row.currency_name),
            ("rate_type", row.rate_type),
            ("revision", str(row.revision)),
            ("source_code", source.code),
        ),
    )


def _collection_records(reference: datetime, source_code=None) -> tuple[AssistantDataRecord, ...]:
    runs = CollectionRun.objects.filter(
        source__code__in=tuple(_SOURCE_DOMAINS), started_at__lte=reference,
    )
    if source_code:
        runs = runs.filter(source__code=source_code)
    runs = runs.select_related("source").defer("error", "source_url").order_by(
        "source__code", "-started_at", "-pk",
    ).distinct("source__code")[:len(_SOURCE_DOMAINS)]

    records = []
    for run in runs:
        records.append(AssistantDataRecord(
            label="Lần thu thập gần nhất",
            value=run.status,
            unit=None,
            source=run.source.name,
            # Collection Run API deliberately does not expose the collector URL.
            source_url=None,
            observed_at=None,
            retrieved_at=run.collected_at if run.collected_at and run.collected_at <= reference else None,
            is_stale=None,
            freshness_status="threshold_unconfigured",
            record_id=run.pk,
            attributes=(
                ("source_code", run.source.code),
                ("started_at", run.started_at.isoformat()),
                ("finished_at", run.finished_at.isoformat() if run.finished_at else ""),
            ),
        ))
    return tuple(records)


def fetch_assistant_data(
    user,
    group_id: object,
    question: object,
    *,
    filters: object = None,
    as_of: datetime | None = None,
) -> AssistantDataResult:
    """Read validated market data for an authorized user; never writes or calls providers."""
    group_id = _validate_call(group_id, question, filters)
    assert_assistant_data_access(user, group_id)
    reference = _reference_time(as_of)
    try:
        selection = select_question(group_id, question, vietnam_date(reference))
    except SelectionError as error:
        return AssistantDataResult(group_id, "needs_clarification", reason_code=str(error), as_of=reference)

    # Source rights and business policy are deliberately fail-closed until owners confirm them.
    if group_id == "market_news":
        record = AssistantDataRecord(
            label="Fixture only",
            value=ASSISTANT_MARKET_NEWS_FIXTURE[0]["display_text"],
            unit=None,
            source="Assistant synthetic fixture",
            source_url=None,
            observed_at=None,
            retrieved_at=None,
            is_stale=None,
            freshness_status="threshold_unconfigured",
            attributes=(("fixture_only", "true"), ("fixture_id", ASSISTANT_MARKET_NEWS_FIXTURE[0]["fixture_id"])),
        )
        return AssistantDataResult(group_id, "available", records=(record,), as_of=reference)

    try:
        if group_id == "coffee_prices":
            rows = _price_observations(reference, selection)[:1]
            selected = next((
                row for row in rows
                if row.series.source.code == selection.source and row.series.code == selection.series
            ), None)
            records = () if selected is None else tuple(
                record for record in (_price_record(selected, reference),) if record is not None
            )
        elif group_id == "market_movements":
            rows = _price_observations(reference, selection)[:1]
            selected = next((
                row for row in rows
                if row.series.source.code == selection.source and row.series.code == selection.series
            ), None)
            if selected is None:
                records = ()
            else:
                current, previous = price_pair_as_of(selected.series_id, evaluated_at=reference)
                current_record = _price_record(current, reference) if current is not None else None
                previous_record = _price_record(previous, reference) if previous is not None else None
                if current_record is None:
                    records = ()
                elif previous_record is None:
                    records = (replace(
                        current_record, attributes=current_record.attributes + (
                            ("movement_status", "previous_observation_missing"),
                        ),
                    ),)
                elif (
                    current.series_id != previous.series_id
                    or current.series.source_id != previous.series.source_id
                    or current.series.unit != previous.series.unit
                ):
                    records = ()
                else:
                    change = price_change(current.value, previous.value)
                    if change is None:
                        records = ()
                    else:
                        current_record = replace(
                            current_record, attributes=current_record.attributes + (
                                ("movement_status", change["direction"]),
                                ("change_value", format(change["difference"], "f")),
                                ("change_percent", format(change["percentage"], "f")),
                                ("previous_record_id", str(previous.pk)),
                                ("previous_value", format(previous.value, "f")),
                                ("previous_effective_at", previous.effective_date.isoformat()),
                            ),
                        )
                        previous_record = replace(
                            previous_record,
                            label=f"{previous_record.label} (previous observation)",
                            attributes=previous_record.attributes + (("movement_status", "previous_observation"),),
                        )
                        records = (current_record, previous_record)
        elif group_id == "exchange_rates":
            records = tuple(
                record for row in _fx_observations(reference, selection)[:MAX_ASSISTANT_OBSERVATIONS]
                if (record := _fx_record(row, reference)) is not None
            )
        else:
            runs = _collection_records(reference, selection.source)
            max_prices = MAX_ASSISTANT_OBSERVATIONS - len(runs)
            if selection.source is None:
                max_prices //= 2
            price_rows = () if selection.source in ("vietcombank", "frankfurter") else _price_observations(
                reference, selection,
            )[:max_prices]
            fx_rows = () if selection.source not in (None, "vietcombank", "frankfurter") else _fx_observations(
                reference, selection,
            )[:MAX_ASSISTANT_OBSERVATIONS - len(runs) - len(price_rows)]
            records = runs + tuple(
                record for row in price_rows if (record := _price_record(row, reference)) is not None
            ) + tuple(record for row in fx_rows if (record := _fx_record(row, reference)) is not None)
    except DatabaseError:
        raise AssistantDataServiceError("data_source_error") from None

    if not records:
        return AssistantDataResult(group_id, "no_data", reason_code="no_valid_observations", as_of=reference)
    return AssistantDataResult(group_id, "available", records=records, as_of=reference)
