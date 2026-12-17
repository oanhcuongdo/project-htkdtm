"""Select traceable market observations for a new procurement scenario."""

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from enum import StrEnum

from django.utils import timezone

from cafeflow.data_freshness import (
    VIETNAM_TIME_ZONE, calendar_age, elapsed_age, freshness_status, valid_market_observations, vietnam_date,
)
from cafeflow.price_conversion import validate_price_metadata
from cafeflow.procurement_cost import ProcurementCost, calculate_procurement_cost_from_price
from market.models import CollectionRun, ExchangeRateObservation, PriceObservation, Source


_FX_SOURCE = "vietcombank"  # The existing VCB collector supplies VND per unit of foreign currency.
_REFERENCE_FX_SOURCE = "frankfurter"  # Open-source blended reference FX (USD/VND).
_VCB_RATE_TYPES = {
    ExchangeRateObservation.RateType.CASH_BUY,
    ExchangeRateObservation.RateType.TRANSFER_BUY,
    ExchangeRateObservation.RateType.SELL,
}


class ProcurementInputError(ValueError):
    def __init__(self, code: str, message: str, *, field: str):
        super().__init__(message)
        self.code = code
        self.field = field


class SelectionMode(StrEnum):
    HISTORICAL_REFERENCE = "historical_reference"
    CURRENT_PLANNING = "current_planning"


@dataclass(frozen=True)
class CollectionTrace:
    source_code: str
    source_name: str
    source_url: str
    run_id: int
    run_started_at: datetime
    collected_at: datetime | None
    raw_document_id: int | None
    content_hash: str | None


@dataclass(frozen=True)
class PriceInput:
    price_observation_id: int
    price_series_id: int
    series_code: str
    series_name: str
    commodity: str
    market: str
    contract_code: str
    currency: str
    unit: str
    price_type: str
    value: Decimal
    effective_date: date
    revision: int
    trace: CollectionTrace


@dataclass(frozen=True)
class FxInput:
    fx_observation_id: int
    currency_code: str
    rate_type: str
    value: Decimal
    effective_at: datetime
    revision: int
    trace: CollectionTrace


@dataclass(frozen=True)
class Freshness:
    age: int | timedelta
    threshold: int | timedelta | None
    status: str


@dataclass(frozen=True)
class ProcurementInputs:
    reference_at: datetime
    reference_date: date
    fx_reference_at: datetime | None
    price: PriceInput
    fx: FxInput | None
    price_freshness: Freshness
    fx_freshness: Freshness | None
    cost: ProcurementCost
    selection_mode: SelectionMode = SelectionMode.HISTORICAL_REFERENCE
    fx_age_at_reference: timedelta | None = None
    fx_effective_date: date | None = None
    fx_price_date_delta_days: int | None = None


def _validate_id(value: int | None, field: str) -> None:
    if value is not None and (type(value) is not int or not 0 < value <= 2**63 - 1):
        raise ProcurementInputError("invalid_observation_selector", "Select a positive identifier.", field=field)


def _trace(source: Source, run: CollectionRun) -> CollectionTrace:
    return CollectionTrace(
        source_code=source.code, source_name=source.name, source_url=run.source_url,
        run_id=run.pk, run_started_at=run.started_at, collected_at=run.collected_at,
        raw_document_id=run.raw_document_id, content_hash=run.raw_document.content_hash if run.raw_document else None,
    )


def _check_selected(row, kind, source_id, field):
    if row is None:
        raise ProcurementInputError(f"{kind}_not_found", "No matching observation was found.", field=field)
    if not row.is_current:
        raise ProcurementInputError(f"{kind}_not_current", "This revision has been superseded.", field=field)
    if (not row.value.is_finite() or row.value <= 0 or row.run.source_id != source_id
            or row.run.status != CollectionRun.Status.SUCCEEDED):
        raise ProcurementInputError(f"{kind}_invalid", "This observation is invalid for a new scenario.", field=field)


def _select_price(observation_id, series_id, reference_date):
    rows = PriceObservation.objects.select_related("series__source", "run__raw_document").defer(
        "run__raw_document__payload", "run__error",
    )
    if observation_id is None:
        price = valid_market_observations(rows, "series__source_id").filter(
            series_id=series_id, effective_date__lte=reference_date,
        ).order_by("-effective_date", "-id").first()
        if price is None:
            raise ProcurementInputError("price_not_found", "No valid price exists for this series by the reference date.",
                                        field="price_series_id")
    else:
        field = "price_observation_id"
        price = rows.filter(pk=observation_id).first()
        _check_selected(price, "price", price.series.source_id if price else None, field)
        if series_id is not None and price.series_id != series_id:
            raise ProcurementInputError("price_series_mismatch", "Price belongs to another series.", field=field)
        if price.effective_date > reference_date:
            raise ProcurementInputError("price_after_reference", "Price is later than the reference date.", field=field)
    series = price.series
    validate_price_metadata(currency=series.currency, unit=series.unit, price_type=series.price_type)
    return PriceInput(
        price_observation_id=price.pk, price_series_id=series.pk, series_code=series.code, series_name=series.name,
        commodity=series.commodity, market=series.market, contract_code=series.contract_code, currency=series.currency,
        unit=series.unit, price_type=series.price_type, value=price.value, effective_date=price.effective_date,
        revision=price.revision, trace=_trace(series.source, price.run),
    )


def _select_fx(observation_id, rate_type, reference_at, *, exclusive):
    rows = ExchangeRateObservation.objects.select_related("source", "run__raw_document").defer(
        "run__raw_document__payload", "run__error",
    )
    if rate_type is not None and rate_type not in ExchangeRateObservation.RateType.values:
        raise ProcurementInputError("unsupported_fx_rate_type", "Select a supported FX rate type.", field="fx_rate_type")
    if observation_id is None:
        if rate_type is None:
            raise ProcurementInputError("fx_required", "Select an FX observation or rate type.", field="fx_rate_type")
        source_codes = (_REFERENCE_FX_SOURCE, _FX_SOURCE) if rate_type == ExchangeRateObservation.RateType.REFERENCE else (_FX_SOURCE,)
        cutoff = "effective_at__lt" if exclusive else "effective_at__lte"
        fx = valid_market_observations(rows, "source_id").filter(
            source__code__in=source_codes, currency_code="USD", rate_type=rate_type, **{cutoff: reference_at},
        ).order_by("-effective_at", "-id").first()
        if fx is None:
            raise ProcurementInputError("fx_not_found", "No compatible FX observation exists by the FX cutoff.",
                                        field="fx_rate_type")
    else:
        field = "fx_observation_id"
        fx = rows.filter(pk=observation_id).first()
        _check_selected(fx, "fx", fx.source_id if fx else None, field)
        valid_vcb = fx.source.code == _FX_SOURCE and fx.rate_type in _VCB_RATE_TYPES
        valid_ref = fx.source.code == _REFERENCE_FX_SOURCE and fx.rate_type == ExchangeRateObservation.RateType.REFERENCE
        if not (valid_vcb or valid_ref) or fx.currency_code != "USD":
            raise ProcurementInputError("fx_pair_mismatch", "FX must be a supported VND per USD observation.", field=field)
        if fx.rate_type not in ExchangeRateObservation.RateType.values or (rate_type and fx.rate_type != rate_type):
            raise ProcurementInputError("fx_rate_type_mismatch", "FX observation does not match the selected rate type.",
                                        field=field)
        if fx.effective_at > reference_at or (exclusive and fx.effective_at == reference_at):
            raise ProcurementInputError("fx_after_reference", "FX observation is later than the allowed cutoff.",
                                        field=field)
    return FxInput(
        fx_observation_id=fx.pk, currency_code=fx.currency_code, rate_type=fx.rate_type, value=fx.value,
        effective_at=fx.effective_at, revision=fx.revision, trace=_trace(fx.source, fx.run),
    )


def _freshness(age, threshold):
    return Freshness(age, threshold, freshness_status(age, threshold))


def prepare_procurement_inputs(
    *, quantity_kg: Decimal, budget_vnd: Decimal, reference_at: datetime,
    price_observation_id: int | None = None, price_series_id: int | None = None,
    fx_observation_id: int | None = None, fx_rate_type: str | None = None,
    simulated_fx_vnd: Decimal | None = None,
    max_price_age_days: int | None = None, max_fx_age: timedelta | None = None,
    selection_mode: str = SelectionMode.HISTORICAL_REFERENCE,
) -> ProcurementInputs:
    """Select present revisions based on effective times, then run CF-007A/B."""
    try:
        mode = SelectionMode(selection_mode)
    except ValueError as error:
        raise ProcurementInputError(
            "unsupported_selection_mode", "Select a supported procurement mode.", field="selection_mode",
        ) from error
    for value, field in ((price_observation_id, "price_observation_id"), (price_series_id, "price_series_id"),
                         (fx_observation_id, "fx_observation_id")):
        _validate_id(value, field)
    if price_observation_id is None and price_series_id is None:
        raise ProcurementInputError("price_required", "Select a price observation or series.", field="price_series_id")
    if not isinstance(reference_at, datetime) or timezone.is_naive(reference_at):
        raise ProcurementInputError("invalid_reference_at", "Reference time must include a time zone.",
                                    field="reference_at")
    try:
        reference_date = vietnam_date(reference_at)
        reference_at = reference_at.astimezone(UTC)
    except (ValueError, OverflowError) as error:
        raise ProcurementInputError("invalid_reference_at", "Reference time is out of range.",
                                    field="reference_at") from error
    if max_price_age_days is not None and (type(max_price_age_days) is not int or max_price_age_days < 0):
        raise ProcurementInputError("invalid_freshness_threshold", "Price age limit must be nonnegative days.",
                                    field="max_price_age_days")
    if max_fx_age is not None and (not isinstance(max_fx_age, timedelta) or max_fx_age < timedelta(0)):
        raise ProcurementInputError("invalid_freshness_threshold", "FX age limit must be a nonnegative duration.",
                                    field="max_fx_age")

    price = _select_price(price_observation_id, price_series_id, reference_date)
    fx = None
    fx_reference_at = None
    fx_freshness = None
    fx_age_at_reference = None
    fx_effective_date = None
    fx_price_date_delta_days = None
    if price.currency == "USD":
        historical_cutoff = mode == SelectionMode.HISTORICAL_REFERENCE and price.effective_date < reference_date
        fx_reference_at = reference_at
        if historical_cutoff:
            next_day = price.effective_date + timedelta(days=1)
            fx_reference_at = datetime.combine(next_day, time.min, VIETNAM_TIME_ZONE).astimezone(UTC)
        if simulated_fx_vnd is not None and fx_observation_id is None and fx_rate_type is None:
            if not isinstance(simulated_fx_vnd, Decimal) or not simulated_fx_vnd.is_finite() or simulated_fx_vnd <= 0:
                raise ProcurementInputError("invalid_simulated_fx", "Simulated FX rate must be positive.", field="simulated_fx_vnd")
            fx = FxInput(
                fx_observation_id=0, currency_code="USD", rate_type="simulated", value=simulated_fx_vnd,
                effective_at=fx_reference_at, revision=1,
                trace=CollectionTrace(
                    source_code="simulation_fx", source_name="Tỷ giá giả định [MO PHONG]",
                    source_url="", run_id=0, run_started_at=fx_reference_at, collected_at=fx_reference_at,
                    raw_document_id=None, content_hash=None,
                ),
            )
            fx_freshness = _freshness(timedelta(0), max_fx_age)
            fx_age_at_reference = timedelta(0)
            fx_effective_date = vietnam_date(fx_reference_at)
            fx_price_date_delta_days = (fx_effective_date - price.effective_date).days
        else:
            fx = _select_fx(fx_observation_id, fx_rate_type, fx_reference_at, exclusive=historical_cutoff)
            fx_freshness = _freshness(elapsed_age(fx_reference_at, fx.effective_at), max_fx_age)
            fx_age_at_reference = elapsed_age(reference_at, fx.effective_at)
            fx_effective_date = vietnam_date(fx.effective_at)
            fx_price_date_delta_days = (fx_effective_date - price.effective_date).days
    elif fx_observation_id is not None or fx_rate_type is not None:
        field = "fx_observation_id" if fx_observation_id is not None else "fx_rate_type"
        raise ProcurementInputError("fx_not_applicable", "A VND price does not use FX.", field=field)

    cost = calculate_procurement_cost_from_price(
        quantity_kg=quantity_kg, budget_vnd=budget_vnd, price=price.value,
        currency=price.currency, unit=price.unit, price_type=price.price_type, fx_vnd_per_usd=fx.value if fx else None,
    )
    return ProcurementInputs(
        reference_at=reference_at, reference_date=reference_date, fx_reference_at=fx_reference_at,
        price=price, fx=fx, cost=cost, fx_freshness=fx_freshness,
        price_freshness=_freshness(calendar_age(reference_at, price.effective_date), max_price_age_days),
        selection_mode=mode, fx_age_at_reference=fx_age_at_reference, fx_effective_date=fx_effective_date,
        fx_price_date_delta_days=fx_price_date_delta_days,
    )
