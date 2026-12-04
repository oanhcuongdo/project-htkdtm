import json
from dataclasses import FrozenInstanceError
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, localcontext

from django.test import SimpleTestCase, TestCase

from cafeflow.alert_priority import (
    AlertPriority,
    AlertPriorityResult,
    AlertTypePriorityRule,
    PriorityEscalationRule,
    PriorityMetricField,
    PriorityPolicy,
    resolve_alert_priority,
)
from cafeflow.alert_records import (
    EVIDENCE_SCHEMA_VERSION,
    AlertMetric,
    AlertSourceRecord,
    AlertTarget,
    AlertType,
    NormalizedAlertEvidence,
    normalize_alert_evidence,
)
from cafeflow.price_alerts import PriceThresholdRule, ThresholdStatus, evaluate_price_threshold
from market.models import CollectionRun, PriceObservation, PriceSeries, Source


def _build_test_fixture_policy() -> PriorityPolicy:
    """Test-fixture PriorityPolicy only; thresholds here are NOT production policy values."""
    return PriorityPolicy(
        policy_version="test-fixture-v1",
        rules=(
            AlertTypePriorityRule(
                alert_type=AlertType.MARKET_PRICE_THRESHOLD,
                base_priority=AlertPriority.LOW,
                escalations=(
                    PriorityEscalationRule(
                        metric_field=PriorityMetricField.DELTA,
                        operator="gte",
                        threshold=Decimal("500.0"),
                        unit="USD/ton",
                        priority=AlertPriority.HIGH,
                    ),
                    PriorityEscalationRule(
                        metric_field=PriorityMetricField.DELTA,
                        operator="gte",
                        threshold=Decimal("100.0"),
                        unit="USD/ton",
                        priority=AlertPriority.MEDIUM,
                    ),
                ),
            ),
            AlertTypePriorityRule(
                alert_type=AlertType.MARKET_PRICE_THRESHOLD_CROSSING,
                base_priority=AlertPriority.MEDIUM,
                escalations=(
                    PriorityEscalationRule(
                        metric_field=PriorityMetricField.OBSERVED_VALUE,
                        operator="gt",
                        threshold=Decimal("6000.0"),
                        unit="USD/ton",
                        priority=AlertPriority.HIGH,
                    ),
                ),
            ),
            AlertTypePriorityRule(
                alert_type=AlertType.MARKET_PRICE_CHANGE,
                base_priority=AlertPriority.LOW,
                escalations=(
                    PriorityEscalationRule(
                        metric_field=PriorityMetricField.PERCENTAGE_CHANGE,
                        operator="gte",
                        threshold=Decimal("10.0"),
                        unit="percent",
                        priority=AlertPriority.HIGH,
                        use_abs=True,
                    ),
                    PriorityEscalationRule(
                        metric_field=PriorityMetricField.ABSOLUTE_CHANGE,
                        operator="gte",
                        threshold=Decimal("250.0"),
                        unit="USD/ton",
                        priority=AlertPriority.MEDIUM,
                        use_abs=True,
                    ),
                ),
            ),
            AlertTypePriorityRule(
                alert_type=AlertType.PROCUREMENT_BUDGET_EXCEEDED,
                base_priority=AlertPriority.MEDIUM,
                escalations=(
                    PriorityEscalationRule(
                        metric_field=PriorityMetricField.BUDGET_DELTA_PCT,
                        operator="gte",
                        threshold=Decimal("15.0"),
                        unit="percent",
                        priority=AlertPriority.HIGH,
                    ),
                ),
            ),
            AlertTypePriorityRule(
                alert_type=AlertType.DATA_QUALITY_STALE,
                base_priority=AlertPriority.LOW,
                escalations=(
                    PriorityEscalationRule(
                        metric_field=PriorityMetricField.OBSERVED_VALUE,
                        operator="gte",
                        threshold=Decimal("7"),
                        unit="calendar_days",
                        priority=AlertPriority.HIGH,
                    ),
                    PriorityEscalationRule(
                        metric_field=PriorityMetricField.OBSERVED_VALUE,
                        operator="gte",
                        threshold=Decimal("3"),
                        unit="calendar_days",
                        priority=AlertPriority.MEDIUM,
                    ),
                ),
            ),
            AlertTypePriorityRule(
                alert_type=AlertType.DATA_QUALITY_MISSING,
                base_priority=AlertPriority.MEDIUM,
                escalations=(
                    PriorityEscalationRule(
                        metric_field=PriorityMetricField.DELTA,
                        operator="gte",
                        threshold=Decimal("3"),
                        unit="calendar_days",
                        priority=AlertPriority.HIGH,
                    ),
                ),
            ),
        ),
    )


def _make_evidence(
    *,
    alert_type: AlertType = AlertType.MARKET_PRICE_THRESHOLD,
    status: ThresholdStatus = ThresholdStatus.MET,
    observed_value: str | None = "5200.0",
    threshold_value: str | None = "5000.0",
    unit: str | None = "USD/ton",
    delta: str | None = "200.0",
    details: tuple[tuple[str, str | int | bool | None], ...] = (),
    records: tuple[AlertSourceRecord, ...] = (),
) -> NormalizedAlertEvidence:
    return NormalizedAlertEvidence(
        schema_version=EVIDENCE_SCHEMA_VERSION,
        alert_type=alert_type,
        rule_id="rule-test-fixture",
        rule_version="1.0",
        status=status,
        reason_code="threshold_met" if status == ThresholdStatus.MET else "threshold_not_met",
        is_actionable=status == ThresholdStatus.MET,
        evaluated_at="2026-06-15T10:00:00+00:00",
        target=AlertTarget(target_type="price_series", series_id=101, series_code="TEST_SERIES"),
        metric=AlertMetric(
            observed_value=observed_value,
            threshold_value=threshold_value,
            operator="gte",
            unit=unit,
            delta=delta,
            details=details,
        ),
        records=records,
    )


class AlertPriorityTests(SimpleTestCase):
    def test_alert_priority_enum_has_exactly_three_levels(self):
        self.assertEqual(
            [level.value for level in AlertPriority],
            ["low", "medium", "high"],
        )

    def test_all_six_alert_types_resolve_low_medium_high_with_fixture_policy(self):
        policy = _build_test_fixture_policy()

        # 1. MARKET_PRICE_THRESHOLD -> LOW (base) / MEDIUM / HIGH
        res_low = resolve_alert_priority(
            _make_evidence(alert_type=AlertType.MARKET_PRICE_THRESHOLD, delta="50.0"),
            policy,
        )
        self.assertEqual(res_low.priority, AlertPriority.LOW)
        self.assertEqual(res_low.reason_code, "base_priority_applied")

        res_med = resolve_alert_priority(
            _make_evidence(alert_type=AlertType.MARKET_PRICE_THRESHOLD, delta="150.0"),
            policy,
        )
        self.assertEqual(res_med.priority, AlertPriority.MEDIUM)
        self.assertEqual(res_med.reason_code, "escalated_by_policy")

        res_high = resolve_alert_priority(
            _make_evidence(alert_type=AlertType.MARKET_PRICE_THRESHOLD, delta="500.0"),
            policy,
        )
        self.assertEqual(res_high.priority, AlertPriority.HIGH)
        self.assertEqual(res_high.matched_escalation_count, 2)

        # 2. MARKET_PRICE_THRESHOLD_CROSSING -> MEDIUM (base) / HIGH
        crossing_med = resolve_alert_priority(
            _make_evidence(
                alert_type=AlertType.MARKET_PRICE_THRESHOLD_CROSSING,
                observed_value="6000.0",
            ),
            policy,
        )
        self.assertEqual(crossing_med.priority, AlertPriority.MEDIUM)

        crossing_high = resolve_alert_priority(
            _make_evidence(
                alert_type=AlertType.MARKET_PRICE_THRESHOLD_CROSSING,
                observed_value="6000.0001",
            ),
            policy,
        )
        self.assertEqual(crossing_high.priority, AlertPriority.HIGH)

        # 3. MARKET_PRICE_CHANGE -> uses negative change with use_abs=True
        price_record = AlertSourceRecord(
            role="current",
            observation_id=1,
            revision=1,
            value="4500.0",
            unit="USD/ton",
            effective_at="2026-06-15",
            collected_at="2026-06-15T09:00:00+00:00",
            source_code="SRC",
            source_name="Source",
            source_url="https://example.com",
            run_id=10,
            raw_document_id=20,
            content_hash="abc",
        )
        change_high = resolve_alert_priority(
            _make_evidence(
                alert_type=AlertType.MARKET_PRICE_CHANGE,
                observed_value="-12.5",
                threshold_value="5.0",
                unit="percent",
                delta="-7.5",
                details=(
                    ("change_metric", "percentage"),
                    ("period_days", 7),
                    ("absolute_change", "-600.0"),
                    ("percentage_change", "-12.5"),
                    ("percentage_change_display", "-12.50"),
                ),
                records=(price_record,),
            ),
            policy,
        )
        self.assertEqual(change_high.priority, AlertPriority.HIGH)
        self.assertEqual(change_high.evaluated_field, "percentage_change")
        self.assertEqual(change_high.evaluated_value, "12.5")
        self.assertEqual(change_high.evaluated_unit, "percent")

        # 4. PROCUREMENT_BUDGET_EXCEEDED -> BUDGET_DELTA_PCT escalation
        budget_high = resolve_alert_priority(
            _make_evidence(
                alert_type=AlertType.PROCUREMENT_BUDGET_EXCEEDED,
                observed_value="120000000",
                threshold_value="100000000",
                unit="VND",
                delta="20000000",
                details=(
                    ("quantity_kg", "1000"),
                    ("reference_price_vnd_per_kg", "120000"),
                    ("budget_delta_pct", "20.00"),
                    ("over_budget", True),
                ),
            ),
            policy,
        )
        self.assertEqual(budget_high.priority, AlertPriority.HIGH)
        self.assertEqual(budget_high.evaluated_field, "budget_delta_pct")

        # 5. DATA_QUALITY_STALE -> calendar_days
        stale_high = resolve_alert_priority(
            _make_evidence(
                alert_type=AlertType.DATA_QUALITY_STALE,
                observed_value="7",
                threshold_value="2",
                unit="calendar_days",
                delta="5",
            ),
            policy,
        )
        self.assertEqual(stale_high.priority, AlertPriority.HIGH)

        # 6. DATA_QUALITY_MISSING -> base MEDIUM and HIGH on delta >= 3
        missing_high = resolve_alert_priority(
            _make_evidence(
                alert_type=AlertType.DATA_QUALITY_MISSING,
                observed_value="3",
                threshold_value="0",
                unit="calendar_days",
                delta="3",
            ),
            policy,
        )
        self.assertEqual(missing_high.priority, AlertPriority.HIGH)

    def test_not_met_and_unavailable_return_no_priority(self):
        policy = _build_test_fixture_policy()
        for status in (ThresholdStatus.NOT_MET, ThresholdStatus.UNAVAILABLE):
            result = resolve_alert_priority(
                _make_evidence(status=status, delta="9999.0"),
                policy,
            )
            self.assertIsNone(result.priority)
            self.assertEqual(result.reason_code, "not_actionable")
            self.assertEqual(result.policy_version, "test-fixture-v1")

    def test_missing_policy_or_unconfigured_alert_type(self):
        evidence = _make_evidence(alert_type=AlertType.MARKET_PRICE_THRESHOLD)
        res_none = resolve_alert_priority(evidence, None)
        self.assertIsNone(res_none.priority)
        self.assertEqual(res_none.reason_code, "policy_unconfigured")

        partial_policy = PriorityPolicy(
            policy_version="test-fixture-partial",
            rules=(
                AlertTypePriorityRule(
                    alert_type=AlertType.DATA_QUALITY_STALE,
                    base_priority=AlertPriority.LOW,
                ),
            ),
        )
        res_missing_type = resolve_alert_priority(evidence, partial_policy)
        self.assertIsNone(res_missing_type.priority)
        self.assertEqual(res_missing_type.reason_code, "policy_unconfigured")
        self.assertEqual(res_missing_type.policy_version, "test-fixture-partial")

    def test_decimal_boundary_equality_for_all_operators(self):
        evidence = _make_evidence(delta="100.00")
        for operator, expected_escalated in (
            ("gt", False),
            ("gte", True),
            ("lt", False),
            ("lte", True),
        ):
            policy = PriorityPolicy(
                policy_version="test-fixture-boundary",
                rules=(
                    AlertTypePriorityRule(
                        alert_type=AlertType.MARKET_PRICE_THRESHOLD,
                        base_priority=AlertPriority.LOW,
                        escalations=(
                            PriorityEscalationRule(
                                metric_field=PriorityMetricField.DELTA,
                                operator=operator,
                                threshold=Decimal("100.0"),
                                unit="USD/ton",
                                priority=AlertPriority.HIGH,
                            ),
                        ),
                    ),
                ),
            )
            res = resolve_alert_priority(evidence, policy)
            if expected_escalated:
                self.assertEqual(res.priority, AlertPriority.HIGH, operator)
                self.assertEqual(res.reason_code, "escalated_by_policy", operator)
            else:
                self.assertEqual(res.priority, AlertPriority.LOW, operator)
                self.assertEqual(res.reason_code, "base_priority_applied", operator)

    def test_order_independence_and_never_downgrades_below_base_priority(self):
        esc_low = PriorityEscalationRule(
            metric_field=PriorityMetricField.DELTA,
            operator="gte",
            threshold=Decimal("50"),
            unit="USD/ton",
            priority=AlertPriority.LOW,
        )
        esc_med = PriorityEscalationRule(
            metric_field=PriorityMetricField.DELTA,
            operator="gte",
            threshold=Decimal("100"),
            unit="USD/ton",
            priority=AlertPriority.MEDIUM,
        )
        esc_high_a = PriorityEscalationRule(
            metric_field=PriorityMetricField.DELTA,
            operator="gte",
            threshold=Decimal("200"),
            unit="USD/ton",
            priority=AlertPriority.HIGH,
        )
        esc_high_b = PriorityEscalationRule(
            metric_field=PriorityMetricField.OBSERVED_VALUE,
            operator="gte",
            threshold=Decimal("5000"),
            unit="USD/ton",
            priority=AlertPriority.HIGH,
        )
        evidence = _make_evidence(observed_value="5200.0", delta="250.0")

        policy_a = PriorityPolicy(
            policy_version="test-order-a",
            rules=(
                AlertTypePriorityRule(
                    alert_type=AlertType.MARKET_PRICE_THRESHOLD,
                    base_priority=AlertPriority.MEDIUM,
                    escalations=(esc_low, esc_med, esc_high_a, esc_high_b),
                ),
            ),
        )
        policy_b = PriorityPolicy(
            policy_version="test-order-a",
            rules=(
                AlertTypePriorityRule(
                    alert_type=AlertType.MARKET_PRICE_THRESHOLD,
                    base_priority=AlertPriority.MEDIUM,
                    escalations=(esc_high_b, esc_high_a, esc_med, esc_low),
                ),
            ),
        )
        self.assertEqual(
            resolve_alert_priority(evidence, policy_a),
            resolve_alert_priority(evidence, policy_b),
        )

        # Escalation with LOW never downgrades base_priority=HIGH
        no_downgrade_policy = PriorityPolicy(
            policy_version="test-no-downgrade",
            rules=(
                AlertTypePriorityRule(
                    alert_type=AlertType.MARKET_PRICE_THRESHOLD,
                    base_priority=AlertPriority.HIGH,
                    escalations=(esc_low,),
                ),
            ),
        )
        res = resolve_alert_priority(evidence, no_downgrade_policy)
        self.assertEqual(res.priority, AlertPriority.HIGH)
        self.assertEqual(res.reason_code, "base_priority_applied")

    def test_tie_break_is_order_independent_when_only_use_abs_differs(self):
        esc_signed = PriorityEscalationRule(
            metric_field=PriorityMetricField.DELTA,
            operator="lte",
            threshold=Decimal("100"),
            unit="USD/ton",
            priority=AlertPriority.HIGH,
            use_abs=False,
        )
        esc_abs = PriorityEscalationRule(
            metric_field=PriorityMetricField.DELTA,
            operator="lte",
            threshold=Decimal("100"),
            unit="USD/ton",
            priority=AlertPriority.HIGH,
            use_abs=True,
        )
        negative_evidence = _make_evidence(observed_value="4950.0", delta="-50.0")
        policy_signed_first = PriorityPolicy(
            policy_version="test-use-abs-tie",
            rules=(
                AlertTypePriorityRule(
                    alert_type=AlertType.MARKET_PRICE_THRESHOLD,
                    base_priority=AlertPriority.LOW,
                    escalations=(esc_signed, esc_abs),
                ),
            ),
        )
        policy_abs_first = PriorityPolicy(
            policy_version="test-use-abs-tie",
            rules=(
                AlertTypePriorityRule(
                    alert_type=AlertType.MARKET_PRICE_THRESHOLD,
                    base_priority=AlertPriority.LOW,
                    escalations=(esc_abs, esc_signed),
                ),
            ),
        )
        res_signed_first = resolve_alert_priority(negative_evidence, policy_signed_first)
        res_abs_first = resolve_alert_priority(negative_evidence, policy_abs_first)
        self.assertEqual(res_signed_first, res_abs_first)
        self.assertEqual(res_signed_first.evaluated_value, "-50.0")

    def test_use_abs_ignores_ambient_decimal_precision(self):
        evidence = _make_evidence(observed_value="4899.995", delta="-100.005")
        policy = PriorityPolicy(
            policy_version="test-copy-abs-precision",
            rules=(
                AlertTypePriorityRule(
                    alert_type=AlertType.MARKET_PRICE_THRESHOLD,
                    base_priority=AlertPriority.LOW,
                    escalations=(
                        PriorityEscalationRule(
                            metric_field=PriorityMetricField.DELTA,
                            operator="gt",
                            threshold=Decimal("100.00"),
                            unit="USD/ton",
                            priority=AlertPriority.HIGH,
                            use_abs=True,
                        ),
                    ),
                ),
            ),
        )
        with localcontext() as ctx:
            ctx.prec = 2
            res = resolve_alert_priority(evidence, policy)
        self.assertEqual(res.priority, AlertPriority.HIGH)
        self.assertEqual(res.evaluated_value, "100.005")

    def test_unit_mismatch_missing_metric_and_invalid_values(self):
        policy = _build_test_fixture_policy()

        # unit mismatch
        wrong_unit = _make_evidence(
            alert_type=AlertType.DATA_QUALITY_STALE,
            observed_value="86400",
            unit="seconds",
            delta="100",
        )
        res_unit = resolve_alert_priority(wrong_unit, policy)
        self.assertIsNone(res_unit.priority)
        self.assertEqual(res_unit.reason_code, "unit_mismatch")

        # missing metric must NOT fall back to 0
        missing_delta = _make_evidence(
            alert_type=AlertType.MARKET_PRICE_THRESHOLD,
            delta=None,
        )
        res_missing = resolve_alert_priority(missing_delta, policy)
        self.assertIsNone(res_missing.priority)
        self.assertEqual(res_missing.reason_code, "missing_metric")

        # invalid non-finite metric values
        for bad_val in ("NaN", "Infinity", "-Infinity", "not-a-number", ""):
            res_bad = resolve_alert_priority(
                _make_evidence(alert_type=AlertType.MARKET_PRICE_THRESHOLD, delta=bad_val),
                policy,
            )
            self.assertIsNone(res_bad.priority, bad_val)
            self.assertEqual(res_bad.reason_code, "invalid_metric_value", bad_val)

    def test_invalid_policy_and_invalid_threshold_rejected(self):
        evidence = _make_evidence(delta="500.0")

        bad_thresholds = (500.0, 500, Decimal("NaN"), Decimal("Infinity"), Decimal("-Infinity"))
        for bad_threshold in bad_thresholds:
            bad_policy = PriorityPolicy(
                policy_version="test-bad-threshold",
                rules=(
                    AlertTypePriorityRule(
                        alert_type=AlertType.MARKET_PRICE_THRESHOLD,
                        base_priority=AlertPriority.LOW,
                        escalations=(
                            PriorityEscalationRule(
                                metric_field=PriorityMetricField.DELTA,
                                operator="gte",
                                threshold=Decimal("100.0"),
                                unit="USD/ton",
                                priority=AlertPriority.MEDIUM,
                            ),
                            PriorityEscalationRule(
                                metric_field=PriorityMetricField.DELTA,
                                operator="gte",
                                threshold=bad_threshold,  # type: ignore[arg-type]
                                unit="USD/ton",
                                priority=AlertPriority.HIGH,
                            ),
                        ),
                    ),
                ),
            )
            res = resolve_alert_priority(evidence, bad_policy)
            self.assertIsNone(res.priority, repr(bad_threshold))
            self.assertEqual(res.reason_code, "invalid_threshold", repr(bad_threshold))

        duplicate_rule_policy = PriorityPolicy(
            policy_version="test-dup",
            rules=(
                AlertTypePriorityRule(AlertType.DATA_QUALITY_STALE, AlertPriority.LOW),
                AlertTypePriorityRule(AlertType.DATA_QUALITY_STALE, AlertPriority.HIGH),
            ),
        )
        res_dup = resolve_alert_priority(
            _make_evidence(alert_type=AlertType.DATA_QUALITY_STALE),
            duplicate_rule_policy,
        )
        self.assertIsNone(res_dup.priority)
        self.assertEqual(res_dup.reason_code, "invalid_policy")

        empty_version_policy = PriorityPolicy(
            policy_version="   ",
            rules=(AlertTypePriorityRule(AlertType.MARKET_PRICE_THRESHOLD, AlertPriority.LOW),),
        )
        self.assertEqual(
            resolve_alert_priority(evidence, empty_version_policy).reason_code,
            "invalid_policy",
        )

    def test_immutability_json_serialization_and_input_untouched(self):
        policy = _build_test_fixture_policy()
        evidence = _make_evidence(alert_type=AlertType.MARKET_PRICE_THRESHOLD, delta="500.0")
        before_snapshot = json.dumps(evidence.to_dict(), sort_keys=True)

        result = resolve_alert_priority(evidence, policy)
        self.assertIsInstance(result, AlertPriorityResult)

        with self.assertRaises(FrozenInstanceError):
            result.priority = AlertPriority.LOW  # type: ignore[misc]
        with self.assertRaises(FrozenInstanceError):
            policy.policy_version = "mutated"  # type: ignore[misc]

        payload = result.to_dict()
        serialized = json.dumps(payload, sort_keys=True)
        self.assertIn('"priority": "high"', serialized)
        self.assertEqual(json.dumps(evidence.to_dict(), sort_keys=True), before_snapshot)


class AlertPriorityZeroDbQueryTests(TestCase):
    def test_resolve_alert_priority_from_normalized_evidence_executes_zero_queries(self):
        now = datetime(2026, 6, 15, 10, 0, tzinfo=UTC)
        source = Source.objects.create(code="TEST_SRC", name="Test Source")
        run = CollectionRun.objects.create(
            source=source,
            source_url="https://example.com/price",
            status=CollectionRun.Status.SUCCEEDED,
            started_at=now - timedelta(minutes=10),
            finished_at=now - timedelta(minutes=5),
            collected_at=now - timedelta(minutes=5),
        )
        CollectionRun.objects.filter(pk=run.pk).update(
            started_at=now - timedelta(minutes=10),
            finished_at=now - timedelta(minutes=5),
            collected_at=now - timedelta(minutes=5),
        )
        run.refresh_from_db()
        series = PriceSeries.objects.create(
            source=source,
            code="TEST_PRICE_SERIES",
            commodity="robusta",
            market="london",
            currency="USD",
            unit="usd_cent_per_lb",
            price_type="indicator",
        )
        observation = PriceObservation.objects.create(
            series=series,
            run=run,
            effective_date=date(2026, 6, 15),
            value=Decimal("190.00"),
            revision=1,
        )

        price_result = evaluate_price_threshold(
            PriceThresholdRule(
                rule_id="test-fixture-price-rule",
                series_id=series.pk,
                threshold=Decimal("140.00"),
                operator="gte",
                currency="USD",
                unit="usd_cent_per_lb",
                price_type="indicator",
                rule_version="1.0",
            ),
            observation,
            evaluated_at=now,
        )
        self.assertEqual(price_result.status, ThresholdStatus.MET, price_result.reason_code)
        evidence = normalize_alert_evidence(price_result)
        policy = PriorityPolicy(
            policy_version="test-fixture-zero-query-v1",
            rules=(
                AlertTypePriorityRule(
                    alert_type=AlertType.MARKET_PRICE_THRESHOLD,
                    base_priority=AlertPriority.LOW,
                    escalations=(
                        PriorityEscalationRule(
                            metric_field=PriorityMetricField.DELTA,
                            operator="gte",
                            threshold=Decimal("25.00"),
                            unit="usd_cent_per_lb",
                            priority=AlertPriority.HIGH,
                        ),
                    ),
                ),
            ),
        )

        with self.assertNumQueries(0):
            priority_result = resolve_alert_priority(evidence, policy)

        self.assertEqual(priority_result.priority, AlertPriority.HIGH)
        self.assertEqual(priority_result.reason_code, "escalated_by_policy")
        self.assertEqual(priority_result.evaluated_value, "50.00")
