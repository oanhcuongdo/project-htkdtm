from decimal import Decimal, Inexact, ROUND_DOWN, localcontext
from unittest import TestCase

from cafeflow.price_conversion import PriceConversionError
from cafeflow.procurement_cost import (
    ProcurementCost,
    ProcurementCostError,
    calculate_procurement_cost,
    calculate_procurement_cost_from_price,
)


class ProcurementCostTests(TestCase):
    indicator = {"currency": "USD", "unit": "usd_cent_per_lb", "price_type": "indicator"}
    futures = {"currency": "USD", "unit": "usd_per_tonne", "price_type": "futures_republished"}

    def test_domestic_fractional_quantity_goes_over_budget(self):
        # 12.5 × 100.04 = 1250.50, or 1251 dong. 1/1250 = 0.08%.
        result = calculate_procurement_cost_from_price(
            quantity_kg=Decimal("12.5"), budget_vnd=Decimal("1250.00"), price=Decimal("100.04"),
            currency="VND", unit="vnd_per_kg", price_type="domestic",
        )
        self.assertEqual(result, ProcurementCost(
            Decimal("12.5"), Decimal("100.04"), Decimal("1250"), Decimal("1251"),
            Decimal("1"), Decimal("0.08"), True,
        ))
        self.assertEqual(result.budget_vnd.as_tuple().exponent, 0)

    def test_futures_conversion_cost_equals_budget_after_rounding(self):
        # 4200.50 × 26030 / 1000 gives 109339.015 VND/kg, times 2.5 is 273347.5375.
        result = calculate_procurement_cost_from_price(
            quantity_kg=Decimal("2.5"), budget_vnd=Decimal("273348"),
            price=Decimal("4200.50"), fx_vnd_per_usd=Decimal("26030"), **self.futures,
        )
        self.assertEqual(result, ProcurementCost(
            Decimal("2.5"), Decimal("109339.015"), Decimal("273348"), Decimal("273348"),
            Decimal("0"), Decimal("0.00"), False,
        ))

    def test_ico_conversion_cost_is_below_budget(self):
        # Exact cost ratio: 4082545200000 / 45359237 × 51/4, about 1147560.1166 dong.
        result = calculate_procurement_cost_from_price(
            quantity_kg=Decimal("12.75"), budget_vnd=Decimal("1150000"),
            price=Decimal("156.8400"), fx_vnd_per_usd=Decimal("26030"), **self.indicator,
        )
        self.assertEqual(result, ProcurementCost(
            Decimal("12.75"), Decimal("90004.71502640134797681892224068937"), Decimal("1150000"),
            Decimal("1147560"), Decimal("-2440"), Decimal("-0.21"), False,
        ))

    def test_does_not_round_unit_price_before_multiplication(self):
        result = calculate_procurement_cost(
            quantity_kg=Decimal("1000"), budget_vnd=Decimal("1235"),
            reference_price_vnd_per_kg=Decimal("1.2345"),
        )
        self.assertEqual(result.reference_cost_vnd, Decimal("1235"))
        self.assertEqual(result.reference_price_vnd_per_kg, Decimal("1.2345"))

    def test_cost_rounds_at_half_dong_without_double_rounding(self):
        for price, expected in (
            ("1.4999999999999999999999999999999999", "1"), ("1.5", "2"), ("1.50001", "2"), ("0.49", "0"),
        ):
            with self.subTest(price=price):
                result = calculate_procurement_cost(
                    quantity_kg=Decimal("1"), budget_vnd=Decimal("2"), reference_price_vnd_per_kg=Decimal(price),
                )
                self.assertEqual(result.reference_cost_vnd, Decimal(expected))

    def test_signed_percentage_rounds_half_up_at_both_boundaries(self):
        # A one-dong difference from 20000 is exactly 0.005%.
        for price, expected in (("20001", "0.01"), ("19999", "-0.01")):
            with self.subTest(price=price):
                result = calculate_procurement_cost(
                    quantity_kg=Decimal("1"), budget_vnd=Decimal("20000"),
                    reference_price_vnd_per_kg=Decimal(price),
                )
                self.assertEqual(result.budget_delta_pct, Decimal(expected))

    def test_percent_rounding_to_zero_does_not_determine_over_budget(self):
        for price, delta, over_budget in (("1000001", "1", True), ("999999", "-1", False)):
            with self.subTest(price=price):
                result = calculate_procurement_cost(
                    quantity_kg=Decimal("1"), budget_vnd=Decimal("1000000"),
                    reference_price_vnd_per_kg=Decimal(price),
                )
                self.assertEqual(result.budget_delta_pct.as_tuple(), Decimal("0.00").as_tuple())
                self.assertEqual(result.budget_delta_vnd, Decimal(delta))
                self.assertIs(result.over_budget, over_budget)

    def test_invalid_decimal_inputs_have_field_and_code(self):
        valid = {"quantity_kg": Decimal("1"), "budget_vnd": Decimal("100"), "reference_price_vnd_per_kg": Decimal("1")}
        for field, code in (
            ("quantity_kg", "invalid_quantity_kg"), ("budget_vnd", "invalid_budget_vnd"),
            ("reference_price_vnd_per_kg", "invalid_reference_price"),
        ):
            for invalid in (Decimal("0"), Decimal("-1"), Decimal("NaN"), Decimal("sNaN"),
                            Decimal("Infinity"), Decimal("-Infinity"), "1", 1.5, 1, True, None):
                with self.subTest(field=field, value=invalid):
                    with self.assertRaises(ProcurementCostError) as error:
                        calculate_procurement_cost(**(valid | {field: invalid}))
                    self.assertEqual((error.exception.code, error.exception.field), (code, field))

    def test_fractional_budget_is_not_rounded(self):
        with self.assertRaises(ProcurementCostError) as error:
            calculate_procurement_cost(
                quantity_kg=Decimal("1"), budget_vnd=Decimal("100.01"), reference_price_vnd_per_kg=Decimal("100"),
            )
        self.assertEqual((error.exception.code, error.exception.field), ("fractional_budget_vnd", "budget_vnd"))

    def test_integration_preserves_conversion_errors(self):
        for extra, expected in (
            ({}, "missing_exchange_rate"),
            ({"fx_vnd_per_usd": Decimal("0")}, "invalid_exchange_rate"),
            ({"price_type": "futures_republished"}, "unsupported_price_type"),
        ):
            with self.subTest(extra=extra):
                with self.assertRaises(PriceConversionError) as error:
                    calculate_procurement_cost_from_price(
                        quantity_kg=Decimal("1"), budget_vnd=Decimal("100"), price=Decimal("156.8400"),
                        **(self.indicator | extra),
                    )
                self.assertEqual(error.exception.code, expected)

    def test_decimal_arithmetic_uses_its_own_context(self):
        with localcontext() as context:
            context.prec = 2
            context.rounding = ROUND_DOWN
            context.traps[Inexact] = True
            result = calculate_procurement_cost(
                quantity_kg=Decimal("12.5"), budget_vnd=Decimal("1250"), reference_price_vnd_per_kg=Decimal("100.04"),
            )
        self.assertEqual((result.reference_cost_vnd, result.budget_delta_pct), (Decimal("1251"), Decimal("0.08")))

    def test_unrepresentable_result_is_a_calculation_error(self):
        with self.assertRaises(ProcurementCostError) as error:
            calculate_procurement_cost(
                quantity_kg=Decimal("1e999999"), budget_vnd=Decimal("1"), reference_price_vnd_per_kg=Decimal("10"),
            )
        self.assertEqual(error.exception.code, "calculation_out_of_range")
