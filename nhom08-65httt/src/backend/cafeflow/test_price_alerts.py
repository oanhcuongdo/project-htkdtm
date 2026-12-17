from dataclasses import FrozenInstanceError, replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, localcontext

from django.test import SimpleTestCase, TestCase

from cafeflow.price_alerts import (
    PriceChangeMetric,
    PriceChangeRule,
    PriceThresholdRule,
    ThresholdStatus,
    evaluate_price_change,
    evaluate_price_change_by_id,
    evaluate_price_change_for_series,
    evaluate_price_threshold,
    evaluate_price_threshold_by_id,
    evaluate_price_threshold_crossing,
    evaluate_price_threshold_crossing_by_id,
)
from market.models import CollectionRun, PriceObservation, PriceSeries, RawDocument, Source


AT = datetime(2026, 11, 26, 17, tzinfo=UTC)
DAY = date(2026, 11, 27)  # Midnight at the start of this day in Vietnam.
PRICE = Decimal("140.2700")
RULE = PriceThresholdRule("robustas-alert", 5, PRICE, "gte", "USD", "usd_cent_per_lb", "indicator", "v2")
CHANGE_RULE = PriceChangeRule(
    "robustas-change", 5, PriceChangeMetric.PERCENTAGE, Decimal("2"), "gte",
    "USD", "usd_cent_per_lb", "indicator", "v1",
)


class PriceThresholdTests(SimpleTestCase):
    def setUp(self):
        source = Source(pk=1, code="ico", name="ICO")
        raw = RawDocument(pk=11, source=source, content_hash="b" * 64)
        run = CollectionRun(
            pk=7, source=source, source_url="https://example.org/ico", raw_document=raw,
            status=CollectionRun.Status.SUCCEEDED, collected_at=AT,
        )
        series = PriceSeries(
            pk=5, source=source, code="robustas", commodity="coffee", market="global",
            currency="USD", unit="usd_cent_per_lb", price_type="indicator",
        )
        self.price = PriceObservation(pk=205, series=series, run=run, effective_date=DAY, revision=2, value=PRICE)

    def test_supported_operators_and_equality_boundary(self):
        for threshold, expected in (
            ("140.2699", (True, True, False, False)),
            ("140.2700", (False, True, False, True)),
            ("140.2701", (False, False, True, True)),
        ):
            for operator, matches in zip(("gt", "gte", "lt", "lte"), expected):
                with self.subTest(threshold=threshold, operator=operator):
                    rule = replace(RULE, threshold=Decimal(threshold), operator=operator)
                    result = evaluate_price_threshold(rule, self.price, evaluated_at=AT)
                    self.assertEqual(result.status, ThresholdStatus.MET if matches else ThresholdStatus.NOT_MET)

    def test_decimal_comparison_and_signed_delta_ignore_ambient_precision(self):
        rule = replace(RULE, threshold=Decimal("140.26999999"), operator="gt")
        with localcontext() as context:
            context.prec = 2
            result = evaluate_price_threshold(rule, self.price, evaluated_at=AT)
        self.assertEqual(result.status, ThresholdStatus.MET)
        self.assertEqual(result.delta, Decimal("0.00000001"))
        result = evaluate_price_threshold(replace(RULE, threshold=Decimal("145")), self.price, evaluated_at=AT)
        self.assertEqual(result.delta, Decimal("-4.7300"))

    def test_invalid_rules_have_structured_reasons(self):
        for args, reason in (
            ({"operator": "=="}, "unsupported_operator"),
            ({"rule_id": ""}, "invalid_rule"),
            ({"series_id": True}, "invalid_rule"),
            ({"currency": "VND"}, "unsupported_currency"),
            ({"unit": "unknown"}, "unsupported_unit"),
            ({"price_type": "futures_republished"}, "unsupported_price_type"),
        ):
            with self.subTest(args=args):
                result = evaluate_price_threshold(replace(RULE, **args), self.price, evaluated_at=AT)
                self.assertEqual((result.status, result.reason_code), (ThresholdStatus.UNAVAILABLE, reason))

    def test_invalid_values_for_price_and_threshold(self):
        for value in (Decimal("0"), Decimal("-1"), Decimal("NaN"), Decimal("Infinity"), 2.0, "140"):
            with self.subTest(value=value):
                self.price.value = PRICE
                result = evaluate_price_threshold(replace(RULE, threshold=value), self.price, evaluated_at=AT)
                self.assertEqual(result.reason_code, "invalid_threshold")
                self.price.value = value
                result = evaluate_price_threshold(RULE, self.price, evaluated_at=AT)
                self.assertEqual(result.reason_code, "invalid_observation")

    def test_rejects_series_and_metadata_mismatches_without_conversion(self):
        for rule, reason in (
            (replace(RULE, series_id=6), "series_mismatch"),
            (replace(RULE, currency="VND", unit="vnd_per_kg", price_type="domestic"), "currency_mismatch"),
            (replace(RULE, unit="usd_per_tonne", price_type="futures_republished"), "unit_mismatch"),
        ):
            with self.subTest(reason=reason):
                result = evaluate_price_threshold(rule, self.price, evaluated_at=AT)
                self.assertEqual(result.reason_code, reason)
        self.price.series.price_type = "futures_republished"
        result = evaluate_price_threshold(RULE, self.price, evaluated_at=AT)
        self.assertEqual(result.reason_code, "price_type_mismatch")

    def test_giacaphe_native_units_follow_series_category(self):
        cases = (
            ("VND", "vnd_per_kg", "domestic", ""),
            ("USD", "usd_per_tonne", "futures_republished", "contract-1"),
            ("USD", "usd_cent_per_lb_futures", "futures_republished", "contract-2"),
        )
        self.price.series.source.code = "giacaphe"
        for currency, unit, kind, contract in cases:
            with self.subTest(unit=unit):
                series = self.price.series
                series.currency, series.unit, series.price_type, series.contract_code = currency, unit, kind, contract
                rule = replace(RULE, currency=currency, unit=unit, price_type=kind)
                result = evaluate_price_threshold(rule, self.price, evaluated_at=AT)
                self.assertEqual(result.status, ThresholdStatus.MET)
                self.assertEqual(result.evidence.contract_code, contract)
                self.assertEqual(result.evidence.unit, unit)

    def test_missing_and_superseded_are_distinct_from_not_met(self):
        missing = evaluate_price_threshold(RULE, None, evaluated_at=AT)
        self.assertEqual((missing.status, missing.reason_code), (ThresholdStatus.UNAVAILABLE, "observation_not_found"))
        self.price.is_current = False
        result = evaluate_price_threshold(RULE, self.price, evaluated_at=AT)
        self.assertEqual(result.reason_code, "observation_not_current")
        self.assertEqual(result.observation_id, 205)
        self.assertIsNone(result.evidence)

    def test_collection_run_must_succeed_and_match_source(self):
        self.price.run.status = CollectionRun.Status.FAILED
        result = evaluate_price_threshold(RULE, self.price, evaluated_at=AT)
        self.assertEqual(result.reason_code, "invalid_collection_run")
        self.price.run.status = CollectionRun.Status.SUCCEEDED
        self.price.run.source_id = 30
        result = evaluate_price_threshold(RULE, self.price, evaluated_at=AT)
        self.assertEqual(result.reason_code, "invalid_collection_run")

    def test_evaluation_requires_aware_time_and_rejects_future_price_or_collection(self):
        result = evaluate_price_threshold(RULE, self.price, evaluated_at=AT.replace(tzinfo=None))
        self.assertEqual(result.reason_code, "invalid_evaluation_time")
        result = evaluate_price_threshold(RULE, self.price, evaluated_at=AT - timedelta(seconds=1))
        self.assertEqual(result.reason_code, "future_observation")

        self.price.run.started_at = AT
        self.price.run.finished_at = AT
        self.price.run.collected_at = AT
        self.assertEqual(evaluate_price_threshold(RULE, self.price, evaluated_at=AT).status, ThresholdStatus.MET)

        for collected_at, started_at, finished_at, expected_status in (
            (AT, None, None, ThresholdStatus.MET),
            (AT + timedelta(seconds=1), AT - timedelta(minutes=1), AT, ThresholdStatus.UNAVAILABLE),
            (None, AT + timedelta(seconds=1), None, ThresholdStatus.UNAVAILABLE),
            (None, None, AT + timedelta(seconds=1), ThresholdStatus.UNAVAILABLE),
            (AT, AT + timedelta(seconds=1), AT, ThresholdStatus.UNAVAILABLE),
            (AT, AT - timedelta(minutes=1), AT + timedelta(seconds=1), ThresholdStatus.UNAVAILABLE),
        ):
            with self.subTest(collected_at=collected_at, started_at=started_at, finished_at=finished_at):
                self.price.run.collected_at = collected_at
                self.price.run.started_at = started_at
                self.price.run.finished_at = finished_at
                res = evaluate_price_threshold(RULE, self.price, evaluated_at=AT)
                if expected_status == ThresholdStatus.MET:
                    self.assertEqual(res.status, ThresholdStatus.MET)
                else:
                    self.assertEqual((res.status, res.reason_code), (ThresholdStatus.UNAVAILABLE, "future_observation"))

    def test_evidence_snapshots_trace_without_mutating_inputs(self):
        result = evaluate_price_threshold(RULE, self.price, evaluated_at=AT)
        self.assertEqual((result.alert_type, result.rule.rule_version), ("market_price_threshold", "v2"))
        self.assertEqual((result.reason_code, result.evaluated_at), ("condition_met", AT))
        self.assertEqual((result.evidence.observation_id, result.evidence.revision), (205, 2))
        self.assertEqual((result.evidence.price, result.evidence.effective_date), (PRICE, DAY))
        self.assertEqual((result.evidence.source_code, result.evidence.source_name), ("ico", "ICO"))
        self.assertEqual((result.evidence.source_url, result.evidence.collected_at), ("https://example.org/ico", AT))
        self.assertEqual((result.evidence.run_id, result.evidence.raw_document_id), (7, 11))
        self.assertEqual(result.evidence.content_hash, "b" * 64)
        self.assertEqual((self.price.value, RULE.threshold), (PRICE, PRICE))
        with self.assertRaises(FrozenInstanceError):
            result.evidence.price = Decimal("1")


def _create_run(
    source: Source,
    *,
    status: str = CollectionRun.Status.SUCCEEDED,
    started_at: datetime = AT - timedelta(minutes=5),
    finished_at: datetime | None = None,
    collected_at: datetime | None = None,
    source_url: str = "",
) -> CollectionRun:
    run = CollectionRun.objects.create(
        source=source, status=status, finished_at=finished_at, collected_at=collected_at, source_url=source_url,
    )
    CollectionRun.objects.filter(pk=run.pk).update(started_at=started_at)
    run.started_at = started_at
    return run


class PriceThresholdLookupTests(TestCase):
    def test_lookup_reads_one_observation_with_optional_trace_and_performs_no_writes(self):
        source = Source.objects.create(code="ico", name="ICO")
        series = PriceSeries.objects.create(
            source=source, code="robustas", currency="USD", unit="usd_cent_per_lb", price_type="indicator",
        )
        run = _create_run(source)
        price = PriceObservation.objects.create(series=series, run=run, value=PRICE, effective_date=DAY)
        rule = replace(RULE, series_id=series.pk)
        with self.assertNumQueries(1):
            result = evaluate_price_threshold_by_id(rule, price.pk, evaluated_at=AT)
        self.assertEqual(result.status, ThresholdStatus.MET)
        self.assertEqual(result.evidence.run_id, run.pk)
        self.assertIsNone(result.evidence.raw_document_id)
        self.assertIsNone(result.evidence.collected_at)
        price.refresh_from_db()
        self.assertEqual((price.value, price.revision, price.is_current), (PRICE, 1, True))

    def test_lookup_distinguishes_missing_and_invalid_ids(self):
        with self.assertNumQueries(1):
            missing = evaluate_price_threshold_by_id(RULE, 205, evaluated_at=AT)
        self.assertEqual((missing.reason_code, missing.observation_id), ("observation_not_found", 205))
        with self.assertNumQueries(0):
            invalid = evaluate_price_threshold_by_id(RULE, -1, evaluated_at=AT)
            omitted = evaluate_price_threshold_by_id(RULE, None, evaluated_at=AT)
        self.assertEqual(invalid.reason_code, "invalid_observation_id")
        self.assertEqual(omitted.reason_code, "observation_not_found")


class PriceThresholdCrossingTests(SimpleTestCase):
    def setUp(self):
        self.source = Source(pk=1, code="ico", name="ICO")
        self.prev_raw = RawDocument(pk=10, source=self.source, content_hash="a" * 64)
        self.curr_raw = RawDocument(pk=11, source=self.source, content_hash="b" * 64)
        self.prev_run = CollectionRun(
            pk=6, source=self.source, source_url="https://example.org/ico/prev", raw_document=self.prev_raw,
            status=CollectionRun.Status.SUCCEEDED, collected_at=AT - timedelta(days=1),
        )
        self.curr_run = CollectionRun(
            pk=7, source=self.source, source_url="https://example.org/ico", raw_document=self.curr_raw,
            status=CollectionRun.Status.SUCCEEDED, collected_at=AT,
        )
        self.series = PriceSeries(
            pk=5, source=self.source, code="robustas", commodity="coffee", market="global",
            currency="USD", unit="usd_cent_per_lb", price_type="indicator",
        )
        self.previous = PriceObservation(
            pk=204, series=self.series, run=self.prev_run, effective_date=DAY - timedelta(days=1),
            revision=1, value=Decimal("136.2900"),
        )
        self.current = PriceObservation(
            pk=205, series=self.series, run=self.curr_run, effective_date=DAY,
            revision=2, value=PRICE,
        )

    def test_upward_and_downward_crossings_including_equality_boundaries(self):
        cases = (
            ("gt", "140.2700", "140.2700", "140.2701", ThresholdStatus.MET, "threshold_crossed"),
            ("gt", "140.2700", "140.2699", "140.2700", ThresholdStatus.NOT_MET, "condition_not_met"),
            ("gte", "140.2700", "140.2699", "140.2700", ThresholdStatus.MET, "threshold_crossed"),
            ("lt", "140.2700", "140.2700", "140.2699", ThresholdStatus.MET, "threshold_crossed"),
            ("lt", "140.2700", "140.2701", "140.2700", ThresholdStatus.NOT_MET, "condition_not_met"),
            ("lte", "140.2700", "140.2701", "140.2700", ThresholdStatus.MET, "threshold_crossed"),
        )
        for operator, threshold, prev_val, curr_val, expected_status, expected_reason in cases:
            with self.subTest(operator=operator, prev_val=prev_val, curr_val=curr_val):
                self.previous.value = Decimal(prev_val)
                self.current.value = Decimal(curr_val)
                rule = replace(RULE, operator=operator, threshold=Decimal(threshold))
                result = evaluate_price_threshold_crossing(rule, self.current, self.previous, evaluated_at=AT)
                self.assertEqual((result.status, result.reason_code), (expected_status, expected_reason))

    def test_distinguishes_already_met_exited_and_still_not_met(self):
        for prev_val, curr_val, curr_status, prev_status, reason in (
            ("140.5000", "141.0000", ThresholdStatus.MET, ThresholdStatus.MET, "already_met"),
            ("140.5000", "139.0000", ThresholdStatus.NOT_MET, ThresholdStatus.MET, "condition_exited"),
            ("136.2900", "139.0000", ThresholdStatus.NOT_MET, ThresholdStatus.NOT_MET, "condition_not_met"),
        ):
            with self.subTest(reason=reason):
                self.previous.value = Decimal(prev_val)
                self.current.value = Decimal(curr_val)
                result = evaluate_price_threshold_crossing(RULE, self.current, self.previous, evaluated_at=AT)
                self.assertEqual(result.status, ThresholdStatus.NOT_MET)
                self.assertEqual(result.reason_code, reason)
                self.assertEqual((result.current_status, result.previous_status), (curr_status, prev_status))

    def test_missing_observations_distinguish_current_state_from_crossing_unavailability(self):
        missing_prev = evaluate_price_threshold_crossing(RULE, self.current, None, evaluated_at=AT)
        self.assertEqual((missing_prev.status, missing_prev.reason_code), (ThresholdStatus.UNAVAILABLE, "previous_observation_not_found"))
        self.assertEqual((missing_prev.current_status, missing_prev.previous_status), (ThresholdStatus.MET, ThresholdStatus.UNAVAILABLE))
        self.assertEqual(missing_prev.current_observation_id, 205)
        self.assertIsNone(missing_prev.previous_observation_id)
        self.assertIsNotNone(missing_prev.current_evidence)
        self.assertIsNone(missing_prev.previous_evidence)

        missing_curr = evaluate_price_threshold_crossing(RULE, None, self.previous, evaluated_at=AT)
        self.assertEqual((missing_curr.status, missing_curr.reason_code), (ThresholdStatus.UNAVAILABLE, "observation_not_found"))
        self.assertEqual(missing_curr.current_status, ThresholdStatus.UNAVAILABLE)
        self.assertIsNone(missing_curr.current_evidence)

    def test_rejects_mismatched_series_currency_unit_price_type_and_source(self):
        other_source = Source(pk=2, code="giacaphe", name="Giacaphe")
        cases = (
            ("previous_series_mismatch", PriceSeries(pk=6, source=self.source, code="arabicas", commodity="coffee", market="global", currency="USD", unit="usd_cent_per_lb", price_type="indicator")),
            ("previous_currency_mismatch", PriceSeries(pk=5, source=self.source, code="robustas", commodity="coffee", market="global", currency="VND", unit="usd_cent_per_lb", price_type="indicator")),
            ("previous_unit_mismatch", PriceSeries(pk=5, source=self.source, code="robustas", commodity="coffee", market="global", currency="USD", unit="usd_per_tonne", price_type="indicator")),
            ("previous_price_type_mismatch", PriceSeries(pk=5, source=self.source, code="robustas", commodity="coffee", market="global", currency="USD", unit="usd_cent_per_lb", price_type="futures_republished")),
            ("previous_series_mismatch", PriceSeries(pk=5, source=other_source, code="robustas", commodity="coffee", market="global", currency="USD", unit="usd_cent_per_lb", price_type="indicator")),
        )
        for expected_reason, bad_series in cases:
            with self.subTest(expected_reason=expected_reason, source_id=bad_series.source_id):
                self.previous.series = bad_series
                self.prev_run.source = bad_series.source
                result = evaluate_price_threshold_crossing(RULE, self.current, self.previous, evaluated_at=AT)
                self.assertEqual((result.status, result.reason_code), (ThresholdStatus.UNAVAILABLE, expected_reason))

    def test_rejects_invalid_order_duplicate_and_future_observations(self):
        same_day = replace_obs_date(self.previous, DAY)
        self.assertEqual(
            evaluate_price_threshold_crossing(RULE, self.current, same_day, evaluated_at=AT).reason_code,
            "invalid_observation_order",
        )
        newer_prev = replace_obs_date(self.previous, DAY + timedelta(days=1))
        self.assertEqual(
            evaluate_price_threshold_crossing(RULE, self.current, newer_prev, evaluated_at=AT + timedelta(days=2)).reason_code,
            "invalid_observation_order",
        )
        self.assertEqual(
            evaluate_price_threshold_crossing(RULE, self.current, self.current, evaluated_at=AT).reason_code,
            "duplicate_observation",
        )
        self.curr_run.collected_at = AT + timedelta(seconds=1)
        self.assertEqual(
            evaluate_price_threshold_crossing(RULE, self.current, self.previous, evaluated_at=AT).reason_code,
            "future_observation",
        )
        self.curr_run.collected_at = AT
        self.prev_run.collected_at = AT + timedelta(seconds=1)
        self.assertEqual(
            evaluate_price_threshold_crossing(RULE, self.current, self.previous, evaluated_at=AT).reason_code,
            "previous_future_observation",
        )

    def test_rejects_invalid_revision_current_flag_value_and_run_and_preserves_cf008a(self):
        for bad_revision in (0, -1, True):
            with self.subTest(bad_revision=bad_revision):
                self.current.revision = bad_revision
                self.assertEqual(evaluate_price_threshold(RULE, self.current, evaluated_at=AT).reason_code, "invalid_observation")
                self.current.revision = 2
                self.previous.revision = bad_revision
                self.assertEqual(
                    evaluate_price_threshold_crossing(RULE, self.current, self.previous, evaluated_at=AT).reason_code,
                    "previous_invalid_observation",
                )
                self.previous.revision = 1

        for bad_date in (AT, None):
            with self.subTest(bad_date=bad_date):
                bad_curr = replace_obs_date(self.current, bad_date)
                self.assertEqual(evaluate_price_threshold(RULE, bad_curr, evaluated_at=AT).reason_code, "invalid_observation")
                bad_prev = replace_obs_date(self.previous, bad_date)
                self.assertEqual(
                    evaluate_price_threshold_crossing(RULE, self.current, bad_prev, evaluated_at=AT).reason_code,
                    "previous_invalid_observation",
                )

        self.previous.is_current = False
        self.assertEqual(
            evaluate_price_threshold_crossing(RULE, self.current, self.previous, evaluated_at=AT).reason_code,
            "previous_observation_not_current",
        )
        self.previous.is_current = True

        self.prev_run.status = CollectionRun.Status.FAILED
        self.assertEqual(
            evaluate_price_threshold_crossing(RULE, self.current, self.previous, evaluated_at=AT).reason_code,
            "previous_invalid_collection_run",
        )
        self.prev_run.status = CollectionRun.Status.SUCCEEDED
        self.prev_run.source_id = 99
        self.assertEqual(
            evaluate_price_threshold_crossing(RULE, self.current, self.previous, evaluated_at=AT).reason_code,
            "previous_invalid_collection_run",
        )

    def test_crossing_uses_full_decimal_precision_and_dual_frozen_evidence(self):
        self.previous.value = Decimal("140.26999999")
        self.current.value = Decimal("140.27000001")
        rule = replace(RULE, operator="gt", threshold=Decimal("140.27000000"))
        with localcontext() as context:
            context.prec = 2
            result = evaluate_price_threshold_crossing(rule, self.current, self.previous, evaluated_at=AT)
        self.assertEqual((result.alert_type, result.status, result.reason_code), ("market_price_threshold_crossing", ThresholdStatus.MET, "threshold_crossed"))
        self.assertEqual((result.current_delta, result.previous_delta), (Decimal("0.00000001"), Decimal("-0.00000001")))
        self.assertEqual((result.current_evidence.observation_id, result.current_evidence.revision, result.current_evidence.content_hash), (205, 2, "b" * 64))
        self.assertEqual((result.previous_evidence.observation_id, result.previous_evidence.revision, result.previous_evidence.content_hash), (204, 1, "a" * 64))
        with self.assertRaises(FrozenInstanceError):
            result.previous_evidence.price = Decimal("1")


def replace_obs_date(observation: PriceObservation, effective_date: date) -> PriceObservation:
    return PriceObservation(
        pk=observation.pk,
        series=observation.series,
        run=observation.run,
        effective_date=effective_date,
        revision=observation.revision,
        value=observation.value,
        is_current=observation.is_current,
    )


class PriceThresholdCrossingLookupTests(TestCase):
    def test_lookup_reads_pair_in_one_query_without_writes(self):
        source = Source.objects.create(code="ico", name="ICO")
        series = PriceSeries.objects.create(
            source=source, code="robustas", currency="USD", unit="usd_cent_per_lb", price_type="indicator",
        )
        run = _create_run(source)
        previous = PriceObservation.objects.create(
            series=series, run=run, value=Decimal("136.2900"), effective_date=DAY - timedelta(days=1),
        )
        current = PriceObservation.objects.create(
            series=series, run=run, value=PRICE, effective_date=DAY,
        )
        rule = replace(RULE, series_id=series.pk)
        with self.assertNumQueries(1):
            result = evaluate_price_threshold_crossing_by_id(rule, current.pk, previous.pk, evaluated_at=AT)
        self.assertEqual((result.status, result.reason_code), (ThresholdStatus.MET, "threshold_crossed"))
        self.assertEqual((result.current_evidence.observation_id, result.previous_evidence.observation_id), (current.pk, previous.pk))
        current.refresh_from_db()
        previous.refresh_from_db()
        self.assertEqual((current.revision, previous.revision), (1, 1))

    def test_lookup_preserves_missing_ids_and_rejects_invalid_ids_without_queries(self):
        source = Source.objects.create(code="ico", name="ICO")
        series = PriceSeries.objects.create(
            source=source, code="robustas", currency="USD", unit="usd_cent_per_lb", price_type="indicator",
        )
        run = _create_run(source)
        previous = PriceObservation.objects.create(
            series=series, run=run, value=Decimal("136.2900"), effective_date=DAY - timedelta(days=1),
        )
        current = PriceObservation.objects.create(series=series, run=run, value=PRICE, effective_date=DAY)
        rule = replace(RULE, series_id=series.pk)
        with self.assertNumQueries(1):
            missing_prev = evaluate_price_threshold_crossing_by_id(rule, current.pk, 9999, evaluated_at=AT)
        self.assertEqual((missing_prev.status, missing_prev.reason_code), (ThresholdStatus.UNAVAILABLE, "previous_observation_not_found"))
        self.assertEqual((missing_prev.current_observation_id, missing_prev.previous_observation_id), (current.pk, 9999))
        self.assertEqual(missing_prev.current_status, ThresholdStatus.MET)
        with self.assertNumQueries(1):
            missing_curr = evaluate_price_threshold_crossing_by_id(rule, 9999, previous.pk, evaluated_at=AT)
        self.assertEqual((missing_curr.status, missing_curr.reason_code), (ThresholdStatus.UNAVAILABLE, "observation_not_found"))
        self.assertEqual((missing_curr.current_observation_id, missing_curr.previous_observation_id), (9999, previous.pk))
        self.assertEqual(missing_curr.current_status, ThresholdStatus.UNAVAILABLE)
        self.assertIsNone(missing_curr.current_evidence)
        with self.assertNumQueries(0):
            both_omitted = evaluate_price_threshold_crossing_by_id(rule, None, None, evaluated_at=AT)
            bad_curr = evaluate_price_threshold_crossing_by_id(rule, -1, current.pk, evaluated_at=AT)
            bad_prev = evaluate_price_threshold_crossing_by_id(rule, current.pk, True, evaluated_at=AT)
        self.assertEqual((both_omitted.status, both_omitted.reason_code), (ThresholdStatus.UNAVAILABLE, "observation_not_found"))
        self.assertEqual((both_omitted.current_observation_id, both_omitted.previous_observation_id), (None, None))
        self.assertEqual(bad_curr.reason_code, "invalid_observation_id")
        self.assertEqual((bad_prev.reason_code, bad_prev.current_observation_id), ("invalid_previous_observation_id", current.pk))


class PriceChangeTests(SimpleTestCase):
    def setUp(self):
        self.source = Source(pk=1, code="ico", name="ICO")
        self.prev_raw = RawDocument(pk=10, source=self.source, content_hash="a" * 64)
        self.curr_raw = RawDocument(pk=11, source=self.source, content_hash="b" * 64)
        self.prev_run = CollectionRun(
            pk=6, source=self.source, source_url="https://example.org/ico/prev", raw_document=self.prev_raw,
            status=CollectionRun.Status.SUCCEEDED, collected_at=AT - timedelta(days=1),
        )
        self.curr_run = CollectionRun(
            pk=7, source=self.source, source_url="https://example.org/ico", raw_document=self.curr_raw,
            status=CollectionRun.Status.SUCCEEDED, collected_at=AT,
        )
        self.series = PriceSeries(
            pk=5, source=self.source, code="robustas", commodity="coffee", market="global",
            currency="USD", unit="usd_cent_per_lb", price_type="indicator",
        )
        self.previous = PriceObservation(
            pk=200, series=self.series, run=self.prev_run, effective_date=DAY - timedelta(days=1),
            revision=1, value=Decimal("136.2900"),
        )
        self.current = PriceObservation(
            pk=205, series=self.series, run=self.curr_run, effective_date=DAY,
            revision=2, value=PRICE,
        )

    def test_increase_decrease_and_unchanged_for_absolute_and_percentage(self):
        cases = (
            ("136.2900", "140.2700", Decimal("3.9800"), Decimal("2.9202"), PriceChangeMetric.ABSOLUTE, "gte", Decimal("3"), ThresholdStatus.MET, "usd_cent_per_lb"),
            ("136.2900", "140.2700", Decimal("3.9800"), Decimal("2.9202"), PriceChangeMetric.PERCENTAGE, "gte", Decimal("2"), ThresholdStatus.MET, "percent"),
            ("100.0000", "97.0000", Decimal("-3.0000"), Decimal("-3.0000"), PriceChangeMetric.PERCENTAGE, "lte", Decimal("-3"), ThresholdStatus.MET, "percent"),
            ("100.0000", "97.0000", Decimal("-3.0000"), Decimal("-3.0000"), PriceChangeMetric.ABSOLUTE, "lt", Decimal("-3"), ThresholdStatus.NOT_MET, "usd_cent_per_lb"),
            ("100.0000", "100.0000", Decimal("0.0000"), Decimal("0.0000"), PriceChangeMetric.PERCENTAGE, "lte", Decimal("0"), ThresholdStatus.MET, "percent"),
            ("100.0000", "100.0000", Decimal("0.0000"), Decimal("0.0000"), PriceChangeMetric.ABSOLUTE, "gt", Decimal("0"), ThresholdStatus.NOT_MET, "usd_cent_per_lb"),
        )
        for prev_val, curr_val, exp_abs, exp_pct_disp, metric, op, th, exp_status, exp_unit in cases:
            with self.subTest(prev_val=prev_val, curr_val=curr_val, metric=metric, op=op, th=th):
                self.previous.value = Decimal(prev_val)
                self.current.value = Decimal(curr_val)
                rule = replace(CHANGE_RULE, metric=metric, operator=op, threshold=th)
                result = evaluate_price_change(rule, self.current, self.previous, evaluated_at=AT)
                self.assertEqual(result.status, exp_status)
                self.assertEqual(result.reason_code, "condition_met" if exp_status == ThresholdStatus.MET else "condition_not_met")
                self.assertEqual(result.absolute_change, exp_abs)
                self.assertEqual(result.percentage_change_display, exp_pct_disp)
                self.assertEqual(result.evaluated_unit, exp_unit)
                self.assertEqual(result.period_days, 1)

    def test_all_four_operators_and_equality_boundaries_for_both_metrics(self):
        self.previous.value = Decimal("100.0000")
        self.current.value = Decimal("105.0000")
        for metric, boundary in (
            (PriceChangeMetric.ABSOLUTE, Decimal("5.0000")),
            (PriceChangeMetric.PERCENTAGE, Decimal("5.0000")),
        ):
            for threshold, expected in (
                (boundary - Decimal("0.0001"), (True, True, False, False)),
                (boundary, (False, True, False, True)),
                (boundary + Decimal("0.0001"), (False, False, True, True)),
            ):
                for operator, matches in zip(("gt", "gte", "lt", "lte"), expected):
                    with self.subTest(metric=metric, threshold=threshold, operator=operator):
                        rule = replace(CHANGE_RULE, metric=metric, operator=operator, threshold=threshold)
                        result = evaluate_price_change(rule, self.current, self.previous, evaluated_at=AT)
                        self.assertEqual(result.status, ThresholdStatus.MET if matches else ThresholdStatus.NOT_MET)

    def test_negative_threshold_uses_signed_value_without_absolute_conversion(self):
        self.previous.value = Decimal("100.0000")
        self.current.value = Decimal("105.0000")
        drop_rule = replace(CHANGE_RULE, metric=PriceChangeMetric.PERCENTAGE, operator="lte", threshold=Decimal("-3"))
        self.assertEqual(evaluate_price_change(drop_rule, self.current, self.previous, evaluated_at=AT).status, ThresholdStatus.NOT_MET)

        self.current.value = Decimal("96.5000")
        result = evaluate_price_change(drop_rule, self.current, self.previous, evaluated_at=AT)
        self.assertEqual(result.status, ThresholdStatus.MET)
        self.assertEqual(result.percentage_change, Decimal("-3.5"))
        self.assertEqual(result.delta, Decimal("-0.5"))

    def test_tiny_differences_around_threshold_avoid_premature_rounding(self):
        # 3.98 / 136.29 * 100 = 2.9202435982... (> 2.9202 even though display rounds to 2.9202).
        rule = replace(CHANGE_RULE, metric=PriceChangeMetric.PERCENTAGE, operator="gt", threshold=Decimal("2.9202"))
        result = evaluate_price_change(rule, self.current, self.previous, evaluated_at=AT)
        self.assertEqual(result.status, ThresholdStatus.MET)
        self.assertEqual(result.percentage_change_display, Decimal("2.9202"))
        self.assertEqual(
            evaluate_price_change(replace(rule, operator="lte"), self.current, self.previous, evaluated_at=AT).status,
            ThresholdStatus.NOT_MET,
        )

        # Repeating decimal 100 / 3 = 33.3333... > 33.33333333333333333333333333333333, ignoring ambient context prec=2.
        self.previous.value = Decimal("3.0000")
        self.current.value = Decimal("4.0000")
        rep_rule = replace(
            CHANGE_RULE, metric=PriceChangeMetric.PERCENTAGE, operator="gt",
            threshold=Decimal("33.33333333333333333333333333333333"),
        )
        with localcontext() as context:
            context.prec = 2
            rep_result = evaluate_price_change(rep_rule, self.current, self.previous, evaluated_at=AT)
        self.assertEqual(rep_result.status, ThresholdStatus.MET)

    def test_invalid_rules_thresholds_and_previous_zero_or_invalid_values(self):
        for args, reason in (
            ({"rule_id": ""}, "invalid_rule"),
            ({"series_id": True}, "invalid_rule"),
            ({"metric": "ratio"}, "unsupported_change_metric"),
            ({"metric": 1}, "unsupported_change_metric"),
            ({"operator": "!="}, "unsupported_operator"),
            ({"currency": "EUR"}, "unsupported_currency"),
            ({"unit": "kg"}, "unsupported_unit"),
            ({"price_type": "spot"}, "unsupported_price_type"),
        ):
            with self.subTest(args=args):
                res = evaluate_price_change(replace(CHANGE_RULE, **args), self.current, self.previous, evaluated_at=AT)
                self.assertEqual((res.status, res.reason_code), (ThresholdStatus.UNAVAILABLE, reason))

        for bad_threshold in (Decimal("NaN"), Decimal("Infinity"), Decimal("-Infinity"), 2.0, 2, "2", None):
            with self.subTest(bad_threshold=bad_threshold):
                res = evaluate_price_change(replace(CHANGE_RULE, threshold=bad_threshold), self.current, self.previous, evaluated_at=AT)
                self.assertEqual((res.status, res.reason_code), (ThresholdStatus.UNAVAILABLE, "invalid_threshold"))

        for bad_prev in (Decimal("0"), Decimal("-1"), Decimal("NaN"), Decimal("Infinity"), 100.0):
            with self.subTest(bad_prev=bad_prev):
                self.previous.value = bad_prev
                res = evaluate_price_change(CHANGE_RULE, self.current, self.previous, evaluated_at=AT)
                self.assertEqual((res.status, res.reason_code), (ThresholdStatus.UNAVAILABLE, "previous_invalid_observation"))
                self.assertIsNotNone(res.current_evidence)

    def test_rejects_missing_mismatched_invalid_future_and_bad_order_and_traces_multiday_gap(self):
        missing_prev = evaluate_price_change(CHANGE_RULE, self.current, None, evaluated_at=AT)
        self.assertEqual((missing_prev.status, missing_prev.reason_code), (ThresholdStatus.UNAVAILABLE, "previous_observation_not_found"))
        self.assertIsNotNone(missing_prev.current_evidence)
        self.assertIsNone(missing_prev.previous_evidence)

        missing_curr = evaluate_price_change(CHANGE_RULE, None, self.previous, evaluated_at=AT)
        self.assertEqual((missing_curr.status, missing_curr.reason_code), (ThresholdStatus.UNAVAILABLE, "observation_not_found"))

        other_source = Source(pk=2, code="giacaphe", name="Giacaphe")
        self.previous.series = PriceSeries(
            pk=6, source=other_source, code="arabicas", commodity="coffee", market="global",
            currency="USD", unit="usd_cent_per_lb", price_type="indicator",
        )
        self.prev_run.source = other_source
        self.assertEqual(evaluate_price_change(CHANGE_RULE, self.current, self.previous, evaluated_at=AT).reason_code, "previous_series_mismatch")
        self.previous.series = self.series
        self.prev_run.source = self.source

        self.previous.is_current = False
        self.assertEqual(evaluate_price_change(CHANGE_RULE, self.current, self.previous, evaluated_at=AT).reason_code, "previous_observation_not_current")
        self.previous.is_current = True

        self.previous.revision = 0
        self.assertEqual(evaluate_price_change(CHANGE_RULE, self.current, self.previous, evaluated_at=AT).reason_code, "previous_invalid_observation")
        self.previous.revision = 1

        self.prev_run.status = CollectionRun.Status.FAILED
        self.assertEqual(evaluate_price_change(CHANGE_RULE, self.current, self.previous, evaluated_at=AT).reason_code, "previous_invalid_collection_run")
        self.prev_run.status = CollectionRun.Status.SUCCEEDED

        self.assertEqual(evaluate_price_change(CHANGE_RULE, self.current, self.current, evaluated_at=AT).reason_code, "duplicate_observation")
        self.assertEqual(evaluate_price_change(CHANGE_RULE, self.current, replace_obs_date(self.previous, DAY), evaluated_at=AT).reason_code, "invalid_observation_order")
        self.assertEqual(evaluate_price_change(CHANGE_RULE, self.current, self.previous, evaluated_at=AT - timedelta(days=1)).reason_code, "future_observation")

        self.prev_run.collected_at = None
        self.prev_run.started_at = AT + timedelta(seconds=1)
        self.assertEqual(evaluate_price_change(CHANGE_RULE, self.current, self.previous, evaluated_at=AT).reason_code, "previous_future_observation")
        self.prev_run.started_at = AT - timedelta(days=1)
        self.prev_run.finished_at = AT + timedelta(seconds=1)
        self.assertEqual(evaluate_price_change(CHANGE_RULE, self.current, self.previous, evaluated_at=AT).reason_code, "previous_future_observation")
        self.prev_run.collected_at = AT
        self.prev_run.started_at = AT
        self.prev_run.finished_at = AT
        self.curr_run.started_at = AT
        self.curr_run.finished_at = AT
        self.assertEqual(evaluate_price_change(CHANGE_RULE, self.current, self.previous, evaluated_at=AT).status, ThresholdStatus.MET)

        gap_prev = replace_obs_date(self.previous, DAY - timedelta(days=5))
        res = evaluate_price_change(CHANGE_RULE, self.current, gap_prev, evaluated_at=AT)
        self.assertEqual(res.alert_type, "market_price_change")
        self.assertEqual(res.period_days, 5)
        self.assertEqual((res.current_evidence.observation_id, res.current_evidence.revision, res.current_evidence.content_hash), (205, 2, "b" * 64))
        self.assertEqual((res.previous_evidence.observation_id, res.previous_evidence.revision, res.previous_evidence.content_hash), (200, 1, "a" * 64))
        self.assertEqual((res.rule.rule_id, res.rule.rule_version, res.evaluated_at), ("robustas-change", "v1", AT))
        with self.assertRaises(FrozenInstanceError):
            res.current_evidence.price = Decimal("1")


class PriceChangeLookupAndSelectionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.source = Source.objects.create(code="ico", name="ICO")
        cls.other_source = Source.objects.create(code="giacaphe", name="Giacaphe")
        cls.series = PriceSeries.objects.create(
            source=cls.source, code="robustas", currency="USD", unit="usd_cent_per_lb", price_type="indicator",
        )
        cls.other_series = PriceSeries.objects.create(
            source=cls.other_source, code="arabicas", currency="USD", unit="usd_cent_per_lb", price_type="indicator",
        )
        cls.ok_run = _create_run(
            cls.source, collected_at=AT, finished_at=AT, source_url="https://example.org/ico",
        )
        cls.other_run = _create_run(
            cls.other_source, collected_at=AT, finished_at=AT, source_url="https://example.org/gc",
        )
        cls.failed_run = _create_run(
            cls.source, status=CollectionRun.Status.FAILED, collected_at=AT, finished_at=AT,
        )
        cls.future_run = _create_run(
            cls.source, collected_at=AT + timedelta(hours=1),
        )
        cls.future_started_run = _create_run(
            cls.source, started_at=AT + timedelta(seconds=1), collected_at=None,
        )
        cls.future_finished_run = _create_run(
            cls.source, finished_at=AT + timedelta(seconds=1), collected_at=AT,
        )

    def test_lookup_by_id_queries_once_preserves_missing_and_rejects_invalid_with_zero_queries(self):
        prev_obs = PriceObservation.objects.create(
            series=self.series, run=self.ok_run, value=Decimal("136.2900"), effective_date=DAY - timedelta(days=3),
        )
        curr_obs = PriceObservation.objects.create(
            series=self.series, run=self.ok_run, value=PRICE, effective_date=DAY,
        )
        rule = replace(CHANGE_RULE, series_id=self.series.pk)
        with self.assertNumQueries(1):
            result = evaluate_price_change_by_id(rule, curr_obs.pk, prev_obs.pk, evaluated_at=AT)
        self.assertEqual((result.status, result.period_days, result.absolute_change), (ThresholdStatus.MET, 3, Decimal("3.9800")))
        with self.assertNumQueries(1):
            missing_prev = evaluate_price_change_by_id(rule, curr_obs.pk, 9999, evaluated_at=AT)
        self.assertEqual((missing_prev.reason_code, missing_prev.current_observation_id, missing_prev.previous_observation_id), ("previous_observation_not_found", curr_obs.pk, 9999))
        with self.assertNumQueries(0):
            both_none = evaluate_price_change_by_id(rule, None, None, evaluated_at=AT)
            bad_curr = evaluate_price_change_by_id(rule, -1, prev_obs.pk, evaluated_at=AT)
            bad_prev = evaluate_price_change_by_id(rule, curr_obs.pk, True, evaluated_at=AT)
        self.assertEqual((both_none.reason_code, bad_curr.reason_code, bad_prev.reason_code), ("observation_not_found", "invalid_observation_id", "invalid_previous_observation_id"))

    def test_for_series_selects_latest_two_valid_observations_across_gaps_and_noise_in_one_query(self):
        rule = replace(CHANGE_RULE, series_id=self.series.pk, metric=PriceChangeMetric.ABSOLUTE, threshold=Decimal("3"))
        with self.assertNumQueries(1):
            empty = evaluate_price_change_for_series(rule, evaluated_at=AT)
        self.assertEqual((empty.status, empty.reason_code), (ThresholdStatus.UNAVAILABLE, "observation_not_found"))

        prev_valid = PriceObservation.objects.create(
            series=self.series, run=self.ok_run, value=Decimal("136.2900"), effective_date=DAY - timedelta(days=6),
        )
        with self.assertNumQueries(1):
            only_one = evaluate_price_change_for_series(rule, evaluated_at=AT)
        self.assertEqual((only_one.status, only_one.reason_code), (ThresholdStatus.UNAVAILABLE, "previous_observation_not_found"))
        self.assertEqual(only_one.current_evidence.observation_id, prev_valid.pk)

        # Interleave non-consecutive IDs, superseded revisions, failed runs, and future rows.
        PriceObservation.objects.create(series=self.other_series, run=self.other_run, value=Decimal("200.0000"), effective_date=DAY - timedelta(days=2))
        PriceObservation.objects.create(series=self.series, run=self.ok_run, value=Decimal("150.0000"), effective_date=DAY - timedelta(days=2), revision=1, is_current=False)
        PriceObservation.objects.create(series=self.series, run=self.failed_run, value=Decimal("160.0000"), effective_date=DAY - timedelta(days=1))
        PriceObservation.objects.create(series=self.series, run=self.future_started_run, value=Decimal("165.0000"), effective_date=DAY - timedelta(days=5))
        PriceObservation.objects.create(series=self.series, run=self.future_finished_run, value=Decimal("168.0000"), effective_date=DAY - timedelta(days=3))
        PriceObservation.objects.create(series=self.series, run=self.future_run, value=Decimal("170.0000"), effective_date=DAY + timedelta(days=1))
        curr_valid = PriceObservation.objects.create(series=self.series, run=self.ok_run, value=PRICE, effective_date=DAY)

        with self.assertNumQueries(1):
            result = evaluate_price_change_for_series(rule, evaluated_at=AT)
        self.assertEqual((result.status, result.reason_code), (ThresholdStatus.MET, "condition_met"))
        self.assertEqual((result.current_observation_id, result.previous_observation_id), (curr_valid.pk, prev_valid.pk))
        self.assertEqual((result.period_days, result.absolute_change), (6, Decimal("3.9800")))

        with self.assertNumQueries(0):
            invalid_rule = evaluate_price_change_for_series(replace(rule, metric="bad"), evaluated_at=AT)
            naive_time = evaluate_price_change_for_series(rule, evaluated_at=AT.replace(tzinfo=None))
        self.assertEqual((invalid_rule.reason_code, naive_time.reason_code), ("unsupported_change_metric", "invalid_evaluation_time"))
