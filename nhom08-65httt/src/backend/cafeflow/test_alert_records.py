import json
from dataclasses import FrozenInstanceError, replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.test import SimpleTestCase, TestCase

from cafeflow.alert_records import (
    EVIDENCE_SCHEMA_VERSION,
    AlertContext,
    AlertNormalizationError,
    AlertType,
    normalize_alert_evidence,
)
from cafeflow.budget_alerts import evaluate_budget_alert
from cafeflow.data_quality_alerts import (
    DataCondition,
    DataKind,
    DataQualityEvidence,
    DataQualityResult,
    DataQualityRule,
    LatestCollectionRun,
)
from cafeflow.price_alerts import (
    PriceChangeMetric,
    PriceChangeRule,
    PriceThresholdRule,
    ThresholdStatus,
    evaluate_price_change,
    evaluate_price_threshold,
    evaluate_price_threshold_crossing,
)
from cafeflow.procurement_cost import calculate_procurement_cost
from cafeflow.procurement_inputs import (
    CollectionTrace,
    Freshness,
    FxInput,
    PriceInput,
    ProcurementInputs,
    SelectionMode,
)
from market.models import CollectionRun, PriceObservation, PriceSeries, RawDocument, Source


VN = ZoneInfo("Asia/Ho_Chi_Minh")
AT = datetime(2026, 11, 29, 13, 29, 19, 346342, tzinfo=VN)
DAY_CURR = date(2026, 11, 26)
DAY_PREV = date(2026, 11, 25)


class AlertEvidenceNormalizationTests(SimpleTestCase):
    def setUp(self):
        self.source = Source(pk=1, code="ico", name="International Coffee Organization (ICO)")
        self.raw = RawDocument(pk=3, source=self.source, content_hash="d" * 64)
        self.run = CollectionRun(
            pk=3,
            source=self.source,
            source_url="https://icocoffee.org/documents/cip.pdf",
            raw_document=self.raw,
            status=CollectionRun.Status.SUCCEEDED,
            started_at=AT - timedelta(minutes=2),
            finished_at=AT - timedelta(minutes=1),
            collected_at=AT - timedelta(minutes=1),
        )
        self.series = PriceSeries(
            pk=5,
            source=self.source,
            code="robustas",
            commodity="robusta",
            market="global",
            currency="USD",
            unit="usd_cent_per_lb",
            price_type="indicator",
        )
        self.previous = PriceObservation(
            pk=200, series=self.series, run=self.run, effective_date=DAY_PREV, revision=1, value=Decimal("136.2900"),
        )
        self.current = PriceObservation(
            pk=205, series=self.series, run=self.run, effective_date=DAY_CURR, revision=1, value=Decimal("140.2700"),
        )

    def _assert_json_safe(self, evidence):
        payload = evidence.to_dict()
        serialized = json.dumps(payload, allow_nan=False)
        decoded = json.loads(serialized)
        self.assertEqual(decoded["schema_version"], EVIDENCE_SCHEMA_VERSION)
        return payload, decoded

    def test_price_threshold_met_not_met_and_unavailable_without_fake_data(self):
        met_rule = PriceThresholdRule("th-140", 5, Decimal("140"), "gte", "USD", "usd_cent_per_lb", "indicator", "v1")
        met_ev = normalize_alert_evidence(evaluate_price_threshold(met_rule, self.current, evaluated_at=AT))
        self.assertEqual((met_ev.alert_type, met_ev.status, met_ev.is_actionable), (AlertType.MARKET_PRICE_THRESHOLD, ThresholdStatus.MET, True))
        self.assertEqual((met_ev.metric.observed_value, met_ev.metric.threshold_value, met_ev.metric.delta), ("140.2700", "140", "0.2700"))
        self.assertEqual(len(met_ev.records), 1)
        self.assertEqual((met_ev.records[0].role, met_ev.records[0].observation_id), ("current", 205))
        self._assert_json_safe(met_ev)

        not_met_ev = normalize_alert_evidence(
            evaluate_price_threshold(replace(met_rule, threshold=Decimal("145")), self.current, evaluated_at=AT),
        )
        self.assertEqual((not_met_ev.status, not_met_ev.is_actionable), (ThresholdStatus.NOT_MET, False))
        self._assert_json_safe(not_met_ev)

        bad_rule = replace(met_rule, threshold=Decimal("NaN"))
        unavail_ev = normalize_alert_evidence(evaluate_price_threshold(bad_rule, None, evaluated_at=AT))
        self.assertEqual((unavail_ev.status, unavail_ev.is_actionable, unavail_ev.records), (ThresholdStatus.UNAVAILABLE, False, ()))
        self.assertIsNone(unavail_ev.metric.threshold_value)
        self.assertIn("observation", unavail_ev.missing_context)
        self._assert_json_safe(unavail_ev)

    def test_crossing_and_price_change_preserve_current_then_previous_order_and_metrics(self):
        cross_rule = PriceThresholdRule("cross-140", 5, Decimal("140"), "gte", "USD", "usd_cent_per_lb", "indicator", "v2")
        cross_ev = normalize_alert_evidence(
            evaluate_price_threshold_crossing(cross_rule, self.current, self.previous, evaluated_at=AT),
        )
        self.assertEqual((cross_ev.alert_type, cross_ev.status, cross_ev.reason_code), (AlertType.MARKET_PRICE_THRESHOLD_CROSSING, ThresholdStatus.MET, "threshold_crossed"))
        self.assertEqual([(r.role, r.observation_id, r.value) for r in cross_ev.records], [("current", 205, "140.2700"), ("previous", 200, "136.2900")])
        self._assert_json_safe(cross_ev)

        chg_rule = PriceChangeRule("chg-pct", 5, PriceChangeMetric.PERCENTAGE, Decimal("2"), "gte", "USD", "usd_cent_per_lb", "indicator", "v1")
        chg_ev = normalize_alert_evidence(evaluate_price_change(chg_rule, self.current, self.previous, evaluated_at=AT))
        self.assertEqual((chg_ev.alert_type, chg_ev.status, chg_ev.is_actionable), (AlertType.MARKET_PRICE_CHANGE, ThresholdStatus.MET, True))
        self.assertEqual([(r.role, r.observation_id) for r in chg_ev.records], [("current", 205), ("previous", 200)])
        _, decoded = self._assert_json_safe(chg_ev)
        self.assertEqual(decoded["metric"]["unit"], "percent")
        self.assertEqual(decoded["metric"]["details"]["period_days"], 1)
        self.assertEqual(decoded["metric"]["details"]["absolute_change"], "3.9800")
        self.assertEqual(decoded["metric"]["details"]["percentage_change_display"], "2.9202")

        missing_prev = normalize_alert_evidence(evaluate_price_threshold_crossing(cross_rule, self.current, None, evaluated_at=AT))
        self.assertEqual(missing_prev.missing_context, ("previous_observation",))
        self.assertEqual([(r.role, r.observation_id) for r in missing_prev.records], [("current", 205)])
        self._assert_json_safe(missing_prev)

    def test_budget_alert_with_inputs_context_and_cost_only_without_fake_evaluated_at(self):
        cost = calculate_procurement_cost(
            quantity_kg=Decimal("1000"),
            budget_vnd=Decimal("80000000"),
            reference_price_vnd_per_kg=Decimal("80495.801"),
        )
        price_trace = CollectionTrace("ico", "ICO", "https://icocoffee.org/cip.pdf", 3, AT - timedelta(minutes=2), AT - timedelta(minutes=1), 3, "d" * 64)
        fx_trace = CollectionTrace("vietcombank", "Vietcombank", "https://vietcombank.com.vn/xml", 4, AT - timedelta(minutes=2), AT - timedelta(minutes=1), 4, "e" * 64)
        inputs = ProcurementInputs(
            reference_at=AT,
            reference_date=DAY_CURR,
            fx_reference_at=AT,
            price=PriceInput(205, 5, "robustas", "ICO Robustas", "robusta", "global", "", "USD", "usd_cent_per_lb", "indicator", Decimal("140.2700"), DAY_CURR, 1, price_trace),
            fx=FxInput(52, "USD", "sell", Decimal("26030.0000"), AT - timedelta(hours=1), 1, fx_trace),
            price_freshness=Freshness(3, 7, "within_threshold"),
            fx_freshness=Freshness(timedelta(hours=1), timedelta(hours=24), "within_threshold"),
            cost=cost,
            selection_mode=SelectionMode.CURRENT_PLANNING,
        )
        budget_res = evaluate_budget_alert(inputs, rule_id="budget-over", rule_version="v1")
        ctx = AlertContext(plan_id=12, scenario_id="scn-9", scenario_revision=2, evaluated_at=AT)
        ev = normalize_alert_evidence(budget_res, context=ctx)
        self.assertEqual((ev.alert_type, ev.status, ev.is_actionable), (AlertType.PROCUREMENT_BUDGET_EXCEEDED, ThresholdStatus.MET, True))
        self.assertEqual([(r.role, r.observation_id, r.unit) for r in ev.records], [("price", 205, "usd_cent_per_lb"), ("fx", 52, "VND/USD")])
        self.assertEqual(ev.missing_context, ())
        _, decoded = self._assert_json_safe(ev)
        self.assertEqual(decoded["target"]["plan_id"], 12)
        self.assertEqual(decoded["target"]["scenario_id"], "scn-9")
        self.assertEqual(decoded["metric"]["observed_value"], "80495801")
        self.assertEqual(decoded["metric"]["threshold_value"], "80000000")
        self.assertEqual(decoded["metric"]["delta"], "495801")

        # Cost-only without ProcurementInputs or context must NOT fabricate evaluated_at or plan/scenario IDs.
        cost_only = normalize_alert_evidence(evaluate_budget_alert(cost, rule_id="budget-over", rule_version="v1"))
        self.assertIsNone(cost_only.evaluated_at)
        self.assertEqual(cost_only.records, ())
        self.assertEqual(cost_only.missing_context, ("procurement_inputs", "evaluated_at", "plan_id", "scenario_id"))
        self._assert_json_safe(cost_only)

        missing_cost = normalize_alert_evidence(evaluate_budget_alert(None, rule_id="budget-over"))
        self.assertEqual((missing_cost.status, missing_cost.is_actionable), (ThresholdStatus.UNAVAILABLE, False))
        self.assertIn("procurement_cost", missing_cost.missing_context)
        self._assert_json_safe(missing_cost)

    def test_data_quality_stale_missing_timedelta_microseconds_and_no_observation(self):
        fx_rule = DataQualityRule(
            DataCondition.STALE, DataKind.FX, "vietcombank",
            currency_code="USD", rate_type="sell", threshold=timedelta(hours=9), rule_id="fx-stale", rule_version="v1",
        )
        fx_res = DataQualityResult(
            rule=fx_rule,
            evaluated_at=AT,
            status=ThresholdStatus.MET,
            reason_code="stale",
            age_unit="elapsed_duration",
            age=timedelta(hours=9, microseconds=1),
            evidence=DataQualityEvidence(52, 1, AT - timedelta(hours=9, microseconds=1), AT - timedelta(hours=8), "https://vcb.vn/xml", 4, 4, "f" * 64),
            latest_run=LatestCollectionRun(4, "succeeded", AT - timedelta(hours=8, minutes=1), AT - timedelta(hours=8)),
        )
        fx_ev = normalize_alert_evidence(fx_res)
        self.assertEqual((fx_ev.alert_type, fx_ev.status, fx_ev.is_actionable), (AlertType.DATA_QUALITY_STALE, ThresholdStatus.MET, True))
        self.assertEqual((fx_ev.metric.observed_value, fx_ev.metric.threshold_value, fx_ev.metric.delta, fx_ev.metric.unit), ("32400.000001", "32400.000000", "0.000001", "seconds"))
        self.assertIsNotNone(fx_ev.latest_run)
        self._assert_json_safe(fx_ev)

        missing_rule = DataQualityRule(
            DataCondition.MISSING, DataKind.PRICE, "ico", series_code="robustas",
            expected_at=AT - timedelta(minutes=10), rule_id="ico-missing", rule_version="v1",
        )
        missing_res = DataQualityResult(
            rule=missing_rule,
            evaluated_at=AT,
            status=ThresholdStatus.MET,
            reason_code="no_observation",
            age_unit="calendar_days",
            latest_run=LatestCollectionRun(8, "failed", AT - timedelta(minutes=5), None),
            availability_reason="no_observation",
        )
        missing_ev = normalize_alert_evidence(missing_res)
        self.assertEqual((missing_ev.alert_type, missing_ev.status, missing_ev.records), (AlertType.DATA_QUALITY_MISSING, ThresholdStatus.MET, ()))
        self.assertIn("observation", missing_ev.missing_context)
        _, decoded = self._assert_json_safe(missing_ev)
        self.assertEqual(decoded["latest_run"]["run_id"], 8)
        self.assertIsNone(decoded["latest_run"]["collected_at"])

    def test_data_quality_news_without_revision_or_run_id(self):
        news_stale_rule = DataQualityRule(
            DataCondition.STALE,
            DataKind.NEWS,
            "giacaphe",
            threshold=timedelta(hours=12),
            rule_id="news-stale",
            rule_version="v1",
        )
        news_stale_res = DataQualityResult(
            rule=news_stale_rule,
            evaluated_at=AT,
            status=ThresholdStatus.MET,
            reason_code="stale",
            age_unit="elapsed_duration",
            age=timedelta(hours=18),
            evidence=DataQualityEvidence(
                observation_id=42,
                revision=None,
                effective_at=AT - timedelta(hours=18),
                collected_at=AT - timedelta(hours=17),
                source_url="https://giacaphe.com/tin-tuc/bai-42/?token=secret-demo",
                run_id=None,
                raw_document_id=None,
                content_hash="a" * 64,
            ),
        )
        stale_ev = normalize_alert_evidence(news_stale_res)
        self.assertEqual(
            (stale_ev.alert_type, stale_ev.status, stale_ev.target.stream_kind),
            (AlertType.DATA_QUALITY_STALE, ThresholdStatus.MET, "news"),
        )
        self.assertIsNone(stale_ev.records[0].revision)
        self.assertIsNone(stale_ev.records[0].run_id)
        _, decoded_stale = self._assert_json_safe(stale_ev)
        self.assertEqual(decoded_stale["target"]["stream_kind"], "news")

        expected_at = AT - timedelta(minutes=30)
        news_missing_rule = DataQualityRule(
            DataCondition.MISSING,
            DataKind.NEWS,
            "giacaphe",
            expected_at=expected_at,
            rule_id="news-missing",
            rule_version="v1",
        )
        news_missing_res = DataQualityResult(
            rule=news_missing_rule,
            evaluated_at=AT,
            status=ThresholdStatus.MET,
            reason_code="no_observation",
            age_unit="elapsed_duration",
            availability_reason="no_observation",
        )
        missing_ev = normalize_alert_evidence(news_missing_res)
        self.assertEqual(missing_ev.alert_type, AlertType.DATA_QUALITY_MISSING)
        self.assertEqual(dict(missing_ev.metric.details)["expected_at"], expected_at.isoformat())
        self._assert_json_safe(missing_ev)

    def test_deep_immutability_and_independent_to_dict(self):
        rule = PriceChangeRule("chg-abs", 5, PriceChangeMetric.ABSOLUTE, Decimal("3"), "gte", "USD", "usd_cent_per_lb", "indicator", "v1")
        ev = normalize_alert_evidence(evaluate_price_change(rule, self.current, self.previous, evaluated_at=AT))
        with self.assertRaises(FrozenInstanceError):
            ev.reason_code = "tampered"
        with self.assertRaises(FrozenInstanceError):
            ev.metric.observed_value = "999"
        with self.assertRaises(FrozenInstanceError):
            ev.records[0].value = "999"

        first = ev.to_dict()
        first["target"]["series_id"] = 999
        first["metric"]["details"]["period_days"] = 99
        first["records"][0]["value"] = "0"
        first["missing_context"].append("fake")

        second = ev.to_dict()
        self.assertEqual(second["target"]["series_id"], 5)
        self.assertEqual(second["metric"]["details"]["period_days"], 1)
        self.assertEqual(second["records"][0]["value"], "140.2700")
        self.assertEqual(second["missing_context"], [])

    def test_rejects_context_conflicts_invalid_inputs_and_non_finite_decimals(self):
        rule = PriceThresholdRule("th-140", 5, Decimal("140"), "gte", "USD", "usd_cent_per_lb", "indicator", "v1")
        price_res = evaluate_price_threshold(rule, self.current, evaluated_at=AT)

        for bad_ctx, expected_code in (
            (AlertContext(plan_id=1), "context_conflict"),
            (AlertContext(rule_id="other"), "context_conflict"),
            (AlertContext(rule_version="v9"), "context_conflict"),
            (AlertContext(evaluated_at=AT + timedelta(seconds=1)), "context_conflict"),
            (AlertContext(evaluated_at=AT.replace(tzinfo=None)), "invalid_evaluation_time"),
            (AlertContext(plan_id=0), "invalid_context"),
            (AlertContext(scenario_revision=True), "invalid_context"),
            (AlertContext(rule_id="   "), "invalid_context"),
        ):
            with self.subTest(expected_code=expected_code, bad_ctx=bad_ctx):
                with self.assertRaises(AlertNormalizationError) as ctx_err:
                    normalize_alert_evidence(price_res, context=bad_ctx)
                self.assertEqual(ctx_err.exception.code, expected_code)

        tampered = replace(price_res, delta=Decimal("Infinity"))
        with self.assertRaises(AlertNormalizationError) as num_err:
            normalize_alert_evidence(tampered)
        self.assertEqual(num_err.exception.code, "non_finite_value")

        with self.assertRaises(AlertNormalizationError) as type_err:
            normalize_alert_evidence({"status": "met"})
        self.assertEqual(type_err.exception.code, "unsupported_alert_result")


class AlertEvidenceZeroQueryTests(TestCase):
    def test_normalization_executes_zero_database_queries(self):
        source = Source(pk=1, code="ico", name="ICO")
        run = CollectionRun(
            pk=3, source=source, source_url="https://icocoffee.org/cip.pdf",
            status=CollectionRun.Status.SUCCEEDED, started_at=AT - timedelta(minutes=2),
            finished_at=AT - timedelta(minutes=1), collected_at=AT - timedelta(minutes=1),
        )
        series = PriceSeries(
            pk=5, source=source, code="robustas", commodity="robusta", market="global",
            currency="USD", unit="usd_cent_per_lb", price_type="indicator",
        )
        prev_obs = PriceObservation(pk=200, series=series, run=run, effective_date=DAY_PREV, revision=1, value=Decimal("136.2900"))
        curr_obs = PriceObservation(pk=205, series=series, run=run, effective_date=DAY_CURR, revision=1, value=Decimal("140.2700"))
        rule = PriceChangeRule("chg", 5, PriceChangeMetric.ABSOLUTE, Decimal("3"), "gte", "USD", "usd_cent_per_lb", "indicator", "v1")
        result = evaluate_price_change(rule, curr_obs, prev_obs, evaluated_at=AT)

        with self.assertNumQueries(0):
            evidence = normalize_alert_evidence(result)
            payload = evidence.to_dict()
        self.assertEqual(payload["metric"]["observed_value"], "3.9800")
