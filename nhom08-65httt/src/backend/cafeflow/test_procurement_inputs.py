from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from django.db.models.expressions import RawSQL
from django.test import TestCase

from cafeflow.price_conversion import PriceConversionError
from cafeflow.procurement_cost import ProcurementCostError
from cafeflow.procurement_inputs import ProcurementInputError, SelectionMode, prepare_procurement_inputs
from market.models import CollectionRun, ExchangeRateObservation, PriceObservation, PriceSeries, QualityIssue, RawDocument, Source


class ProcurementInputsTests(TestCase):
    # 01:00 on November 29 in Vietnam, with the ICO price from November 28.
    reference = datetime(2026, 11, 28, 18, tzinfo=UTC)
    fx_cutoff = datetime(2026, 11, 28, 17, tzinfo=UTC)
    price_date = date(2026, 11, 28)

    @classmethod
    def setUpTestData(cls):
        cls.ico = Source.objects.create(code="ico", name="ICO")
        cls.vcb = Source.objects.create(code="vietcombank", name="Vietcombank")
        cls.other = Source.objects.create(code="other", name="Other")
        cls.price_run = cls.make_run(cls.ico)
        cls.fx_run = cls.make_run(cls.vcb)
        cls.series = cls.make_series(cls.ico, "robustas")

    @classmethod
    def make_run(cls, source, status=CollectionRun.Status.SUCCEEDED):
        url = f"https://example.org/{source.code}"
        raw, _ = RawDocument.objects.get_or_create(
            source=source, source_url=url, content_hash="a" * 64,
            defaults={"payload": b"raw fixture", "first_collected_at": cls.reference},
        )
        return CollectionRun.objects.create(
            source=source, source_url=url, raw_document=raw, collected_at=cls.reference, status=status,
        )

    @staticmethod
    def make_series(source, code, **metadata):
        defaults = {
            "name": code, "commodity": "coffee", "market": "global", "currency": "USD",
            "unit": "usd_cent_per_lb", "price_type": "indicator",
        }
        return PriceSeries.objects.create(source=source, code=code, **(defaults | metadata))

    def price(self, *, series=None, run=None, effective_date=None, **fields):
        return PriceObservation.objects.create(
            series=series or self.series, run=run or self.price_run, effective_date=effective_date or self.price_date,
            **({"value": Decimal("156.84")} | fields),
        )

    def fx(self, *, source=None, run=None, effective_at=None, **fields):
        return ExchangeRateObservation.objects.create(
            source=source or self.vcb, run=run or self.fx_run,
            effective_at=effective_at or self.fx_cutoff - timedelta(minutes=30), currency_name="Currency",
            **({"currency_code": "USD", "rate_type": "sell", "value": Decimal("26030")} | fields),
        )

    def prepare(self, **kwargs):
        defaults = {"quantity_kg": Decimal("12.75"), "budget_vnd": Decimal("1150000"), "reference_at": self.reference}
        return prepare_procurement_inputs(**(defaults | kwargs))

    def assert_input_error(self, code, field, **kwargs):
        with self.assertRaises(ProcurementInputError) as raised:
            self.prepare(**kwargs)
        self.assertEqual((raised.exception.code, raised.exception.field), (code, field))

    def test_explicit_ids_preserve_trace_and_calculate_cost_in_two_queries(self):
        price, fx = self.price(), self.fx()
        with self.assertNumQueries(2) as queries:
            result = self.prepare(price_observation_id=price.pk, price_series_id=self.series.pk, fx_observation_id=fx.pk)
        self.assertTrue(all("LIMIT 1" in q["sql"] and '"payload"' not in q["sql"] for q in queries.captured_queries))
        self.assertEqual((result.price.price_observation_id, result.price.price_series_id), (price.pk, self.series.pk))
        self.assertEqual((result.price.series_code, result.price.commodity, result.price.market), ("robustas", "coffee", "global"))
        self.assertEqual((result.price.currency, result.price.unit, result.price.price_type), ("USD", "usd_cent_per_lb", "indicator"))
        self.assertEqual(result.price.revision, 1)
        self.assertEqual(result.price.trace.run_id, self.price_run.pk)
        self.assertEqual(result.price.trace.run_started_at, self.price_run.started_at)
        self.assertEqual(result.price.trace.collected_at, self.reference)
        self.assertEqual(result.price.trace.source_url, self.price_run.source_url)
        self.assertEqual(result.price.trace.raw_document_id, self.price_run.raw_document_id)
        self.assertEqual(result.price.trace.content_hash, "a" * 64)
        self.assertEqual(result.fx.fx_observation_id, fx.pk)
        self.assertEqual((result.fx.rate_type, result.fx.trace.source_code, result.fx.trace.run_id), ("sell", "vietcombank", self.fx_run.pk))
        self.assertEqual(result.cost.reference_price_vnd_per_kg, Decimal("90004.71502640134797681892224068937"))
        self.assertEqual((result.cost.reference_cost_vnd, result.cost.budget_delta_vnd), (Decimal("1147560"), Decimal("-2440")))

    def test_latest_stays_within_series_and_cannot_look_ahead(self):
        self.price(is_current=False)
        current = self.price(revision=2)
        self.price(effective_date=date(2026, 11, 30))
        bad = self.price(effective_date=date(2026, 11, 29))
        PriceObservation.objects.filter(pk=bad.pk).update(value=RawSQL("'NaN'::numeric", ()))
        other_run = self.make_run(self.other)
        another = self.make_series(self.other, "robustas", contract_code="DEC26")
        self.price(series=another, run=other_run, effective_date=date(2026, 11, 29))
        self.price(series=self.make_series(self.ico, "arabica"), effective_date=date(2026, 11, 29))
        self.fx()
        result = self.prepare(price_series_id=self.series.pk, fx_rate_type="sell")
        self.assertEqual((result.price.price_observation_id, result.price.revision, result.price.contract_code), (current.pk, 2, ""))
        self.assert_input_error("price_series_mismatch", "price_observation_id",
                                price_observation_id=current.pk, price_series_id=another.pk, fx_rate_type="sell")
        self.assert_input_error("price_invalid", "price_observation_id", price_observation_id=bad.pk, fx_rate_type="sell")

    def test_explicit_replaced_missing_invalid_and_future_prices_have_distinct_errors(self):
        old = self.price(is_current=False)
        future = self.price(effective_date=date(2026, 11, 30))
        invalid = self.price(run=self.make_run(self.other), effective_date=date(2026, 11, 27))
        for observation_id, code in (
            (old.pk, "price_not_current"), (future.pk, "price_after_reference"),
            (invalid.pk, "price_invalid"), (future.pk + 100, "price_not_found"),
        ):
            with self.subTest(code=code):
                self.assert_input_error(code, "price_observation_id", price_observation_id=observation_id)

    def test_no_cross_series_fallback_and_metadata_errors_are_preserved(self):
        self.price()
        unsupported = self.make_series(self.ico, "wrong-kind", price_type="futures_republished", contract_code="DEC26")
        self.assert_input_error("price_not_found", "price_series_id", price_series_id=unsupported.pk)
        self.price(series=unsupported)
        with self.assertRaises(PriceConversionError) as raised:
            self.prepare(price_series_id=unsupported.pk)
        self.assertEqual(raised.exception.code, "unsupported_price_type")

    def test_failed_latest_collection_and_rejected_line_do_not_discard_good_prices(self):
        good_price = self.price()
        failed = self.make_run(self.ico, CollectionRun.Status.FAILED)
        QualityIssue.objects.create(run=failed, line="invalid PDF row", reason="invalid")
        self.price(run=failed, effective_date=date(2026, 11, 29))
        self.fx()
        result = self.prepare(price_series_id=self.series.pk, fx_rate_type="sell")
        self.assertEqual(result.price.price_observation_id, good_price.pk)
        self.assertEqual(result.price.trace.run_id, self.price_run.pk)

    def test_domestic_uses_one_query_and_no_fx(self):
        domestic = self.make_series(self.other, "domestic", currency="VND", unit="vnd_per_kg", price_type="domestic")
        price = self.price(series=domestic, run=self.make_run(self.other), value=Decimal("90000"))
        with self.assertNumQueries(1):
            result = self.prepare(price_observation_id=price.pk)
        self.assertIsNone(result.fx)
        self.assertIsNone(result.fx_reference_at)
        self.assertEqual(result.cost.reference_cost_vnd, Decimal("1147500"))
        self.assert_input_error("fx_not_applicable", "fx_rate_type", price_observation_id=price.pk, fx_rate_type="sell")

    def test_auto_requires_rate_type_and_uses_each_type_only_within_supported_pair(self):
        price = self.price()
        self.assert_input_error("fx_required", "fx_rate_type", price_observation_id=price.pk)
        self.assert_input_error("unsupported_fx_rate_type", "fx_rate_type",
                                price_observation_id=price.pk, fx_rate_type="average")
        self.fx(currency_code="EUR", effective_at=self.fx_cutoff - timedelta(minutes=1))
        self.fx(source=self.other, run=self.make_run(self.other), effective_at=self.fx_cutoff - timedelta(minutes=2))
        for rate_type in ExchangeRateObservation.RateType.values:
            with self.subTest(rate_type=rate_type):
                self.fx(rate_type=rate_type, is_current=False)
                actual = self.fx(rate_type=rate_type, revision=2)
                selected = self.prepare(price_observation_id=price.pk, fx_rate_type=rate_type)
                self.assertEqual((selected.fx.fx_observation_id, selected.fx.revision), (actual.pk, 2))

    def test_explicit_fx_rejects_wrong_pair_type_and_revision(self):
        price = self.price()
        euro = self.fx(currency_code="EUR")
        transfer = self.fx(rate_type="transfer_buy")
        old = self.fx(is_current=False)
        invalid = self.fx(revision=2)
        ExchangeRateObservation.objects.filter(pk=invalid.pk).update(value=RawSQL("'NaN'::numeric", ()))
        for fx_id, code in (
            (euro.pk, "fx_pair_mismatch"), (transfer.pk, "fx_rate_type_mismatch"), (old.pk, "fx_not_current"),
            (invalid.pk, "fx_invalid"), (invalid.pk + 100, "fx_not_found"),
        ):
            with self.subTest(code=code):
                self.assert_input_error(code, "fx_observation_id",
                                        price_observation_id=price.pk, fx_observation_id=fx_id, fx_rate_type="sell")

    def test_historical_fx_does_not_use_local_midnight_or_todays_fx(self):
        price = self.price()
        midnight = self.fx(effective_at=self.fx_cutoff)
        self.fx(effective_at=self.reference)
        self.assert_input_error("fx_not_found", "fx_rate_type", price_observation_id=price.pk, fx_rate_type="sell")
        self.assert_input_error("fx_after_reference", "fx_observation_id",
                                price_observation_id=price.pk, fx_observation_id=midnight.pk)
        allowed = self.fx(effective_at=self.fx_cutoff - timedelta(microseconds=1))
        result = self.prepare(price_observation_id=price.pk, fx_rate_type="sell")
        self.assertEqual(result.reference_date, date(2026, 11, 29))
        self.assertEqual(result.fx_reference_at, self.fx_cutoff)
        self.assertEqual(result.fx.fx_observation_id, allowed.pk)
        self.assertEqual(result.fx_freshness.age, timedelta(microseconds=1))

    def test_same_local_day_fx_cutoff_is_reference_instant_inclusive(self):
        price = self.price(effective_date=date(2026, 11, 29))
        allowed = self.fx(effective_at=self.reference)
        self.fx(effective_at=self.reference + timedelta(seconds=1))
        result = self.prepare(price_observation_id=price.pk, fx_rate_type="sell")
        self.assertEqual((result.fx_reference_at, result.fx.fx_observation_id), (self.reference, allowed.pk))
        self.assertEqual(result.fx_freshness.age, timedelta(0))

    def test_freshness_is_separate_from_validity_and_no_default_threshold_is_applied(self):
        price = self.price()
        self.fx()
        result = self.prepare(price_observation_id=price.pk, fx_rate_type="sell")
        self.assertEqual((result.price_freshness.age, result.price_freshness.status), (1, "threshold_unconfigured"))
        self.assertEqual(result.fx_freshness.age, timedelta(minutes=30))
        self.assertEqual(result.fx_freshness.status, "threshold_unconfigured")
        configured = self.prepare(
            price_observation_id=price.pk, fx_rate_type="sell", max_price_age_days=0, max_fx_age=timedelta(minutes=30),
        )
        self.assertEqual(configured.price_freshness.status, "stale")
        self.assertEqual(configured.fx_freshness.status, "within_threshold")
        self.assertEqual(configured.cost, result.cost)

    def test_invalid_parameters_and_cost_errors_keep_distinct_codes(self):
        self.assert_input_error("price_required", "price_series_id")
        self.assert_input_error("invalid_observation_selector", "price_observation_id", price_observation_id=True)
        price = self.price()
        self.assert_input_error("invalid_reference_at", "reference_at",
                                price_observation_id=price.pk, reference_at=datetime(2026, 11, 29))
        self.assert_input_error("invalid_freshness_threshold", "max_fx_age",
                                price_observation_id=price.pk, max_fx_age=timedelta(seconds=-1))
        fx = self.fx()
        with self.assertRaises(ProcurementCostError) as raised:
            self.prepare(price_observation_id=price.pk, fx_observation_id=fx.pk, budget_vnd=Decimal("1.1"))
        self.assertEqual(raised.exception.code, "fractional_budget_vnd")

    def test_default_mode_matches_explicit_historical_reference(self):
        price, fx = self.price(), self.fx()
        selectors = {"price_observation_id": price.pk, "fx_observation_id": fx.pk}
        default = self.prepare(**selectors)
        explicit = self.prepare(selection_mode="historical_reference", **selectors)
        self.assertEqual(default, explicit)
        self.assertEqual(default.selection_mode, SelectionMode.HISTORICAL_REFERENCE)

    def test_only_current_planning_accepts_later_fx_and_calculates_reference_cost(self):
        price = self.price()
        fx = self.fx(effective_at=self.reference - timedelta(minutes=15))
        self.assert_input_error("fx_not_found", "fx_rate_type", price_series_id=self.series.pk, fx_rate_type="sell")
        self.assert_input_error(
            "fx_after_reference", "fx_observation_id", selection_mode="historical_reference",
            price_observation_id=price.pk, fx_observation_id=fx.pk,
        )
        with self.assertNumQueries(2):
            result = self.prepare(
                selection_mode="current_planning", price_series_id=self.series.pk, fx_rate_type="sell",
            )
        self.assertEqual(result.selection_mode, SelectionMode.CURRENT_PLANNING)
        self.assertEqual((result.price.price_observation_id, result.fx.fx_observation_id), (price.pk, fx.pk))
        self.assertEqual((result.reference_at, result.fx_reference_at), (self.reference, self.reference))
        self.assertEqual((result.price.effective_date, result.fx_effective_date), (self.price_date, date(2026, 11, 29)))
        self.assertEqual(result.fx_price_date_delta_days, 1)
        self.assertEqual(result.fx_age_at_reference, timedelta(minutes=15))
        self.assertEqual(result.fx_freshness.age, result.fx_age_at_reference)
        self.assertEqual(result.fx_freshness.status, "threshold_unconfigured")
        self.assertEqual(result.price_freshness.age, 1)
        # 156.84 cents/lb × 26030 VND/USD × 12.75 kg, using the exact pound conversion.
        self.assertEqual(result.cost.reference_price_vnd_per_kg, Decimal("90004.71502640134797681892224068937"))
        self.assertEqual((result.cost.reference_cost_vnd, result.cost.budget_delta_vnd), (Decimal("1147560"), Decimal("-2440")))

    def test_current_planning_excludes_future_fx_and_includes_reference_instant(self):
        price = self.price()
        after = self.fx(effective_at=self.reference + timedelta(microseconds=1))
        allowed = self.fx(effective_at=self.reference)
        self.assert_input_error(
            "fx_after_reference", "fx_observation_id", selection_mode="current_planning",
            price_observation_id=price.pk, fx_observation_id=after.pk,
        )
        result = self.prepare(selection_mode="current_planning", price_observation_id=price.pk, fx_rate_type="sell")
        self.assertEqual(result.fx.fx_observation_id, allowed.pk)
        self.assertEqual(result.fx_age_at_reference, timedelta(0))

    def test_current_planning_excludes_future_price_by_id_and_series(self):
        future = self.price(effective_date=date(2026, 11, 30))
        self.assert_input_error(
            "price_after_reference", "price_observation_id", selection_mode="current_planning",
            price_observation_id=future.pk,
        )
        self.assert_input_error(
            "price_not_found", "price_series_id", selection_mode="current_planning", price_series_id=self.series.pk,
        )

    def test_current_planning_keeps_explicit_fx_id_and_checks_pair_and_rate_type(self):
        price = self.price()
        requested = self.fx(rate_type="transfer_buy")
        newest = self.fx(rate_type="transfer_buy", effective_at=self.reference - timedelta(minutes=5))
        wrong_pair = self.fx(currency_code="EUR", rate_type="transfer_buy", effective_at=self.reference)
        wrong_type = self.fx(effective_at=self.reference)
        selectors = {"selection_mode": "current_planning", "price_observation_id": price.pk}
        self.assert_input_error("fx_required", "fx_rate_type", **selectors)
        self.assert_input_error("fx_pair_mismatch", "fx_observation_id", fx_observation_id=wrong_pair.pk, **selectors)
        self.assert_input_error(
            "fx_rate_type_mismatch", "fx_observation_id", fx_observation_id=wrong_type.pk,
            fx_rate_type="transfer_buy", **selectors,
        )
        explicit = self.prepare(fx_observation_id=requested.pk, fx_rate_type="transfer_buy", **selectors)
        automatic = self.prepare(fx_rate_type="transfer_buy", **selectors)
        self.assertEqual(explicit.fx.fx_observation_id, requested.pk)
        self.assertEqual(automatic.fx.fx_observation_id, newest.pk)

    def test_domestic_returns_no_fx_fields_in_either_mode(self):
        series = self.make_series(
            self.other, "domestic", currency="VND", unit="vnd_per_kg", price_type="domestic",
        )
        price = self.price(series=series, run=self.make_run(self.other), value=Decimal("90000"))
        for mode in SelectionMode:
            with self.subTest(mode=mode):
                with self.assertNumQueries(1):
                    result = self.prepare(selection_mode=mode, price_observation_id=price.pk)
                self.assertEqual(result.selection_mode, mode)
                self.assertIsNone(result.fx)
                self.assertIsNone(result.fx_reference_at)
                self.assertIsNone(result.fx_age_at_reference)
                self.assertIsNone(result.fx_effective_date)
                self.assertIsNone(result.fx_price_date_delta_days)

    def test_invalid_selection_mode_has_a_stable_field_error_without_querying(self):
        with self.assertNumQueries(0):
            self.assert_input_error("unsupported_selection_mode", "selection_mode", selection_mode="latest")

    def test_fx_selection_age_and_scenario_age_are_distinct_for_historical_prices(self):
        price, fx = self.price(), self.fx()
        selectors = {
            "price_observation_id": price.pk, "fx_observation_id": fx.pk, "max_fx_age": timedelta(hours=1),
        }
        historical = self.prepare(**selectors)
        current = self.prepare(selection_mode="current_planning", **selectors)
        self.assertEqual(historical.fx_freshness.age, timedelta(minutes=30))
        self.assertEqual(historical.fx_freshness.status, "within_threshold")
        self.assertEqual(historical.fx_age_at_reference, timedelta(minutes=90))
        self.assertEqual(historical.fx_price_date_delta_days, 0)
        self.assertEqual(current.fx_age_at_reference, historical.fx_age_at_reference)
        self.assertEqual(current.fx_freshness.age, current.fx_age_at_reference)
        self.assertEqual(current.fx_freshness.status, "stale")
