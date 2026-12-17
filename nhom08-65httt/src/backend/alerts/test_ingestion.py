from dataclasses import replace
from datetime import UTC, datetime

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase

from cafeflow.alert_records import (
    EVIDENCE_SCHEMA_VERSION, AlertMetric, AlertSourceRecord, AlertTarget, AlertType, NormalizedAlertEvidence,
)
from cafeflow.price_alerts import ThresholdStatus
from procurement.models import PurchasePlan, ScenarioSnapshot

from .ingestion import AlertIngestionError, record_alert_event
from .models import AlertEvent, AlertRule, AlertStatus


def create_rule(alert_type=AlertType.MARKET_PRICE_THRESHOLD, *, version="1"):
    return AlertRule.objects.create(
        code="rule-" + alert_type.value, rule_version=version, name="Test alert", alert_type=alert_type.value,
    )


def normalized_evidence(rule, *, scenario=None):
    target = AlertTarget(target_type="price_series", series_id=41)
    if scenario:
        target = AlertTarget(
            target_type="procurement_plan", plan_id=scenario.plan_id, scenario_id=scenario.pk,
            scenario_revision=scenario.revision,
        )
    return NormalizedAlertEvidence(
        schema_version=EVIDENCE_SCHEMA_VERSION, alert_type=AlertType(rule.alert_type), rule_id=rule.code,
        rule_version=rule.rule_version, status=ThresholdStatus.MET, reason_code="threshold_met",
        is_actionable=True, evaluated_at=datetime(2026, 12, 2, 8, tzinfo=UTC).isoformat(),
        target=target, metric=AlertMetric(observed_value="165.5", unit="USD"),
        records=(AlertSourceRecord(
            role="price", observation_id=4, revision=1, value="165.5", unit="USD",
            effective_at=None, collected_at=None, source_code="ico", source_name="ICO",
            source_url="https://example.test/data?private=must-not-leak", run_id=9,
            raw_document_id=8, content_hash="b" * 64,
        ),),
    )


def make_snapshot(user):
    plan = PurchasePlan.objects.create(
        owner=user, name="Robusta plan", commodity="robusta", planned_for="2026-12-10",
        quantity_kg="1000", budget_vnd="70000000",
    )
    return ScenarioSnapshot.objects.create(
        plan=plan, created_by=user, revision=1, plan_version=1, snapshot={"schema_version": "1.0"},
    )


def make_alert(rule=None, *, scenario=None, key="a" * 64, priority="high"):
    rule = rule or create_rule()
    return record_alert_event(
        rule=rule, evidence=normalized_evidence(rule, scenario=scenario),
        priority=priority, dedup_key=key, scenario=scenario,
    )[0]


class AlertIngestionTests(TestCase):
    def setUp(self):
        self.rule = create_rule()
        self.evidence = normalized_evidence(self.rule)
        self.defaults = {
            "rule": self.rule, "evidence": self.evidence, "priority": "high", "dedup_key": "a" * 64,
        }

    def save(self, **kwargs):
        return record_alert_event(**(self.defaults | kwargs))

    def test_replay_keeps_original_evidence_and_current_workflow_state(self):
        event, created = self.save()
        self.assertTrue(created)
        self.assertEqual(event.status, AlertStatus.OPEN)
        self.assertEqual(event.version, 1)
        self.assertEqual(event.rule_version, self.rule.rule_version)
        self.assertEqual(event.evidence["metric"]["observed_value"], "165.5")
        self.assertIsNone(event.evidence["records"][0]["source_url"])
        self.assertEqual(event.evidence["records"][0]["run_id"], 9)

        AlertEvent.objects.filter(pk=event.pk).update(status=AlertStatus.IN_PROGRESS, version=2)
        replay, created = self.save(evidence=replace(self.evidence, evaluated_at="2026-12-03T08:00:00+00:00"))
        self.assertFalse(created)
        self.assertEqual(replay.pk, event.pk)
        self.assertEqual(replay.status, AlertStatus.IN_PROGRESS)
        self.assertEqual(replay.version, 2)
        self.assertEqual(replay.evidence, event.evidence)

    def test_invalid_evaluation_is_rejected(self):
        for values in (
            {"priority": None}, {"dedup_key": "bad"}, {"dedup_key": "b" * 64 + "\n"},
            {"evidence": replace(self.evidence, rule_version="other")},
            {"evidence": replace(self.evidence, status=ThresholdStatus.NOT_MET)},
        ):
            with self.subTest(values=values), self.assertRaises(AlertIngestionError):
                self.save(**values)
        self.assertFalse(AlertEvent.objects.exists())

    def test_same_key_cannot_bind_another_rule_version(self):
        self.save()
        second_rule = create_rule(version="2")
        with self.assertRaises(AlertIngestionError):
            self.save(rule=second_rule, evidence=normalized_evidence(second_rule))
        _, created = self.save(
            rule=second_rule, evidence=normalized_evidence(second_rule), dedup_key="b" * 64,
        )
        self.assertTrue(created)
        self.assertEqual(AlertEvent.objects.count(), 2)

    def test_budget_evidence_must_reference_saved_plan_and_snapshot(self):
        owner = get_user_model().objects.create_user(username="owner")
        snapshot = make_snapshot(owner)
        rule = create_rule(AlertType.PROCUREMENT_BUDGET_EXCEEDED)
        evidence = normalized_evidence(rule, scenario=snapshot)
        with self.assertRaises(AlertIngestionError):
            self.save(rule=rule, evidence=evidence)
        wrong_target = replace(evidence.target, scenario_id=snapshot.pk + 1)
        with self.assertRaises(AlertIngestionError):
            self.save(rule=rule, evidence=replace(evidence, target=wrong_target), scenario=snapshot)
        event, created = self.save(rule=rule, evidence=evidence, scenario=snapshot)
        self.assertTrue(created)
        self.assertEqual(event.scenario_id, snapshot.pk)

    def test_database_keeps_event_evidence_and_presence(self):
        event, _ = self.save()
        rows = AlertEvent.objects.filter(pk=event.pk)
        with self.assertRaises(IntegrityError), transaction.atomic():
            rows.update(evidence={})
        with self.assertRaises(IntegrityError), transaction.atomic():
            rows.delete()
        with self.assertRaises(IntegrityError), transaction.atomic():
            AlertEvent.objects.create(
                rule=self.rule, rule_version=self.rule.rule_version, alert_type=self.rule.alert_type,
                priority="low", reason="duplicate", dedup_key=event.dedup_key, evidence={},
            )
        self.assertEqual(rows.get().evidence, event.evidence)
