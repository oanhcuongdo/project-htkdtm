"""Evaluate a server-calculated procurement result without creating an alert."""

from dataclasses import dataclass
from decimal import Context, Decimal, DecimalException, Inexact, InvalidOperation, Overflow

from cafeflow.price_alerts import ThresholdStatus
from cafeflow.price_conversion import PriceConversionError
from cafeflow.procurement_cost import ProcurementCost, ProcurementCostError
from cafeflow.procurement_inputs import ProcurementInputError, ProcurementInputs


@dataclass(frozen=True)
class BudgetAlertResult:
    status: ThresholdStatus
    reason_code: str
    rule_id: str | None = None
    rule_version: str | None = None
    cost: ProcurementCost | None = None
    inputs: ProcurementInputs | None = None
    error_field: str | None = None
    alert_type: str = "procurement_budget_exceeded"


def _is_finite_decimal(value):
    return isinstance(value, Decimal) and value.is_finite()


def evaluate_budget_alert(
    outcome: ProcurementCost | ProcurementInputs | ProcurementInputError
    | ProcurementCostError | PriceConversionError | None,
    *,
    rule_id: str | None = None,
    rule_version: str | None = None,
) -> BudgetAlertResult:
    """Assess trusted backend output, or pass through a known failure code."""
    inputs = outcome if isinstance(outcome, ProcurementInputs) else None
    cost = inputs.cost if inputs is not None else outcome

    def unavailable(reason, field=None):
        return BudgetAlertResult(
            ThresholdStatus.UNAVAILABLE, reason, rule_id, rule_version, inputs=inputs, error_field=field,
        )

    if isinstance(outcome, (ProcurementInputError, ProcurementCostError, PriceConversionError)):
        return unavailable(outcome.code, getattr(outcome, "field", None))
    if cost is None:
        return unavailable("missing_procurement_cost")
    if not isinstance(cost, ProcurementCost):
        return unavailable("invalid_procurement_cost")
    if inputs is not None:
        if inputs.price is None:
            return unavailable("price_required", "price")
        if inputs.price.currency == "USD" and inputs.fx is None:
            return unavailable("missing_exchange_rate", "fx")

    budget = cost.budget_vnd
    if not _is_finite_decimal(budget) or budget <= 0:
        return unavailable("invalid_budget_vnd", "budget_vnd")
    if budget != budget.to_integral_value():
        return unavailable("fractional_budget_vnd", "budget_vnd")
    if not all(_is_finite_decimal(value) for value in (
        cost.quantity_kg, cost.reference_price_vnd_per_kg, cost.reference_cost_vnd,
        cost.budget_delta_vnd, cost.budget_delta_pct,
    )):
        return unavailable("invalid_procurement_cost")
    if (cost.quantity_kg <= 0 or cost.reference_price_vnd_per_kg <= 0 or cost.reference_cost_vnd < 0
            or cost.reference_cost_vnd != cost.reference_cost_vnd.to_integral_value()
            or cost.budget_delta_vnd != cost.budget_delta_vnd.to_integral_value()):
        return unavailable("invalid_procurement_cost")

    # Use whole-dong amounts from CF-007B. The displayed percentage can be zero.
    exceeds = cost.reference_cost_vnd > budget
    equals = cost.reference_cost_vnd == budget
    # Verify the supplied whole-dong amounts exactly at CF-007B's precision.
    try:
        reconciled_cost = Context(prec=34, traps=[Inexact, InvalidOperation, Overflow]).add(budget, cost.budget_delta_vnd)
    except DecimalException:
        return unavailable("inconsistent_procurement_cost")
    if cost.over_budget is not exceeds or reconciled_cost != cost.reference_cost_vnd:
        return unavailable("inconsistent_procurement_cost")
    return BudgetAlertResult(
        ThresholdStatus.MET if exceeds else ThresholdStatus.NOT_MET,
        "budget_exceeded" if exceeds else "budget_matched" if equals else "under_budget",
        rule_id, rule_version, cost=cost, inputs=inputs,
    )
