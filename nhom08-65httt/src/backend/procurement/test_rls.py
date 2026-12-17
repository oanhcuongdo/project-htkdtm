from decimal import Decimal

from django.db import connection
from django.test import TestCase

from alerts.models import AlertAssignment, AlertEvent, AlertRule
from cafeflow.alert_records import AlertType

from .models import PurchasePlan
from .services import create_scenario
from .tests import PLAN, REFERENCE_AT, make_user, market_observations


PLAN_SUMMARY_RLS_SQL = """
SELECT * FROM reporting.v_procurement_plan_summary AS p
WHERE (
    EXISTS (
        SELECT 1 FROM reporting.v_rls_identity AS m
        WHERE m.superset_username = %s AND m.role_scope = 'admin'
    )
    OR p.plan_owner_id IN (
        SELECT m.django_user_id FROM reporting.v_rls_identity AS m
        WHERE m.superset_username = %s AND m.role_scope = 'analyst'
    )
)
ORDER BY p.plan_id
"""

ALERTS_RLS_SQL = """
SELECT * FROM reporting.v_procurement_alerts AS a
WHERE (
    EXISTS (
        SELECT 1 FROM reporting.v_rls_identity AS m
        WHERE m.superset_username = %s AND m.role_scope = 'admin'
    )
    OR a.plan_owner_id IN (
        SELECT m.django_user_id FROM reporting.v_rls_identity AS m
        WHERE m.superset_username = %s AND m.role_scope = 'analyst'
    )
    OR a.assignee_id IN (
        SELECT m.django_user_id FROM reporting.v_rls_identity AS m
        WHERE m.superset_username = %s AND m.role_scope = 'analyst'
    )
)
ORDER BY a.alert_id
"""


class ProcurementRLSTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_user("rls-admin")
        cls.analyst_a = make_user("rls-analyst-a")
        cls.analyst_b = make_user("rls-analyst-b")
        cls.price, cls.fx = market_observations()

        cls.plan_a = PurchasePlan.objects.create(owner=cls.analyst_a, **{**PLAN, "name": "Plan A"})
        cls.plan_b = PurchasePlan.objects.create(owner=cls.analyst_b, **{**PLAN, "name": "Plan B"})

        cls.snap_a = create_scenario(
            plans=PurchasePlan.objects.filter(owner=cls.analyst_a),
            plan_id=cls.plan_a.pk,
            actor=cls.analyst_a,
            expected_plan_version=1,
            reference_at=REFERENCE_AT,
            price_observation_id=cls.price.pk,
            fx_observation_id=cls.fx.pk,
        )
        cls.snap_b = create_scenario(
            plans=PurchasePlan.objects.filter(owner=cls.analyst_b),
            plan_id=cls.plan_b.pk,
            actor=cls.analyst_b,
            expected_plan_version=1,
            reference_at=REFERENCE_AT,
            price_observation_id=cls.price.pk,
            fx_observation_id=cls.fx.pk,
        )

        rule = AlertRule.objects.create(
            code="rls-budget-rule",
            rule_version="1",
            alert_type=AlertType.PROCUREMENT_BUDGET_EXCEEDED,
        )
        cls.alert_a = AlertEvent.objects.create(
            rule=rule,
            rule_version="1",
            alert_type=rule.alert_type,
            priority="high",
            reason="budget_exceeded",
            evidence={},
            dedup_key="a" * 64,
            scenario=cls.snap_a,
        )
        cls.alert_b_unassigned = AlertEvent.objects.create(
            rule=rule,
            rule_version="1",
            alert_type=rule.alert_type,
            priority="medium",
            reason="budget_exceeded",
            evidence={},
            dedup_key="b" * 64,
            scenario=cls.snap_b,
        )
        cls.alert_b_assigned_to_a = AlertEvent.objects.create(
            rule=rule,
            rule_version="1",
            alert_type=rule.alert_type,
            priority="high",
            reason="budget_exceeded",
            evidence={},
            dedup_key="c" * 64,
            scenario=cls.snap_b,
        )
        AlertAssignment.objects.create(alert=cls.alert_b_assigned_to_a, assignee=cls.analyst_a, assigned_by=cls.admin)

        with connection.cursor() as cursor:
            cursor.executemany(
                """
                INSERT INTO reporting.superset_user_mapping (superset_username, django_user_id, role_scope, is_active)
                VALUES (%s, %s, %s, %s)
                """,
                [
                    ("superset_admin", cls.admin.pk, "admin", True),
                    ("superset_analyst_a", cls.analyst_a.pk, "analyst", True),
                    ("superset_analyst_b", cls.analyst_b.pk, "analyst", True),
                    ("superset_disabled", cls.analyst_a.pk, "analyst", False),
                ],
            )

    def _query(self, sql, params):
        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            cols = [col.name for col in cursor.description]
            return [dict(zip(cols, row)) for row in cursor.fetchall()]

    def test_views_preserve_single_row_grain_and_plan_owner_id(self):
        plans = self._query("SELECT plan_id, plan_owner_id FROM reporting.v_procurement_plan_summary ORDER BY plan_id", [])
        self.assertEqual(
            plans,
            [
                {"plan_id": self.plan_a.pk, "plan_owner_id": self.analyst_a.pk},
                {"plan_id": self.plan_b.pk, "plan_owner_id": self.analyst_b.pk},
            ],
        )
        alerts = self._query(
            "SELECT alert_id, plan_id, plan_owner_id, assignee_id FROM reporting.v_procurement_alerts ORDER BY alert_id",
            [],
        )
        self.assertEqual(len(alerts), 3)
        self.assertEqual(alerts[0]["plan_owner_id"], self.analyst_a.pk)
        self.assertEqual(alerts[1]["plan_owner_id"], self.analyst_b.pk)
        self.assertEqual((alerts[2]["plan_owner_id"], alerts[2]["assignee_id"]), (self.analyst_b.pk, self.analyst_a.pk))

    def test_cross_user_rls_isolation_and_default_deny(self):
        # Analyst A sees only Plan A; Analyst B sees only Plan B; Admin sees both; unmapped/disabled sees none.
        self.assertEqual(
            [r["plan_id"] for r in self._query(PLAN_SUMMARY_RLS_SQL, ["superset_analyst_a", "superset_analyst_a"])],
            [self.plan_a.pk],
        )
        self.assertEqual(
            [r["plan_id"] for r in self._query(PLAN_SUMMARY_RLS_SQL, ["superset_analyst_b", "superset_analyst_b"])],
            [self.plan_b.pk],
        )
        self.assertEqual(
            [r["plan_id"] for r in self._query(PLAN_SUMMARY_RLS_SQL, ["superset_admin", "superset_admin"])],
            [self.plan_a.pk, self.plan_b.pk],
        )
        for denied in ("trang_bi", "unmapped_user", "superset_disabled"):
            self.assertEqual(self._query(PLAN_SUMMARY_RLS_SQL, [denied, denied]), [])

        # Alerts: A sees alert_a (owner) + alert_b_assigned_to_a (assignee), NOT alert_b_unassigned.
        self.assertEqual(
            [r["alert_id"] for r in self._query(ALERTS_RLS_SQL, ["superset_analyst_a"] * 3)],
            [self.alert_a.pk, self.alert_b_assigned_to_a.pk],
        )
        # B sees both alerts of Plan B, NOT alert_a.
        self.assertEqual(
            [r["alert_id"] for r in self._query(ALERTS_RLS_SQL, ["superset_analyst_b"] * 3)],
            [self.alert_b_unassigned.pk, self.alert_b_assigned_to_a.pk],
        )
        # Admin sees all 3.
        self.assertEqual(
            [r["alert_id"] for r in self._query(ALERTS_RLS_SQL, ["superset_admin"] * 3)],
            [self.alert_a.pk, self.alert_b_unassigned.pk, self.alert_b_assigned_to_a.pk],
        )
        for denied in ("trang_bi", "unmapped_user", "superset_disabled"):
            self.assertEqual(self._query(ALERTS_RLS_SQL, [denied] * 3), [])

    def test_filter_for_other_plan_cannot_bypass_rls(self):
        bypass_sql = (
            "SELECT * FROM (" + PLAN_SUMMARY_RLS_SQL.replace("ORDER BY p.plan_id", "") + ") sub WHERE sub.plan_id = %s"
        )
        self.assertEqual(self._query(bypass_sql, ["superset_analyst_a", "superset_analyst_a", self.plan_b.pk]), [])
