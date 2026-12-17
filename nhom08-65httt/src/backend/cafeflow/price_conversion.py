"""Decimal-only reference price conversion for procurement scenarios."""

from decimal import Context, Decimal, DecimalException, ROUND_HALF_EVEN, localcontext


KG_PER_TONNE = Decimal("1000")
KG_PER_POUND = Decimal("0.45359237")
USD_PER_CENT = Decimal("0.01")
_ONE = Decimal("1")
_CONTEXT = Context(prec=34, rounding=ROUND_HALF_EVEN)

_UNIT_METADATA = {
    "vnd_per_kg": ("VND", "domestic"),
    "usd_per_tonne": ("USD", "futures_republished"),
    "usd_cent_per_lb": ("USD", "indicator"),
    "usd_cent_per_lb_futures": ("USD", "futures_republished"),
}


class PriceConversionError(ValueError):
    """A conversion error with a stable code for callers to map."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _require_positive_decimal(value: Decimal, *, code: str, label: str) -> None:
    if not isinstance(value, Decimal) or not value.is_finite() or value <= 0:
        raise PriceConversionError(code, f"{label} must be a finite, positive Decimal.")


def _per_kg(
    price: Decimal, kg_per_unit: Decimal, *, rate: Decimal = _ONE, price_scale: Decimal = _ONE,
) -> Decimal:
    try:
        with localcontext(_CONTEXT):
            # The products are exact for the current price and FX schema. Divide only once.
            result = price * price_scale * rate / kg_per_unit
    except DecimalException as error:
        raise PriceConversionError("conversion_out_of_range", "Price conversion is out of range.") from error
    if not result.is_finite() or result <= 0:
        raise PriceConversionError("conversion_out_of_range", "Price conversion is out of range.")
    return result


def ico_cents_per_lb_to_usd_per_kg(price: Decimal) -> Decimal:
    """Convert an ICO indicator value in US cents/lb to USD/kg."""
    _require_positive_decimal(price, code="invalid_price", label="Price")
    return _per_kg(price, KG_PER_POUND, price_scale=USD_PER_CENT)


def validate_price_metadata(*, currency: str, unit: str, price_type: str) -> None:
    """Validate the currency, unit and price type as a combination."""
    metadata = _UNIT_METADATA.get(unit) if isinstance(unit, str) else None
    if metadata is None:
        raise PriceConversionError("unsupported_unit", "Price unit is not supported.")
    expected_currency, expected_price_type = metadata
    if currency != expected_currency:
        raise PriceConversionError("unsupported_currency", "Currency does not match the price unit.")
    if price_type != expected_price_type:
        raise PriceConversionError("unsupported_price_type", "Price type does not match the price unit.")


def convert_price_to_vnd_per_kg(
    price: Decimal, *, currency: str, unit: str, price_type: str,
    fx_vnd_per_usd: Decimal | None = None,
) -> Decimal:
    """Return the reference VND/kg for an already selected price and optional USD rate."""
    _require_positive_decimal(price, code="invalid_price", label="Price")
    validate_price_metadata(currency=currency, unit=unit, price_type=price_type)

    if fx_vnd_per_usd is not None:
        _require_positive_decimal(fx_vnd_per_usd, code="invalid_exchange_rate", label="VND/USD rate")
    if currency == "VND":
        return price
    if fx_vnd_per_usd is None:
        raise PriceConversionError("missing_exchange_rate", "A VND/USD rate is required for USD prices.")
    if unit == "usd_per_tonne":
        return _per_kg(price, KG_PER_TONNE, rate=fx_vnd_per_usd)
    return _per_kg(price, KG_PER_POUND, rate=fx_vnd_per_usd, price_scale=USD_PER_CENT)
