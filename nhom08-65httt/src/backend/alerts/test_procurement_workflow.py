from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.roles import ADMIN_GROUP, ANALYST_GROUP
from cafeflow.alert_records import AlertType
from market.models import CollectionRun, ExchangeRateObservation, PriceObservation
from procurement.models import ScenarioSnapshot
from procurement.tests import PLAN, REFERENCE_AT, make_user, market_observations

from .models import AlertActionLog, AlertEvent
from .pipeline import run_alert_rule
from .test_api import request_payload
from .test_pipeline import POLICY, rule_for


class ProcurementAlertWorkflowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = make_user("workflow-owner", ANALYST_GROUP)
        cls.assignee = make_user("workflow-assignee", ANALYST_GROUP)
        cls.admin = make_user("workflow-admin", ADMIN_GROUP)
        cls.outsider = make_user("workflow-outsider")
        cls.price, cls.fx = market_observations()
        CollectionRun.objects.filter(pk__in=(cls.price.run_id, cls.fx.run_id)).update(
            started_at=REFERENCE_AT - timedelta(days=2),
            collected_at=REFERENCE_AT - timedelta(days=1),
        )
        cls.rule = rule_for(AlertType.PROCUREMENT_BUDGET_EXCEEDED, {})

    def setUp(self):
        self.client = APIClient()
        self.client.force_login(self.owner)
        response = self.client.post(
            reverse("purchase-plan-list"), PLAN | {"quantity_kg": "1000", "budget_vnd": "80000000"},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.plan_id = response.data["id"]
        self.scenarios = reverse("scenario-list", args=[self.plan_id])
        self.selectors = {
            "expected_plan_version": 1, "reference_at": REFERENCE_AT.isoformat(),
            "selection_mode": "current_planning", "price_series_id": self.price.series_id, "fx_rate_type": "sell",
        }

    def save_snapshot(self, **selectors):
        response = self.client.post(self.scenarios, self.selectors | selectors, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        payload = response.json()
        snapshot = ScenarioSnapshot.objects.get(pk=payload["snapshot_id"])
        self.assertEqual(payload["snapshot"], snapshot.snapshot)
        return snapshot, payload

    def evaluate_budget(self, snapshot, *, at=None):
        return run_alert_rule(
            self.rule.pk, snapshot_id=snapshot.pk, priority_policy=POLICY,
            evaluated_at=at if at is not None else snapshot.created_at + timedelta(seconds=1),
        )

    def test_saved_scenario_drives_assignment_resolution_and_audit_after_market_revision(self):
        snapshot, first = self.save_snapshot()
        self.assertEqual((first["reference_cost_vnd"], first["budget_delta_vnd"], first["over_budget"]),
                         ("80495801", "495801", True))

        PriceObservation.objects.filter(pk=self.price.pk).update(is_current=False)
        ExchangeRateObservation.objects.filter(pk=self.fx.pk).update(is_current=False)
        PriceObservation.objects.create(
            series=self.price.series, run=self.price.run, effective_date=self.price.effective_date,
            revision=2, value="130",
        )
        ExchangeRateObservation.objects.create(
            source=self.fx.source, run=self.fx.run, currency_code="USD", rate_type="sell",
            effective_at=self.fx.effective_at, revision=2, value="25000",
        )
        updated, second = self.save_snapshot()
        self.assertEqual((second["revision"], second["over_budget"]), (2, False))
        self.assertEqual(self.evaluate_budget(updated).status, "not_met")
        detail = reverse("scenario-detail", args=[self.plan_id, snapshot.pk])
        self.assertEqual(self.client.get(detail).json(), first)

        created = self.evaluate_budget(snapshot)
        self.assertEqual(created.status, "created", created)
        alert = AlertEvent.objects.get(pk=created.event_id)
        self.assertEqual(alert.scenario_id, snapshot.pk)
        records = {record["role"]: record for record in alert.evidence["records"]}
        for role, observation in (("price", self.price), ("fx", self.fx)):
            self.assertEqual((records[role]["observation_id"], records[role]["revision"]), (observation.pk, 1))
        self.assertEqual(alert.evidence["metric"]["observed_value"], first["reference_cost_vnd"])
        self.assertEqual(alert.evidence["metric"]["delta"], first["budget_delta_vnd"])

        alert_detail = reverse("alert-api-detail", args=[alert.pk])
        actions = reverse("alert-api-actions", args=[alert.pk])
        assignment = reverse("alert-api-assignment", args=[alert.pk])
        assign = request_payload(1, assignee_id=self.assignee.pk)
        self.assertEqual(self.client.post(assignment, assign, format="json").status_code, 403)

        self.client.force_login(self.admin)
        assigned = self.client.post(assignment, assign, format="json")
        self.assertEqual(assigned.status_code, 201, assigned.data)
        self.assertEqual(assigned.json()["assignee_id"], self.assignee.pk)

        self.client.force_login(self.assignee)
        self.assertEqual(self.client.get(detail).status_code, 404)
        start = request_payload(2, status="in_progress")
        started = self.client.post(actions, start, format="json")
        self.assertEqual(started.status_code, 201, started.data)
        stale = self.client.post(actions, request_payload(2, status="resolved", note="Reviewed"), format="json")
        self.assertEqual((stale.status_code, stale.data["code"]), (409, "alert_version_conflict"))
        resolved = self.client.post(actions, request_payload(3, status="resolved", note="Reviewed"), format="json")
        self.assertEqual(resolved.status_code, 201, resolved.data)

        history = self.client.get(actions).json()["results"]
        self.assertEqual([(row["alert_version"], row["actor_id"]) for row in history],
                         [(4, self.assignee.pk), (3, self.assignee.pk), (2, self.admin.pk)])
        self.assertEqual(history[0]["to_status"], "resolved")
        self.assertEqual(history[-1]["to_assignee_id"], self.assignee.pk)
        replay = self.client.post(actions, start, format="json")
        self.assertEqual((replay.status_code, replay.json()), (200, started.json()))
        repeated = self.evaluate_budget(snapshot)
        self.assertEqual((repeated.status, repeated.event_id), ("existing", alert.pk))

        stored = self.client.get(alert_detail).json()
        self.assertEqual((stored["plan_id"], stored["snapshot_id"], stored["status"], stored["version"]),
                         (self.plan_id, snapshot.pk, "resolved", 4))
        self.assertEqual(stored["evidence"], alert.evidence)
        self.assertEqual(self.client.get(actions).json()["results"], history)
        self.assertEqual(AlertActionLog.objects.filter(alert=alert).count(), 3)
        self.assertEqual(AlertEvent.objects.count(), 1)

    def test_failed_collection_and_freshness_do_not_masquerade_as_missing_inputs(self):
        for source in (self.price.series.source, self.fx.source):
            failed = CollectionRun.objects.create(
                source=source, status=CollectionRun.Status.FAILED, http_status=502,
                source_url="https://example.test/collection", error="HTTPError: private response",
            )
            CollectionRun.objects.filter(pk=failed.pk).update(started_at=REFERENCE_AT - timedelta(minutes=5))
            runs = self.client.get(reverse("collection-run-list"), {"source": source.code}).json()["results"]
            self.assertEqual((runs[0]["id"], runs[0]["status"], runs[0]["http_status"]), (failed.pk, "failed", 502))
            self.assertNotIn("diagnostics", runs[0])

        snapshot, saved = self.save_snapshot(max_price_age_days=0, max_fx_age="00:00:00")
        for role, observation in (("price", self.price), ("fx", self.fx)):
            self.assertEqual(saved["snapshot"][f"{role}_freshness"]["status"], "stale")
            self.assertEqual(saved["snapshot"][role]["trace"]["run_id"], observation.run_id)

        for kind, model, observation in (
            ("fx", ExchangeRateObservation, self.fx),
            ("price", PriceObservation, self.price),
        ):
            model.objects.filter(pk=observation.pk).update(is_current=False)
            rejected = self.client.post(self.scenarios, self.selectors, format="json")
            self.assertEqual((rejected.status_code, rejected.data["code"]), (404, f"{kind}_not_found"))

        for user in (None, self.outsider):
            self.client.logout()
            if user is not None:
                self.client.force_login(user)
            rejected = self.client.post(self.scenarios, self.selectors, format="json")
            self.assertEqual(rejected.status_code, 403)
        self.assertEqual(ScenarioSnapshot.objects.filter(plan_id=self.plan_id).count(), 1)

        too_early = self.evaluate_budget(snapshot, at=snapshot.created_at - timedelta(microseconds=1))
        self.assertEqual((too_early.status, too_early.reason_code), ("unavailable", "snapshot_not_available"))
        self.assertFalse(AlertEvent.objects.exists())
        self.assertEqual(self.evaluate_budget(snapshot).status, "created")
