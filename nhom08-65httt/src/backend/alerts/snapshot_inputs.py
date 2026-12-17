"""Read typed procurement inputs from schema 1.0 of an immutable snapshot."""

from datetime import datetime
from decimal import Decimal

from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime, parse_duration

from cafeflow.procurement_cost import ProcurementCost
from cafeflow.procurement_inputs import CollectionTrace, Freshness, FxInput, PriceInput, ProcurementInputs, SelectionMode


def snapshot_decimal(value):
    if not isinstance(value, str):
        raise ValueError("Expected a decimal string.")
    number = Decimal(value)
    if not number.is_finite():
        raise ValueError("Expected a finite decimal.")
    return number


def aware_datetime(value):
    parsed = parse_datetime(value) if isinstance(value, str) else None
    if not isinstance(parsed, datetime) or timezone.is_naive(parsed):
        raise ValueError("Expected an aware datetime.")
    return parsed


def _optional(converter, value):
    return None if value is None else converter(value)


def _required(converter, value):
    parsed = converter(value)
    if parsed is None:
        raise ValueError("Invalid snapshot value.")
    return parsed


def _trace(data):
    return CollectionTrace(**(data | {
        "source_url": "",
        "run_started_at": aware_datetime(data["run_started_at"]),
        "collected_at": _optional(aware_datetime, data["collected_at"]),
    }))


def _fx(data):
    return FxInput(**(data | {
        "value": snapshot_decimal(data["value"]),
        "effective_at": aware_datetime(data["effective_at"]),
        "trace": _trace(data["trace"]),
    }))


def _duration(value):
    return _required(parse_duration, value)


def _fx_freshness(data):
    return Freshness(**(data | {
        "age": _duration(data["age"]), "threshold": _optional(_duration, data["threshold"]),
    }))


def read_snapshot_inputs(data) -> ProcurementInputs:
    if not isinstance(data, dict) or data.get("schema_version") != "1.0":
        raise ValueError("Unsupported snapshot schema.")
    price = data["price"]
    cost_fields = data["cost"]
    if type(cost_fields["over_budget"]) is not bool:
        raise ValueError("Expected a boolean budget flag.")
    cost = ProcurementCost(**{
        key: value if key == "over_budget" else snapshot_decimal(value) for key, value in cost_fields.items()
    })
    return ProcurementInputs(
        reference_at=aware_datetime(data["reference_at"]),
        reference_date=_required(parse_date, data["reference_date"]),
        fx_reference_at=_optional(aware_datetime, data["fx_reference_at"]),
        price=PriceInput(**(price | {
            "effective_date": _required(parse_date, price["effective_date"]),
            "value": snapshot_decimal(price["value"]),
            "trace": _trace(price["trace"]),
        })),
        fx=_optional(_fx, data["fx"]),
        price_freshness=Freshness(**data["price_freshness"]),
        fx_freshness=_optional(_fx_freshness, data["fx_freshness"]),
        cost=cost,
        selection_mode=SelectionMode(data["selection_mode"]),
        fx_age_at_reference=_optional(_duration, data["fx_age_at_reference"]),
        fx_effective_date=_optional(lambda value: _required(parse_date, value), data["fx_effective_date"]),
        fx_price_date_delta_days=data["fx_price_date_delta_days"],
    )
