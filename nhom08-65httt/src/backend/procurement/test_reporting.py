from datetime import date
from decimal import Decimal

from django.db import connection
from django.test import TestCase

from alerts.models import AlertAssignment, AlertEvent, AlertRule
from cafeflow.alert_records import AlertType
from market.models import CollectionRun, PriceObservation, PriceSeries, Source

from .models import PurchasePlan, ScenarioSnapshot
from .services import create_scenario
from .tests import PLAN, REFERENCE_AT, make_user, market_observations


class ProcurementReportingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = make_user("reporting-owner")
        cls.assignee = make_user("reporting-assignee")
        cls.price, cls.fx = market_observations()
        cls.plan = PurchasePlan.objects.create(owner=cls.owner, **PLAN)

    def scenario(self, *, price=None, fx=True):
        return create_scenario(
            plans=PurchasePlan.objects.filter(owner=self.owner), plan_id=self.plan.pk,
            actor=self.owner, expected_plan_version=self.plan.plan_version,
            reference_at=REFERENCE_AT, price_observation_id=(price or self.price).pk,
            fx_observation_id=self.fx.pk if fx else None,
        )

    def report(self, view):
        queries = {
            "plans": "SELECT * FROM reporting.v_procurement_plan_summary ORDER BY plan_id",
            "alerts": "SELECT * FROM reporting.v_procurement_alerts ORDER BY alert_id",
        }
        with connection.cursor() as cursor:
            cursor.execute(queries[view])
            return [dict(zip((column.name for column in cursor.description), row))
                    for row in cursor.fetchall()]

    def test_latest_snapshot_for_current_version_keeps_saved_values_and_trace(self):
        self.scenario()
        latest = self.scenario()
        PriceObservation.objects.filter(pk=self.price.pk).update(value=Decimal("150.0000"))
        row, = self.report("plans")
        self.assertEqual((row["plan_id"], row["snapshot_id"], row["snapshot_revision"]),
                         (self.plan.pk, latest.pk, 2))
        self.assertEqual(row["snapshot_status"], "ready")
        for field in ("quantity_kg", "budget_vnd", "reference_price_vnd_per_kg", "reference_cost_vnd",
                      "budget_delta_vnd", "budget_delta_pct"):
            self.assertEqual(row[field], Decimal(latest.snapshot["cost"][field]))
        self.assertEqual(row["over_budget"], latest.snapshot["cost"]["over_budget"])
        self.assertEqual((row["price_observation_id"], row["price_revision"]), (self.price.pk, 1))
        self.assertEqual(row["price_value"], Decimal("140.2700"))
        self.assertEqual(row["price_effective_date"], date(2026, 12, 1))
        self.assertEqual((row["price_source_code"], row["price_unit"]), ("ico", "usd_cent_per_lb"))
        self.assertEqual((row["fx_observation_id"], row["fx_effective_at"]), (self.fx.pk, self.fx.effective_at))
        self.assertEqual((row["fx_source_code"], row["fx_rate_type"]), ("vietcombank", "sell"))
        self.assertNotIn("source_url", row)
        self.assertNotIn("snapshot", row)

    def test_changed_plan_and_unsupported_snapshot_have_no_comparable_cost(self):
        self.scenario()
        self.plan.plan_version = 2
        self.plan.budget_vnd = Decimal("90000000")
        self.plan.save(update_fields=["plan_version", "budget_vnd"])
        row, = self.report("plans")
        self.assertEqual(row["snapshot_status"], "no_current_snapshot")
        self.assertEqual(row["planned_budget_vnd"], Decimal("90000000"))
        for field in ("snapshot_id", "budget_vnd", "reference_cost_vnd", "over_budget"):
            self.assertIsNone(row[field])

        ScenarioSnapshot.objects.create(
            plan=self.plan, created_by=self.owner, plan_version=2, revision=2,
            snapshot={"schema_version": "future", "cost": {"reference_cost_vnd": "different"}},
        )
        row, = self.report("plans")
        self.assertEqual(row["snapshot_status"], "unsupported_snapshot_schema")
        self.assertIsNone(row["reference_cost_vnd"])

    def test_domestic_vnd_plan_has_no_fx_and_shows_over_budget(self):
        source = Source.objects.create(code="giacaphe", name="Giacaphe")
        run = CollectionRun.objects.create(source=source, status=CollectionRun.Status.SUCCEEDED)
        series = PriceSeries.objects.create(
            source=source, code="domestic", name="Domestic", commodity="robusta",
            price_type=PriceSeries.PriceType.DOMESTIC, market="vn", currency="VND", unit="vnd_per_kg",
        )
        price = PriceObservation.objects.create(
            series=series, run=run, effective_date=date(2026, 12, 1), value=Decimal("90000"),
        )
        self.scenario(price=price, fx=False)
        row, = self.report("plans")
        self.assertTrue(row["over_budget"])
        self.assertEqual(row["reference_cost_vnd"], Decimal("90011250"))
        fx_fields = {key: value for key, value in row.items() if key.startswith("fx_")}
        self.assertTrue(fx_fields)
        self.assertTrue(all(value is None for value in fx_fields.values()))

    def test_alerts_count_once_by_event_and_keep_older_scenarios(self):
        scenario = self.scenario()
        newer = self.scenario()
        rule = AlertRule.objects.create(code="budget", rule_version="1", alert_type=AlertType.PROCUREMENT_BUDGET_EXCEEDED)
        event = AlertEvent.objects.create(
            rule=rule, rule_version="1", alert_type=rule.alert_type, priority="medium",
            status="in_progress", evidence={}, dedup_key="a" * 64, scenario=scenario,
        )
        AlertAssignment.objects.create(alert=event, assignee=self.assignee, assigned_by=self.owner)
        AlertEvent.objects.create(
            rule=rule, rule_version="1", alert_type=rule.alert_type, priority="high",
            evidence={}, dedup_key="b" * 64, scenario=newer,
        )
        market_rule = AlertRule.objects.create(code="market", rule_version="1", alert_type=AlertType.MARKET_PRICE_THRESHOLD)
        AlertEvent.objects.create(
            rule=market_rule, rule_version="1", alert_type=market_rule.alert_type, priority="low",
            evidence={}, dedup_key="c" * 64,
        )
        first, second = self.report("alerts")
        self.assertEqual(first["snapshot_id"], scenario.pk)
        self.assertEqual(first["assignee_id"], self.assignee.pk)
        self.assertEqual(first["status"], "in_progress")
        self.assertEqual(second["snapshot_id"], newer.pk)
        self.assertIsNone(second["assignee_id"])
        self.assertEqual(len(self.report("plans")), 1)

    def test_views_give_public_no_select(self):
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT NOT EXISTS (
                    SELECT 1 FROM pg_class AS view
                    CROSS JOIN LATERAL aclexplode(COALESCE(view.relacl, acldefault('r', view.relowner))) AS acl
                    WHERE view.oid IN ('reporting.v_procurement_plan_summary'::regclass,
                                      'reporting.v_procurement_alerts'::regclass)
                      AND acl.grantee = 0 AND acl.privilege_type = 'SELECT'
                )
            """)
            self.assertEqual(cursor.fetchone(), (True,))
