import json
import re
from dataclasses import FrozenInstanceError, replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.test import SimpleTestCase, TestCase

from cafeflow.alert_dedup import DEDUP_KEY_VERSION, AlertDedupResult, build_alert_dedup_key
from cafeflow.alert_records import (
    EVIDENCE_SCHEMA_VERSION,
    AlertContext,
    AlertLatestRun,
    AlertMetric,
    AlertSourceRecord,
    AlertTarget,
    AlertType,
    NormalizedAlertEvidence,
    normalize_alert_evidence,
)
from cafeflow.budget_alerts import evaluate_budget_alert
from cafeflow.data_quality_alerts import (
    DataCondition,
    DataKind,
    DataQualityEvidence,
    DataQualityResult,
    DataQualityRule,
)
from cafeflow.price_alerts import PriceThresholdRule, ThresholdStatus, evaluate_price_threshold
from cafeflow.procurement_cost import calculate_procurement_cost
from cafeflow.procurement_inputs import (
    CollectionTrace,
    Freshness,
    FxInput,
    PriceInput,
    ProcurementInputs,
    SelectionMode,
)
from market.models import CollectionRun, PriceObservation, PriceSeries, Source

_SHA256_HEX_RE = re.compile(r"^[0-9a-f]{64}$")
_AT = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)
_VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


def _source_record(
    *,
    role: str = "current",
    observation_id: int | None = 205,
    revision: int | None = 1,
    effective_at: str | None = "2026-11-26",
    source_url: str | None = "https://example.org/public-source",
    run_id: int | None = 3,
    unit: str | None = "usd_cent_per_lb",
    value: str | None = "140.2700",
) -> AlertSourceRecord:
    return AlertSourceRecord(
        role=role,
        observation_id=observation_id,
        revision=revision,
        value=value,
        unit=unit,
        effective_at=effective_at,
        collected_at="2026-11-26T12:00:00+00:00",
        source_code="ico",
        source_name="ICO",
        source_url=source_url,
        run_id=run_id,
        raw_document_id=10,
        content_hash="c" * 64,
    )


def _make_threshold_evidence(
    *,
    status: ThresholdStatus = ThresholdStatus.MET,
    rule_id: str | None = "ico-robustas-gte-140",
    rule_version: str | None = "v1",
    series_id: int | None = 5,
    observation_id: int | None = 205,
    revision: int | None = 1,
    evaluated_at: str | None = "2026-12-01T10:00:00+00:00",
    source_url: str | None = "https://example.org/ico.pdf",
) -> NormalizedAlertEvidence:
    return NormalizedAlertEvidence(
        schema_version=EVIDENCE_SCHEMA_VERSION,
        alert_type=AlertType.MARKET_PRICE_THRESHOLD,
        rule_id=rule_id,
        rule_version=rule_version,
        status=status,
        reason_code="condition_met" if status == ThresholdStatus.MET else "condition_not_met",
        is_actionable=status == ThresholdStatus.MET,
        evaluated_at=evaluated_at,
        target=AlertTarget(target_type="price_series", series_id=series_id, series_code="robustas"),
        metric=AlertMetric(
            observed_value="140.2700",
            threshold_value="140.0000",
            operator="gte",
            unit="usd_cent_per_lb",
            delta="0.2700",
        ),
        records=(
            _source_record(
                role="current",
                observation_id=observation_id,
                revision=revision,
                source_url=source_url,
            ),
        ),
    )


def _make_budget_inputs(
    *,
    quantity_kg: Decimal,
    budget_vnd: Decimal,
    scenario_id: str | int,
    scenario_revision: int,
) -> tuple[NormalizedAlertEvidence, AlertDedupResult]:
    """Build clearly labeled test-fixture budget evidence using shared price/FX observations."""
    cost = calculate_procurement_cost(
        quantity_kg=quantity_kg,
        budget_vnd=budget_vnd,
        reference_price_vnd_per_kg=Decimal("80495.801"),
    )
    inputs = ProcurementInputs(
        reference_at=_AT,
        reference_date=_AT.date(),
        fx_reference_at=_AT,
        price=PriceInput(
            price_observation_id=205,
            price_series_id=5,
            series_code="robustas",
            series_name="ICO Robustas",
            commodity="coffee",
            market="global",
            contract_code="",
            currency="USD",
            unit="usd_cent_per_lb",
            price_type="indicator",
            value=Decimal("140.2700"),
            effective_date=date(2026, 11, 26),
            revision=1,
            trace=CollectionTrace(
                source_code="ico",
                source_name="ICO",
                source_url="https://example.org/ico.pdf",
                run_id=3,
                run_started_at=_AT - timedelta(days=1),
                collected_at=_AT - timedelta(days=1),
                raw_document_id=3,
                content_hash="d" * 64,
            ),
        ),
        fx=FxInput(
            fx_observation_id=52,
            currency_code="USD",
            rate_type="sell",
            value=Decimal("26030"),
            effective_at=_AT - timedelta(hours=12),
            revision=1,
            trace=CollectionTrace(
                source_code="vcb",
                source_name="Vietcombank",
                source_url="https://example.org/vcb.xml",
                run_id=4,
                run_started_at=_AT - timedelta(hours=12),
                collected_at=_AT - timedelta(hours=12),
                raw_document_id=4,
                content_hash="e" * 64,
            ),
        ),
        price_freshness=Freshness(age=5, threshold=None, status="threshold_unconfigured"),
        fx_freshness=Freshness(age=timedelta(hours=12), threshold=None, status="threshold_unconfigured"),
        cost=cost,
        selection_mode=SelectionMode.CURRENT_PLANNING,
        fx_age_at_reference=timedelta(hours=12),
        fx_effective_date=date(2026, 11, 30),
        fx_price_date_delta_days=4,
    )
    budget_res = evaluate_budget_alert(inputs, rule_id="test-fixture-budget-rule", rule_version="v1")
    evidence = normalize_alert_evidence(
        budget_res,
        context=AlertContext(
            evaluated_at=_AT,
            plan_id=10,
            scenario_id=scenario_id,
            scenario_revision=scenario_revision,
        ),
    )
    return evidence, build_alert_dedup_key(evidence)


class AlertDedupTests(SimpleTestCase):
    def test_all_six_alert_types_generate_valid_deterministic_sha256_keys(self):
        curr = _source_record(role="current", observation_id=205, revision=1, effective_at="2026-11-26")
        prev = _source_record(role="previous", observation_id=200, revision=1, effective_at="2026-11-25")

        threshold_ev = _make_threshold_evidence()
        crossing_ev = NormalizedAlertEvidence(
            schema_version=EVIDENCE_SCHEMA_VERSION,
            alert_type=AlertType.MARKET_PRICE_THRESHOLD_CROSSING,
            rule_id="ico-cross-140",
            rule_version="v1",
            status=ThresholdStatus.MET,
            reason_code="threshold_crossed",
            is_actionable=True,
            evaluated_at=_AT.isoformat(),
            target=AlertTarget(target_type="price_series", series_id=5),
            metric=AlertMetric(observed_value="140.2700", threshold_value="140.0000", unit="usd_cent_per_lb"),
            records=(curr, prev),
        )
        change_ev = NormalizedAlertEvidence(
            schema_version=EVIDENCE_SCHEMA_VERSION,
            alert_type=AlertType.MARKET_PRICE_CHANGE,
            rule_id="ico-change-2pct",
            rule_version="v1",
            status=ThresholdStatus.MET,
            reason_code="condition_met",
            is_actionable=True,
            evaluated_at=_AT.isoformat(),
            target=AlertTarget(target_type="price_series", series_id=5),
            metric=AlertMetric(
                observed_value="2.9202",
                threshold_value="2",
                unit="percent",
                details=(("change_metric", "percentage"), ("period_days", 1)),
            ),
            records=(curr, prev),
        )
        budget_ev, budget_dedup = _make_budget_inputs(
            quantity_kg=Decimal("1000"),
            budget_vnd=Decimal("80000000"),
            scenario_id="scen-a",
            scenario_revision=1,
        )
        stale_ev = NormalizedAlertEvidence(
            schema_version=EVIDENCE_SCHEMA_VERSION,
            alert_type=AlertType.DATA_QUALITY_STALE,
            rule_id="ico-stale-2d",
            rule_version="v1",
            status=ThresholdStatus.MET,
            reason_code="stale",
            is_actionable=True,
            evaluated_at=_AT.isoformat(),
            target=AlertTarget(
                target_type="data_stream",
                source_code="ico",
                stream_kind="price",
                series_code="robustas",
            ),
            metric=AlertMetric(observed_value="5", threshold_value="2", unit="calendar_days"),
            records=(curr,),
        )
        missing_ev = NormalizedAlertEvidence(
            schema_version=EVIDENCE_SCHEMA_VERSION,
            alert_type=AlertType.DATA_QUALITY_MISSING,
            rule_id="fx-missing",
            rule_version="v1",
            status=ThresholdStatus.MET,
            reason_code="no_observation",
            is_actionable=True,
            evaluated_at=_AT.isoformat(),
            target=AlertTarget(
                target_type="data_stream",
                source_code="vietcombank",
                stream_kind="fx",
                currency_code="USD",
                rate_type="sell",
            ),
            metric=AlertMetric(
                unit="seconds",
                details=(("condition", "missing"), ("expected_at", "2026-12-01T08:00:00+07:00")),
            ),
        )

        results = [build_alert_dedup_key(ev) for ev in (threshold_ev, crossing_ev, change_ev, stale_ev, missing_ev)]
        results.append(budget_dedup)
        self.assertEqual(len({res.dedup_key for res in results}), 6)
        for ev, res in zip((threshold_ev, crossing_ev, change_ev, stale_ev, missing_ev, budget_ev), results):
            self.assertEqual(res.reason_code, "dedup_key_generated")
            self.assertEqual(res.dedup_version, DEDUP_KEY_VERSION)
            self.assertIsNotNone(res.dedup_key)
            self.assertRegex(res.dedup_key, _SHA256_HEX_RE)
            self.assertEqual(res, build_alert_dedup_key(ev))
            parsed_canonical = json.loads(res.canonical_payload)
            self.assertEqual(
                res.canonical_payload,
                json.dumps(parsed_canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=False),
            )

    def test_invariance_to_evaluated_at_and_source_url_tokens_and_sensitivity_to_identity(self):
        base = _make_threshold_evidence(
            evaluated_at="2026-12-01T08:00:00+00:00",
            source_url="https://example.org/feed?token=abc",
        )
        later_same_obs = _make_threshold_evidence(
            evaluated_at="2026-12-05T15:30:00+07:00",
            source_url="https://user:pass@private.example.org/feed?token=xyz",
        )
        res_base = build_alert_dedup_key(base)
        res_later = build_alert_dedup_key(later_same_obs)
        self.assertEqual(res_base.dedup_key, res_later.dedup_key)
        self.assertNotIn("token", res_base.canonical_payload)
        self.assertNotIn("private.example.org", res_base.canonical_payload)

        diff_rule_id = build_alert_dedup_key(_make_threshold_evidence(rule_id="other-rule"))
        diff_rule_ver = build_alert_dedup_key(_make_threshold_evidence(rule_version="v2"))
        diff_obs = build_alert_dedup_key(_make_threshold_evidence(observation_id=206))
        diff_rev = build_alert_dedup_key(_make_threshold_evidence(revision=2))
        keys = {
            res_base.dedup_key,
            diff_rule_id.dedup_key,
            diff_rule_ver.dedup_key,
            diff_obs.dedup_key,
            diff_rev.dedup_key,
        }
        self.assertEqual(len(keys), 5)

    def test_crossing_vs_threshold_vs_price_change_pair_order_and_metric_distinction(self):
        curr = _source_record(role="current", observation_id=205, revision=1, effective_at="2026-11-26")
        prev = _source_record(role="previous", observation_id=200, revision=1, effective_at="2026-11-25")

        crossing = NormalizedAlertEvidence(
            schema_version=EVIDENCE_SCHEMA_VERSION,
            alert_type=AlertType.MARKET_PRICE_THRESHOLD_CROSSING,
            rule_id="shared-rule",
            rule_version="v1",
            status=ThresholdStatus.MET,
            reason_code="threshold_crossed",
            is_actionable=True,
            evaluated_at=_AT.isoformat(),
            target=AlertTarget(target_type="price_series", series_id=5),
            metric=AlertMetric(),
            records=(curr, prev),
        )
        change_pct = NormalizedAlertEvidence(
            schema_version=EVIDENCE_SCHEMA_VERSION,
            alert_type=AlertType.MARKET_PRICE_CHANGE,
            rule_id="shared-rule",
            rule_version="v1",
            status=ThresholdStatus.MET,
            reason_code="condition_met",
            is_actionable=True,
            evaluated_at=_AT.isoformat(),
            target=AlertTarget(target_type="price_series", series_id=5),
            metric=AlertMetric(details=(("change_metric", "percentage"),)),
            records=(curr, prev),
        )
        change_abs = replace(
            change_pct,
            metric=AlertMetric(details=(("change_metric", "absolute"),)),
        )
        # Same pair & rule_id/version but distinct alert_type or change_metric -> distinct keys
        k_cross = build_alert_dedup_key(crossing).dedup_key
        k_pct = build_alert_dedup_key(change_pct).dedup_key
        k_abs = build_alert_dedup_key(change_abs).dedup_key
        self.assertEqual(len({k_cross, k_pct, k_abs}), 3)

        # Swapping previous/current order without fixing dates -> rejected as invalid_observation_order
        bad_order = replace(
            crossing,
            records=(
                replace(curr, observation_id=200, effective_at="2026-11-25"),
                replace(prev, observation_id=205, effective_at="2026-11-26"),
            ),
        )
        res_bad_order = build_alert_dedup_key(bad_order)
        self.assertIsNone(res_bad_order.dedup_key)
        self.assertEqual(res_bad_order.reason_code, "invalid_observation_order")

    def test_budget_snapshots_distinguish_different_quantities_or_budgets_on_same_observations(self):
        # Test fixtures only: identical price_obs=205, fx_obs=52, selection_mode=current_planning
        _, dedup_scen_1 = _make_budget_inputs(
            quantity_kg=Decimal("1000"),
            budget_vnd=Decimal("80000000"),
            scenario_id=101,
            scenario_revision=1,
        )
        _, dedup_scen_2 = _make_budget_inputs(
            quantity_kg=Decimal("1200"),
            budget_vnd=Decimal("90000000"),
            scenario_id=102,
            scenario_revision=1,
        )
        _, dedup_scen_1_rev2 = _make_budget_inputs(
            quantity_kg=Decimal("1100"),
            budget_vnd=Decimal("80000000"),
            scenario_id=101,
            scenario_revision=2,
        )
        self.assertEqual(len({dedup_scen_1.dedup_key, dedup_scen_2.dedup_key, dedup_scen_1_rev2.dedup_key}), 3)

    def test_data_quality_news_without_revision_and_missing_period_normalization(self):
        news_stale_res = DataQualityResult(
            rule=DataQualityRule(
                DataCondition.STALE,
                DataKind.NEWS,
                "giacaphe",
                threshold=timedelta(hours=12),
                rule_id="news-stale",
                rule_version="v1",
            ),
            evaluated_at=_AT,
            status=ThresholdStatus.MET,
            reason_code="stale",
            age_unit="elapsed_duration",
            age=timedelta(hours=18),
            evidence=DataQualityEvidence(
                observation_id=42,
                revision=None,
                effective_at=_AT - timedelta(hours=18),
                collected_at=_AT - timedelta(hours=17),
                source_url="https://giacaphe.com/tin-tuc/42/?auth=secret",
                run_id=None,
                raw_document_id=None,
                content_hash="f" * 64,
            ),
        )
        ev_news_1 = normalize_alert_evidence(news_stale_res)
        ev_news_2 = normalize_alert_evidence(
            replace(
                news_stale_res,
                evaluated_at=_AT + timedelta(hours=6),
                age=timedelta(hours=24),
            )
        )
        res_news_1 = build_alert_dedup_key(ev_news_1)
        res_news_2 = build_alert_dedup_key(ev_news_2)
        self.assertEqual(res_news_1.reason_code, "dedup_key_generated")
        self.assertEqual(res_news_1.dedup_key, res_news_2.dedup_key)

        # Missing rule: same instant in +07:00 and UTC produce identical dedup key; different instant differs
        missing_utc = normalize_alert_evidence(
            DataQualityResult(
                rule=DataQualityRule(
                    DataCondition.MISSING,
                    DataKind.NEWS,
                    "giacaphe",
                    expected_at=datetime(2026, 12, 1, 1, 0, tzinfo=UTC),
                    rule_id="news-missing",
                    rule_version="v1",
                ),
                evaluated_at=_AT,
                status=ThresholdStatus.MET,
                reason_code="no_observation",
                age_unit="elapsed_duration",
                availability_reason="no_observation",
            )
        )
        missing_vn = normalize_alert_evidence(
            DataQualityResult(
                rule=DataQualityRule(
                    DataCondition.MISSING,
                    DataKind.NEWS,
                    "giacaphe",
                    expected_at=datetime(2026, 12, 1, 8, 0, tzinfo=_VN_TZ),
                    rule_id="news-missing",
                    rule_version="v1",
                ),
                evaluated_at=_AT + timedelta(hours=2),
                status=ThresholdStatus.MET,
                reason_code="no_observation",
                age_unit="elapsed_duration",
                availability_reason="no_observation",
            )
        )
        missing_other = normalize_alert_evidence(
            DataQualityResult(
                rule=DataQualityRule(
                    DataCondition.MISSING,
                    DataKind.NEWS,
                    "giacaphe",
                    expected_at=datetime(2026, 12, 1, 9, 0, tzinfo=_VN_TZ),
                    rule_id="news-missing",
                    rule_version="v1",
                ),
                evaluated_at=_AT + timedelta(hours=2),
                status=ThresholdStatus.MET,
                reason_code="no_observation",
                age_unit="elapsed_duration",
                availability_reason="no_observation",
            )
        )
        self.assertEqual(build_alert_dedup_key(missing_utc).dedup_key, build_alert_dedup_key(missing_vn).dedup_key)
        self.assertNotEqual(build_alert_dedup_key(missing_utc).dedup_key, build_alert_dedup_key(missing_other).dedup_key)

    def test_rejects_non_met_missing_context_unversioned_and_type_collisions(self):
        for status in (ThresholdStatus.NOT_MET, ThresholdStatus.UNAVAILABLE):
            res = build_alert_dedup_key(_make_threshold_evidence(status=status))
            self.assertIsNone(res.dedup_key)
            self.assertEqual(res.reason_code, "not_actionable")

        self.assertEqual(build_alert_dedup_key(_make_threshold_evidence(rule_id=None)).reason_code, "missing_rule_id")
        self.assertEqual(build_alert_dedup_key(_make_threshold_evidence(rule_id="  ")).reason_code, "missing_rule_id")
        self.assertEqual(build_alert_dedup_key(_make_threshold_evidence(rule_version=None)).reason_code, "missing_rule_version")
        self.assertEqual(build_alert_dedup_key(_make_threshold_evidence(rule_version="unversioned")).reason_code, "missing_rule_version")

        # Missing snapshot / plan / stream / expected_at
        budget_ev, _ = _make_budget_inputs(
            quantity_kg=Decimal("1000"),
            budget_vnd=Decimal("80000000"),
            scenario_id=101,
            scenario_revision=1,
        )
        no_plan = replace(budget_ev, target=replace(budget_ev.target, plan_id=None))
        no_scen = replace(budget_ev, target=replace(budget_ev.target, scenario_id=None))
        self.assertEqual(build_alert_dedup_key(no_plan).reason_code, "missing_plan_id")
        self.assertEqual(build_alert_dedup_key(no_scen).reason_code, "missing_snapshot_identity")

        # int 42 vs str "42" in budget plan_id must NOT collide; bool & <= 0 rejected
        budget_int_42 = build_alert_dedup_key(
            replace(budget_ev, target=replace(budget_ev.target, plan_id=42))
        )
        budget_str_42 = build_alert_dedup_key(
            replace(budget_ev, target=replace(budget_ev.target, plan_id="42"))
        )
        self.assertNotEqual(budget_int_42.dedup_key, budget_str_42.dedup_key)

        for bad_id in (True, False, 0, -5):
            bad_series = build_alert_dedup_key(_make_threshold_evidence(series_id=bad_id))
            self.assertEqual(bad_series.reason_code, "invalid_identifier", repr(bad_id))
            bad_plan = build_alert_dedup_key(
                replace(budget_ev, target=replace(budget_ev.target, plan_id=bad_id))
            )
            self.assertEqual(bad_plan.reason_code, "invalid_identifier", repr(bad_id))

        missing_stream_ev = NormalizedAlertEvidence(
            schema_version=EVIDENCE_SCHEMA_VERSION,
            alert_type=AlertType.DATA_QUALITY_MISSING,
            rule_id="r1",
            rule_version="v1",
            status=ThresholdStatus.MET,
            reason_code="no_observation",
            is_actionable=True,
            evaluated_at=_AT.isoformat(),
            target=AlertTarget(target_type="data_stream", source_code="ico", stream_kind="price"),
            metric=AlertMetric(details=(("expected_at", "2026-12-01T08:00:00+07:00"),)),
        )
        self.assertEqual(build_alert_dedup_key(missing_stream_ev).reason_code, "missing_stream")

        missing_expected_ev = replace(
            missing_stream_ev,
            target=AlertTarget(target_type="data_stream", source_code="ico", stream_kind="price", series_code="robustas"),
            metric=AlertMetric(details=(("expected_at", None),)),
        )
        self.assertEqual(build_alert_dedup_key(missing_expected_ev).reason_code, "missing_expected_period")

    def test_immutability_json_safe_and_input_untouched(self):
        evidence = _make_threshold_evidence()
        before = json.dumps(evidence.to_dict(), sort_keys=True)
        result = build_alert_dedup_key(evidence)
        with self.assertRaises(FrozenInstanceError):
            result.dedup_key = "tampered"  # type: ignore[misc]
        serialized = json.dumps(result.to_dict(), sort_keys=True, allow_nan=False)
        self.assertIn(result.dedup_key, serialized)
        self.assertEqual(json.dumps(evidence.to_dict(), sort_keys=True), before)


class AlertDedupZeroDbQueryTests(TestCase):
    def test_dedup_executes_zero_queries_and_matches_across_evaluated_times(self):
        t_eval_1 = datetime(2026, 6, 15, 10, 0, tzinfo=UTC)
        t_eval_2 = datetime(2026, 6, 16, 10, 0, tzinfo=UTC)
        source = Source.objects.create(code="TEST_DEDUP_SRC", name="Test Source")
        run = CollectionRun.objects.create(
            source=source,
            source_url="https://example.com/ico",
            status=CollectionRun.Status.SUCCEEDED,
        )
        CollectionRun.objects.filter(pk=run.pk).update(
            started_at=t_eval_1 - timedelta(minutes=10),
            finished_at=t_eval_1 - timedelta(minutes=5),
            collected_at=t_eval_1 - timedelta(minutes=5),
        )
        run.refresh_from_db()
        series = PriceSeries.objects.create(
            source=source,
            code="TEST_DEDUP_SERIES",
            commodity="coffee",
            market="global",
            currency="USD",
            unit="usd_cent_per_lb",
            price_type="indicator",
        )
        obs = PriceObservation.objects.create(
            series=series,
            run=run,
            effective_date=date(2026, 6, 15),
            value=Decimal("140.2700"),
            revision=1,
        )
        rule = PriceThresholdRule(
            rule_id="test-fixture-dedup-rule",
            series_id=series.pk,
            threshold=Decimal("140.0000"),
            operator="gte",
            currency="USD",
            unit="usd_cent_per_lb",
            price_type="indicator",
            rule_version="v1",
        )
        ev1 = normalize_alert_evidence(evaluate_price_threshold(rule, obs, evaluated_at=t_eval_1))
        ev2 = normalize_alert_evidence(evaluate_price_threshold(rule, obs, evaluated_at=t_eval_2))

        with self.assertNumQueries(0):
            res1 = build_alert_dedup_key(ev1)
            res2 = build_alert_dedup_key(ev2)

        self.assertEqual(res1.reason_code, "dedup_key_generated")
        self.assertEqual(res1.dedup_key, res2.dedup_key)
