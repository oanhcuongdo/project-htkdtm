"""Reference procurement cost and budget comparison for selected inputs."""

from dataclasses import dataclass
from decimal import (
    Context,
    Decimal,
    DecimalException,
    DivisionByZero,
    InvalidOperation,
    Overflow,
    ROUND_HALF_UP,
    localcontext,
)

from cafeflow.price_conversion import convert_price_to_vnd_per_kg


_DONG = Decimal("1")
_PERCENT_STEP = Decimal("0.01")
_HUNDRED = Decimal("100")
_MONEY_CONTEXT = Context(
    prec=34, rounding=ROUND_HALF_UP, traps=[InvalidOperation, DivisionByZero, Overflow],
)


class ProcurementCostError(ValueError):
    """A calculation or validation failure that the caller can map to its API."""

    def __init__(self, code: str, message: str, *, field: str | None = None):
        super().__init__(message)
        self.code = code
        self.field = field


@dataclass(frozen=True)
class ProcurementCost:
    quantity_kg: Decimal
    reference_price_vnd_per_kg: Decimal
    budget_vnd: Decimal
    reference_cost_vnd: Decimal
    budget_delta_vnd: Decimal
    budget_delta_pct: Decimal
    over_budget: bool


def calculate_procurement_cost(
    *, quantity_kg: Decimal, budget_vnd: Decimal, reference_price_vnd_per_kg: Decimal,
) -> ProcurementCost:
    """Calculate reference cost and the signed difference from a whole-dong budget."""
    for field, value, code in (
        ("quantity_kg", quantity_kg, "invalid_quantity_kg"),
        ("budget_vnd", budget_vnd, "invalid_budget_vnd"),
        ("reference_price_vnd_per_kg", reference_price_vnd_per_kg, "invalid_reference_price"),
    ):
        if not isinstance(value, Decimal) or not value.is_finite() or value <= 0:
            raise ProcurementCostError(code, f"{field} must be a finite, positive Decimal.", field=field)
    try:
        with localcontext(_MONEY_CONTEXT) as money_context:
            if budget_vnd != budget_vnd.to_integral_value():
                raise ProcurementCostError(
                    "fractional_budget_vnd", "Budget must be a whole number of dong.", field="budget_vnd",
                )
            budget = budget_vnd.quantize(_DONG)
            # Preserve every input digit through multiplication, including near a half-dong boundary.
            with localcontext(money_context) as product_context:
                product_context.prec = max(
                    money_context.prec,
                    len(quantity_kg.as_tuple().digits) + len(reference_price_vnd_per_kg.as_tuple().digits),
                )
                unrounded_cost = quantity_kg * reference_price_vnd_per_kg
            cost = unrounded_cost.quantize(_DONG)
            delta = cost - budget
            # The ratio uses two bounded integers. Keep guard digits until rounding to percent cents.
            with localcontext(money_context) as percent_context:
                percent_context.prec = 2 * money_context.prec + 4
                percent = (delta * _HUNDRED / budget).quantize(_PERCENT_STEP)
    except DecimalException as error:
        raise ProcurementCostError("calculation_out_of_range", "Procurement calculation is out of range.") from error

    return ProcurementCost(
        quantity_kg=quantity_kg,
        reference_price_vnd_per_kg=reference_price_vnd_per_kg,
        budget_vnd=budget,
        reference_cost_vnd=cost,
        budget_delta_vnd=delta,
        budget_delta_pct=percent.copy_abs() if percent.is_zero() else percent,
        over_budget=delta > 0,
    )


def calculate_procurement_cost_from_price(
    *, quantity_kg: Decimal, budget_vnd: Decimal, price: Decimal,
    currency: str, unit: str, price_type: str, fx_vnd_per_usd: Decimal | None = None,
) -> ProcurementCost:
    """Convert a selected price with CF-007A, preserving its validation errors."""
    reference_price = convert_price_to_vnd_per_kg(
        price, currency=currency, unit=unit, price_type=price_type, fx_vnd_per_usd=fx_vnd_per_usd,
    )
    return calculate_procurement_cost(
        quantity_kg=quantity_kg, budget_vnd=budget_vnd, reference_price_vnd_per_kg=reference_price,
    )
