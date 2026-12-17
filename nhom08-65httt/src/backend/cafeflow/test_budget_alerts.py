from dataclasses import FrozenInstanceError, replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, localcontext

from django.test import SimpleTestCase, TestCase

from cafeflow.budget_alerts import evaluate_budget_alert
from cafeflow.price_alerts import ThresholdStatus
from cafeflow.price_conversion import PriceConversionError
from cafeflow.procurement_cost import (
    ProcurementCostError,
    calculate_procurement_cost,
    calculate_procurement_cost_from_price,
)
from cafeflow.procurement_inputs import ProcurementInputError, SelectionMode, prepare_procurement_inputs
from market.models import CollectionRun, ExchangeRateObservation, PriceObservation, PriceSeries, Source


def cost_for(budget, *, quantity="1", price="101"):
    return calculate_procurement_cost(
        quantity_kg=Decimal(quantity), budget_vnd=Decimal(budget), reference_price_vnd_per_kg=Decimal(price),
    )


class BudgetAlertTests(SimpleTestCase):
    def test_above_equal_and_below_budget(self):
        for budget, status, reason, delta in (
            ("100", ThresholdStatus.MET, "budget_exceeded", "1"),
            ("101", ThresholdStatus.NOT_MET, "budget_matched", "0"),
            ("102", ThresholdStatus.NOT_MET, "under_budget", "-1"),
        ):
            with self.subTest(budget=budget):
                cost = cost_for(budget)
                result = evaluate_budget_alert(cost)
                self.assertEqual((result.status, result.reason_code), (status, reason))
                self.assertIs(result.cost, cost)
                self.assertEqual(result.cost.budget_delta_vnd, Decimal(delta))
                self.assertIs(result.cost.over_budget, status == ThresholdStatus.MET)
                self.assertIsNone(result.inputs)

    def test_one_dong_excess_with_zero_display_percentage(self):
        cost = cost_for("80495800", price="80495801")
        result = evaluate_budget_alert(cost)
        self.assertEqual(result.status, ThresholdStatus.MET)
        self.assertEqual(cost.budget_delta_vnd, Decimal("1"))
        self.assertEqual(cost.budget_delta_pct, Decimal("0.00"))

    def test_decimal_quantity_uses_existing_half_up_cost(self):
        cost = cost_for("2", quantity="1.25", price="2")
        result = evaluate_budget_alert(cost)
        self.assertEqual(result.status, ThresholdStatus.MET)
        self.assertEqual(cost.quantity_kg, Decimal("1.25"))
        self.assertEqual(cost.reference_price_vnd_per_kg, Decimal("2"))
        self.assertEqual(cost.reference_cost_vnd, Decimal("3"))
        self.assertEqual(cost.budget_delta_pct, Decimal("50.00"))
        small = cost_for("1", quantity="0.01", price="1")
        self.assertEqual(small.reference_cost_vnd, Decimal("0"))
        self.assertEqual(evaluate_budget_alert(small).reason_code, "under_budget")

    def test_no_cost_and_invalid_budget(self):
        missing = evaluate_budget_alert(None)
        self.assertEqual((missing.status, missing.reason_code), (ThresholdStatus.UNAVAILABLE, "missing_procurement_cost"))
        for value, reason in (
            (Decimal("0"), "invalid_budget_vnd"), (Decimal("-2"), "invalid_budget_vnd"),
            (Decimal("NaN"), "invalid_budget_vnd"), ("100", "invalid_budget_vnd"),
            (Decimal("1.1"), "fractional_budget_vnd"),
        ):
            with self.subTest(value=value):
                result = evaluate_budget_alert(replace(cost_for("100"), budget_vnd=value))
                self.assertEqual((result.status, result.reason_code, result.error_field),
                                 (ThresholdStatus.UNAVAILABLE, reason, "budget_vnd"))

    def test_invalid_or_inconsistent_cost_is_unavailable(self):
        cost = cost_for("100")
        for field in ("quantity_kg", "reference_price_vnd_per_kg", "reference_cost_vnd", "budget_delta_vnd", "budget_delta_pct"):
            with self.subTest(field=field):
                self.assertEqual(evaluate_budget_alert(replace(cost, **{field: Decimal("Infinity")})).reason_code,
                                 "invalid_procurement_cost")
        self.assertEqual(evaluate_budget_alert(replace(cost, over_budget=False)).reason_code, "inconsistent_procurement_cost")
        for original, inaccurate_delta in ((cost, "-1"), (cost, "2"), (cost_for("102"), "-2")):
            with self.subTest(delta=inaccurate_delta), localcontext() as context:
                context.prec = 1
                result = evaluate_budget_alert(replace(original, budget_delta_vnd=Decimal(inaccurate_delta)))
                self.assertEqual((result.status, result.reason_code),
                                 (ThresholdStatus.UNAVAILABLE, "inconsistent_procurement_cost"))
                self.assertEqual(evaluate_budget_alert(original).cost, original)
        self.assertIsNone(evaluate_budget_alert({"reference_cost_vnd": "101"}).cost)

    def test_upstream_cost_and_conversion_errors_retain_codes(self):
        with self.assertRaises(ProcurementCostError) as invalid_budget:
            cost_for("0")
        result = evaluate_budget_alert(invalid_budget.exception)
        self.assertEqual((result.reason_code, result.error_field), ("invalid_budget_vnd", "budget_vnd"))
        for price, expected in ((Decimal("140.27"), "missing_exchange_rate"), (Decimal("NaN"), "invalid_price")):
            with self.subTest(price=price):
                with self.assertRaises(PriceConversionError) as raised:
                    calculate_procurement_cost_from_price(
                        quantity_kg=Decimal("1"), budget_vnd=Decimal("100000"), price=price,
                        currency="USD", unit="usd_cent_per_lb", price_type="indicator",
                    )
                result = evaluate_budget_alert(raised.exception)
                self.assertEqual((result.status, result.reason_code), (ThresholdStatus.UNAVAILABLE, expected))
                self.assertIsNone(result.error_field)

    def test_result_is_immutable_and_keeps_rule_identity(self):
        cost = cost_for("100")
        result = evaluate_budget_alert(cost, rule_id="budget-check", rule_version="v1")
        self.assertEqual((result.alert_type, result.rule_id, result.rule_version),
                         ("procurement_budget_exceeded", "budget-check", "v1"))
        with self.assertRaises(FrozenInstanceError):
            result.cost = None
        self.assertEqual(cost.budget_delta_vnd, Decimal("1"))


class BudgetAlertWithProcurementInputsTests(TestCase):
    reference = datetime(2026, 11, 29, 9, tzinfo=UTC)

    @classmethod
    def setUpTestData(cls):
        ico = Source.objects.create(code="ico", name="ICO")
        vcb = Source.objects.create(code="vietcombank", name="Vietcombank")
        series = PriceSeries.objects.create(source=ico, code="robustas", currency="USD",
                                          unit="usd_cent_per_lb", price_type="indicator")
        price_run = CollectionRun.objects.create(source=ico, status="succeeded", source_url="https://example.org/ico")
        fx_run = CollectionRun.objects.create(source=vcb, status="succeeded", source_url="https://example.org/fx")
        cls.price = PriceObservation.objects.create(
            series=series, run=price_run, effective_date=date(2026, 11, 26), value=Decimal("140.27"), revision=2,
        )
        cls.historical_fx = ExchangeRateObservation.objects.create(
            source=vcb, run=fx_run, effective_at=datetime(2026, 11, 26, 10, tzinfo=UTC),
            currency_code="USD", rate_type="sell", value=Decimal("25900"), revision=2,
        )
        cls.current_fx = ExchangeRateObservation.objects.create(
            source=vcb, run=fx_run, effective_at=cls.reference - timedelta(hours=1),
            currency_code="USD", rate_type="sell", value=Decimal("26030"), revision=3,
        )

    def prepare(self, mode, **options):
        return prepare_procurement_inputs(
            selection_mode=mode, quantity_kg=Decimal("1000"), budget_vnd=Decimal("80495800"),
            reference_at=self.reference, price_observation_id=self.price.pk, fx_rate_type="sell", **options,
        )

    def test_both_modes_keep_exact_inputs_and_use_no_extra_queries(self):
        for mode, fx, status in (
            (SelectionMode.HISTORICAL_REFERENCE, self.historical_fx, ThresholdStatus.NOT_MET),
            (SelectionMode.CURRENT_PLANNING, self.current_fx, ThresholdStatus.MET),
        ):
            with self.subTest(mode=mode):
                inputs = self.prepare(mode, max_price_age_days=7, max_fx_age=timedelta(days=1))
                with self.assertNumQueries(0):
                    result = evaluate_budget_alert(inputs)
                self.assertEqual(result.status, status)
                self.assertIs(result.inputs, inputs)
                self.assertIs(result.cost, inputs.cost)
                self.assertEqual((inputs.selection_mode, inputs.reference_at), (mode, self.reference))
                self.assertEqual((inputs.price.price_observation_id, inputs.price.revision), (self.price.pk, 2))
                self.assertEqual((inputs.price.trace.source_code, inputs.price.effective_date), ("ico", date(2026, 11, 26)))
                self.assertEqual((inputs.fx.fx_observation_id, inputs.fx.revision, inputs.fx.rate_type), (fx.pk, fx.revision, "sell"))
                self.assertEqual((inputs.fx.trace.source_code, inputs.fx.effective_at), ("vietcombank", fx.effective_at))
                self.assertEqual(inputs.price_freshness.age, 3)
                self.assertEqual(inputs.fx_freshness.status, "within_threshold")
                self.assertEqual(inputs.fx_age_at_reference, self.reference - fx.effective_at)

    def test_historical_fx_failure_stays_unavailable(self):
        self.historical_fx.delete()
        with self.assertRaises(ProcurementInputError) as missing:
            self.prepare(SelectionMode.HISTORICAL_REFERENCE)
        result = evaluate_budget_alert(missing.exception)
        self.assertEqual((result.status, result.reason_code, result.error_field),
                         (ThresholdStatus.UNAVAILABLE, "fx_not_found", "fx_rate_type"))
        self.assertIsNone(result.cost)
        with self.assertRaises(ProcurementInputError) as too_late:
            self.prepare(SelectionMode.HISTORICAL_REFERENCE, fx_observation_id=self.current_fx.pk)
        self.assertEqual(evaluate_budget_alert(too_late.exception).reason_code, "fx_after_reference")
        self.assertEqual(evaluate_budget_alert(self.prepare(SelectionMode.CURRENT_PLANNING)).status, ThresholdStatus.MET)

    def test_invalid_price_run_keeps_original_error(self):
        CollectionRun.objects.filter(pk=self.price.run_id).update(status="failed")
        with self.assertRaises(ProcurementInputError) as raised:
            self.prepare(SelectionMode.CURRENT_PLANNING)
        result = evaluate_budget_alert(raised.exception)
        self.assertEqual((result.status, result.reason_code, result.error_field),
                         (ThresholdStatus.UNAVAILABLE, "price_invalid", "price_observation_id"))

    def test_missing_metadata_from_prepared_inputs_is_unavailable(self):
        inputs = self.prepare(SelectionMode.CURRENT_PLANNING)
        self.assertEqual(evaluate_budget_alert(replace(inputs, fx=None)).reason_code, "missing_exchange_rate")
        self.assertEqual(evaluate_budget_alert(replace(inputs, price=None)).reason_code, "price_required")
