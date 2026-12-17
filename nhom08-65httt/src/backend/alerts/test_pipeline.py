from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from threading import Barrier
from unittest import skipUnless

from django.db import connection, connections, transaction
from django.test import TestCase, TransactionTestCase
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.roles import ADMIN_GROUP, ANALYST_GROUP
from cafeflow.alert_priority import AlertPriority, AlertTypePriorityRule, PriorityPolicy
from cafeflow.alert_records import AlertType
from cafeflow.price_alerts import ThresholdStatus
from market.models import CollectionRun, NewsArticle, PriceObservation, Source
from procurement.models import PurchasePlan, ScenarioSnapshot
from procurement.services import create_scenario
from procurement.tests import market_observations

from .models import AlertEvent, AlertRule
from .pipeline import run_alert_rule
from .test_api import make_user, request_payload


AT = datetime(2026, 12, 2, 12, tzinfo=UTC)
POLICY = PriorityPolicy("fixture-policy-v1", tuple(
    AlertTypePriorityRule(kind, AlertPriority.MEDIUM) for kind in AlertType
))


def rule_for(alert_type, config, *, version="v1", enabled=True, code=None):
    return AlertRule.objects.create(
        code=code or alert_type.value, name="Fixture rule", alert_type=alert_type,
        rule_version=version, enabled=enabled, configuration=config,
    )


def price_config(price, **overrides):
    return {
        "series_id": price.series_id,
        "threshold": "140",
        "operator": "gte",
        "currency": "USD",
        "unit": "usd_cent_per_lb",
        "price_type": "indicator",
        **overrides,
    }


def visible_market():
    price, fx = market_observations()
    CollectionRun.objects.filter(pk__in=[price.run_id, fx.run_id]).update(started_at=AT - timedelta(days=2))
    PriceObservation.objects.create(
        series=price.series, run=price.run, effective_date=date(2026, 11, 30), value=Decimal("136.29"),
    )
    return price, fx


class AlertPipelineTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.price, cls.fx = visible_market()
        cls.news_source = Source.objects.create(code="giacaphe", name="Giacaphe")
        cls.owner = make_user("alert-plan-owner", ANALYST_GROUP)
        cls.admin = make_user("alert-admin", ADMIN_GROUP)
        cls.other = make_user("another-analyst", ANALYST_GROUP)

    def run_rule(self, rule, *, at=AT, policy=POLICY, snapshot=None):
        return run_alert_rule(
            rule.pk, evaluated_at=at, priority_policy=policy, snapshot_id=snapshot.pk if snapshot else None,
        )

    def make_snapshot(self, *, over_budget=True):
        plan = PurchasePlan.objects.create(
            owner=self.owner, name="Fixture", commodity="robusta", planned_for=AT.date(),
            quantity_kg="1000", budget_vnd="80000000" if over_budget else "85000000",
        )
        return create_scenario(
            plans=PurchasePlan.objects.filter(owner=self.owner), plan_id=plan.pk, actor=self.owner,
            expected_plan_version=1, reference_at=AT, selection_mode="current_planning",
            price_observation_id=self.price.pk, fx_observation_id=self.fx.pk,
        )

    def test_three_price_alerts_reuse_current_pair_and_store_evidence(self):
        for kind, overrides in (
            (AlertType.MARKET_PRICE_THRESHOLD, {}),
            (AlertType.MARKET_PRICE_THRESHOLD_CROSSING, {}),
            (AlertType.MARKET_PRICE_CHANGE, {"metric": "percentage", "threshold": "2"}),
        ):
            with self.subTest(kind=kind):
                rule = rule_for(kind, price_config(self.price, **overrides))
                result = self.run_rule(rule)
                self.assertEqual((result.status, result.evaluation_status), ("created", ThresholdStatus.MET))
                event = AlertEvent.objects.get(pk=result.event_id)
                self.assertEqual(event.evidence["rule_id"], rule.code)
                self.assertEqual(event.evidence["rule_version"], rule.rule_version)
                self.assertEqual(event.priority, "medium")
                self.assertEqual(event.dedup_key, event.dedup_key.lower())
                self.assertEqual(len(event.dedup_key), 64)
                records = event.evidence["records"]
                self.assertIn(self.price.pk, [record["observation_id"] for record in records])
                self.assertTrue(all(record["source_url"] is None for record in records))
                self.assertEqual(self.run_rule(rule, at=AT + timedelta(hours=1)).event_id, event.pk)
        self.assertEqual(AlertEvent.objects.count(), 3)

    def test_rule_guards_nonactionable_and_missing_priority_or_identity(self):
        kind = AlertType.MARKET_PRICE_THRESHOLD
        for code, config, version, enabled, policy, expected in (
            ("disabled", {}, "v1", False, POLICY, ("skipped", "rule_disabled")),
            ("bad", {"series_id": True}, "v1", True, POLICY, ("error", "invalid_rule_configuration")),
            ("not-met", price_config(self.price, threshold="999"), "v1", True, POLICY, ("not_met", "condition_not_met")),
            ("no-data", price_config(self.price, series_id=999999), "v1", True, POLICY, ("unavailable", "observation_not_found")),
            ("no-policy", price_config(self.price), "v1", True, None, ("error", "policy_unconfigured")),
            ("no-key", price_config(self.price), "unversioned", True, POLICY, ("error", "missing_rule_version")),
        ):
            with self.subTest(code=code):
                result = self.run_rule(rule_for(kind, config, version=version, enabled=enabled, code=code), policy=policy)
                self.assertEqual((result.status, result.reason_code), expected)
        self.assertFalse(AlertEvent.objects.exists())

    def test_new_rule_version_and_new_current_revision_have_new_identity(self):
        kind = AlertType.MARKET_PRICE_THRESHOLD
        rule = rule_for(kind, price_config(self.price))
        first = self.run_rule(rule)
        next_version = self.run_rule(rule_for(kind, price_config(self.price), version="v2"))
        PriceObservation.objects.filter(pk=self.price.pk).update(is_current=False)
        replacement = PriceObservation.objects.create(
            series=self.price.series, run=self.price.run, effective_date=self.price.effective_date,
            revision=2, value=Decimal("145"),
        )
        next_observation = self.run_rule(rule)
        self.assertEqual(len({first.event_id, next_version.event_id, next_observation.event_id}), 3)
        record = AlertEvent.objects.get(pk=next_observation.event_id).evidence["records"][0]
        self.assertEqual((record["observation_id"], record["revision"]), (replacement.pk, 2))

    def test_snapshot_budget_uses_saved_cost_and_distinct_snapshot_identity(self):
        rule = rule_for(AlertType.PROCUREMENT_BUDGET_EXCEEDED, {})
        first, second = self.make_snapshot(), self.make_snapshot()
        under = self.make_snapshot(over_budget=False)
        malformed = ScenarioSnapshot.objects.create(
            plan=first.plan, created_by=self.owner, revision=2, plan_version=1, snapshot={"schema_version": "1.0"},
        )
        at = malformed.created_at + timedelta(seconds=1)
        PriceObservation.objects.filter(pk=self.price.pk).update(value=Decimal("1"))
        self.assertEqual(self.run_rule(rule, at=at, snapshot=malformed).reason_code, "invalid_snapshot")
        self.assertEqual(self.run_rule(rule, at=at, snapshot=under).status, "not_met")
        one = self.run_rule(rule, at=at, snapshot=first)
        two = self.run_rule(rule, at=at, snapshot=second)
        self.assertNotEqual(one.event_id, two.event_id)
        saved = AlertEvent.objects.get(pk=one.event_id)
        self.assertEqual(saved.scenario_id, first.pk)
        self.assertEqual(saved.evidence["target"]["scenario_revision"], first.revision)
        self.assertEqual(Decimal(saved.evidence["metric"]["observed_value"]), Decimal("80495801"))
        self.assertEqual(Decimal(saved.evidence["metric"]["delta"]), Decimal("495801"))
        self.assertEqual({record["role"] for record in saved.evidence["records"]}, {"price", "fx"})
        self.assertEqual(self.run_rule(rule, at=at, snapshot=first).status, "existing")

    def test_price_fx_and_news_missing_and_stale(self):
        news_missing = rule_for(
            AlertType.DATA_QUALITY_MISSING,
            {"kind": "news", "source_code": "giacaphe", "expected_at": AT.isoformat()},
            code="news-missing",
        )
        self.assertEqual(self.run_rule(news_missing).status, "created")
        self.assertEqual(self.run_rule(news_missing).status, "existing")
        NewsArticle.objects.create(
            source=self.news_source, title="Fixture", original_url="https://giacaphe.com/tin/",
            published_at=AT - timedelta(days=2), collected_at=AT - timedelta(days=1),
            content_hash="d" * 64, quality_status="valid",
        )
        self.assertEqual(self.run_rule(news_missing).status, "not_met")
        self.assertEqual(self.run_rule(news_missing, at=AT-timedelta(days=4)).reason_code, "future_observation")
        for kind, source, available, absent, limit in (
            ("price", "ico", {"series_code": self.price.series.code}, {"series_code": "absent"}, {"threshold_days": 0}),
            ("fx", "vietcombank", {"currency_code": "USD", "rate_type": "sell"},
             {"currency_code": "EUR", "rate_type": "sell"}, {"threshold_seconds": 0}),
            ("news", "giacaphe", {}, {}, {"threshold_seconds": 0}),
        ):
            with self.subTest(kind=kind):
                base = {"kind": kind, "source_code": source}
                stale = rule_for(AlertType.DATA_QUALITY_STALE, base | available | limit, code=f"{kind}-stale")
                self.assertEqual(self.run_rule(stale).status, "created")
                if kind == "news":
                    continue
                missing = rule_for(
                    AlertType.DATA_QUALITY_MISSING,
                    base | absent | {"expected_at": AT.isoformat()}, code=f"{kind}-missing",
                )
                result = self.run_rule(missing)
                self.assertEqual(result.status, "created", result)
                self.assertEqual(self.run_rule(missing).status, "existing")
        self.assertEqual(AlertEvent.objects.count(), 6)

    def test_api_resolve_and_replay_preserve_history_evidence_and_scope(self):
        rule = rule_for(AlertType.PROCUREMENT_BUDGET_EXCEEDED, {})
        snapshot = self.make_snapshot()
        at = snapshot.created_at + timedelta(seconds=1)
        result = self.run_rule(rule, snapshot=snapshot, at=at)
        detail = reverse("alert-api-detail", args=[result.event_id])
        actions = reverse("alert-api-actions", args=[result.event_id])
        assignment = reverse("alert-api-assignment", args=[result.event_id])
        client = APIClient()
        client.force_login(self.other)
        self.assertEqual(client.get(detail).status_code, 404)
        client.force_login(self.owner)
        self.assertEqual(client.post(actions, request_payload(1, status="in_progress"), format="json").status_code, 403)
        client.force_login(self.admin)
        initial = client.get(detail).json()["evidence"]
        self.assertEqual(client.post(assignment, request_payload(1, assignee_id=self.owner.pk), format="json").status_code, 201)
        client.force_login(self.owner)
        self.assertEqual(client.post(actions, request_payload(2, status="in_progress"), format="json").status_code, 201)
        self.assertEqual(client.post(
            actions, request_payload(3, status="resolved", note="Fixture reviewed"), format="json",
        ).status_code, 201)
        history = client.get(actions).json()
        replay = self.run_rule(rule, snapshot=snapshot, at=at)
        self.assertEqual((replay.status, replay.event_id), ("existing", result.event_id))
        stored = client.get(detail).json()
        self.assertEqual((stored["status"], stored["version"], stored["evidence"]), ("resolved", 4, initial))
        self.assertEqual(client.get(actions).json(), history)
        self.assertEqual(AlertEvent.objects.count(), 1)


@skipUnless(connection.vendor == "postgresql", "Requires PostgreSQL unique-constraint concurrency.")
class AlertPipelineRaceTests(TransactionTestCase):
    def test_two_transactions_reach_insert_and_only_one_event_survives(self):
        price, _ = visible_market()
        rule = rule_for(AlertType.MARKET_PRICE_THRESHOLD, price_config(price))
        insert_barrier = Barrier(2, timeout=10)

        def before_insert(execute, sql, params, many, context):
            if sql.lstrip().startswith('INSERT INTO "alerts_alertevent"'):
                insert_barrier.wait()
            return execute(sql, params, many, context)

        def worker():
            try:
                with connection.execute_wrapper(before_insert):
                    with transaction.atomic():
                        return run_alert_rule(rule.pk, evaluated_at=AT, priority_policy=POLICY)
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            first, second = [job.result(timeout=25) for job in (pool.submit(worker), pool.submit(worker))]
        self.assertEqual({first.status, second.status}, {"created", "existing"})
        self.assertEqual(first.event_id, second.event_id)
        self.assertEqual(AlertEvent.objects.count(), 1)
