from datetime import UTC, date, datetime
from decimal import Decimal
from unittest.mock import patch

from django.db import IntegrityError, transaction
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from accounts.roles import ADMIN_GROUP, ANALYST_GROUP
from alerts.models import AlertEvent, AlertRule
from cafeflow.alert_records import AlertType
from crm_integration.models import CivicrmOrganization
from procurement.models import PurchasePlan, ScenarioSnapshot
from procurement.tests import PLAN, REFERENCE_AT, make_user, market_observations


class SavedProcurementPageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = make_user("plan-owner", ANALYST_GROUP)
        cls.other = make_user("other-analyst", ANALYST_GROUP)
        cls.admin = make_user("plan-admin", ADMIN_GROUP)
        cls.outsider = make_user("no-plan-role")
        cls.price, cls.fx = market_observations()

    def setUp(self):
        self.client.force_login(self.owner)

    def create_plan(self, **changes):
        response = self.client.post(reverse("procurement-plan-create"), PLAN | changes)
        self.assertEqual(response.status_code, 302)
        return PurchasePlan.objects.get(pk=response.url.rstrip("/").split("/")[-1])

    def selectors(self, **changes):
        return {
            "expected_plan_version": 1,
            "selection_mode": "current_planning",
            "price_series_id": self.price.series_id,
            "price_observation_id": self.price.pk,
            "fx_observation_id": self.fx.pk,
            **changes,
        }

    def save_scenario(self, plan, **changes):
        with patch("cafeflow.procurement_forms.timezone.now", return_value=REFERENCE_AT):
            return self.client.post(reverse("procurement-scenario-create", args=[plan.pk]), self.selectors(**changes))

    def test_full_flow_read_saved_snapshot_after_edit_and_market_change(self):
        plan = self.create_plan(quantity_kg="1000", owner_id=self.other.pk)
        self.assertEqual(plan.owner_id, self.owner.pk)
        self.assertContains(self.client.get(reverse("procurement-plan-list")), plan.name)
        self.assertContains(self.client.get(reverse("procurement-plan-detail", args=[plan.pk])), "Chưa lưu kịch bản")

        saved = self.save_scenario(plan, quantity_kg="1", budget_vnd="1")
        self.assertEqual(saved.status_code, 302)
        row = ScenarioSnapshot.objects.get(plan=plan)
        original = row.snapshot
        self.assertEqual(saved.url, reverse("procurement-snapshot-detail", args=[plan.pk, row.pk]))
        self.assertEqual(row.plan_version, 1)
        self.assertEqual(row.revision, 1)
        self.assertEqual(original["price"]["price_observation_id"], self.price.pk)
        self.assertEqual(original["price"]["revision"], self.price.revision)
        self.assertEqual(original["fx"]["fx_observation_id"], self.fx.pk)
        self.assertEqual(original["fx"]["revision"], self.fx.revision)
        self.assertNotIn("source_url", original["price"]["trace"])
        self.assertEqual(Decimal(original["cost"]["quantity_kg"]), Decimal("1000"))
        self.assertEqual(Decimal(original["cost"]["budget_vnd"]), Decimal("85000000"))
        self.assertEqual(original["cost"]["reference_cost_vnd"], "80495801")
        self.assertEqual(original["cost"]["budget_delta_vnd"], "-4504199")
        self.assertEqual(original["cost"]["budget_delta_pct"], "-5.30")
        self.assertContains(self.client.get(saved.url), "80.495.801 VND")
        self.assertContains(self.client.get(saved.url), "Lập kế hoạch hiện tại")
        self.assertEqual(ScenarioSnapshot.objects.count(), 1)  # Refreshing detail does not resubmit.

        edit_url = reverse("procurement-plan-edit", args=[plan.pk])
        self.assertContains(self.client.get(edit_url), 'value="2026-12-15"')
        edited = self.client.post(
            edit_url, PLAN | {"name": "Kế hoạch đã sửa", "budget_vnd": "20000000", "expected_plan_version": 1},
        )
        self.assertEqual(edited.status_code, 302)
        plan.refresh_from_db()
        self.assertEqual(plan.plan_version, 2)
        self.price.__class__.objects.filter(pk=self.price.pk).update(value=Decimal("150.0000"))
        self.fx.__class__.objects.filter(pk=self.fx.pk).update(value=Decimal("27000"))
        self.assertContains(self.client.get(saved.url), "80.495.801 VND")
        self.assertContains(self.client.get(saved.url), PLAN["name"])
        history = self.client.get(reverse("procurement-plan-detail", args=[plan.pk]))
        self.assertContains(history, saved.url)
        row.refresh_from_db()
        self.assertEqual(row.snapshot, original)
        with self.assertRaises(IntegrityError), transaction.atomic():
            ScenarioSnapshot.objects.filter(pk=row.pk).update(snapshot={})

    @override_settings(
        CAFEFLOW_CIVICRM_ENABLED=False,
        CIVICRM_API_BASE_URL="http://civicrm",
        CIVICRM_API_TOKEN="",
    )
    @patch("crm_integration.client.requests.get")
    def test_plan_create_works_with_civicrm_disabled(self, civicrm_request):
        create_url = reverse("procurement-plan-create")
        self.assertNotContains(self.client.get(create_url), "civicrm-picker")

        response = self.client.post(create_url, PLAN)

        self.assertEqual(response.status_code, 302)
        self.assertTrue(PurchasePlan.objects.filter(name=PLAN["name"], civicrm_organization__isnull=True).exists())
        civicrm_request.assert_not_called()

    @override_settings(
        CAFEFLOW_CIVICRM_ENABLED=False,
        CIVICRM_API_BASE_URL="http://civicrm",
        CIVICRM_API_TOKEN="",
    )
    @patch("crm_integration.client.requests.get")
    def test_existing_vendor_link_and_plan_edit_work_offline(self, civicrm_request):
        organization = CivicrmOrganization.objects.create(
            civicrm_contact_id=42,
            display_name="Offline Supplier",
        )
        plan = PurchasePlan.objects.create(
            owner=self.owner,
            civicrm_organization=organization,
            **PLAN,
        )
        detail_url = reverse("procurement-plan-detail", args=[plan.pk])
        edit_url = reverse("procurement-plan-edit", args=[plan.pk])

        self.assertContains(self.client.get(detail_url), "Offline Supplier")
        self.assertNotContains(self.client.get(edit_url), "civicrm-picker")
        response = self.client.post(
            edit_url,
            PLAN | {"name": "Offline edit works", "expected_plan_version": plan.plan_version},
        )

        self.assertEqual(response.status_code, 302)
        plan.refresh_from_db()
        self.assertEqual(plan.name, "Offline edit works")
        self.assertEqual(plan.civicrm_organization_id, organization.pk)
        civicrm_request.assert_not_called()

    @override_settings(
        CAFEFLOW_CIVICRM_ENABLED=True,
        CIVICRM_API_BASE_URL="http://civicrm",
        CIVICRM_API_TOKEN="test-token",
    )
    @patch("crm_integration.client.requests.get")
    def test_plan_create_without_vendor_does_not_depend_on_civicrm_availability(self, civicrm_request):
        create_url = reverse("procurement-plan-create")
        self.assertContains(self.client.get(create_url), "civicrm-picker")

        response = self.client.post(create_url, PLAN)

        self.assertEqual(response.status_code, 302)
        self.assertTrue(PurchasePlan.objects.filter(name=PLAN["name"], civicrm_organization__isnull=True).exists())
        civicrm_request.assert_not_called()

    def test_scope_for_owner_admin_and_outsider(self):
        plan = self.create_plan()
        saved = self.save_scenario(plan)
        urls = [
            reverse(name, args=[plan.pk])
            for name in ("procurement-plan-detail", "procurement-plan-edit", "procurement-scenario-create")
        ] + [saved.url]
        self.client.force_login(self.other)
        self.assertContains(self.client.get(reverse("procurement-plan-list")), "Chưa có kế hoạch")
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.save_scenario(plan).status_code, 404)
        self.client.force_login(self.admin)
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 200)
        another_plan = self.create_plan(name="Kế hoạch khác")
        row = ScenarioSnapshot.objects.get(plan=plan)
        self.assertEqual(
            self.client.get(reverse("procurement-snapshot-detail", args=[another_plan.pk, row.pk])).status_code, 404,
        )
        self.client.force_login(self.outsider)
        self.assertEqual(self.client.get(reverse("procurement-plan-list")).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(reverse("procurement-plan-list")).status_code, 302)

    def test_plan_validation_and_csrf(self):
        url = reverse("procurement-plan-create")
        for inputs in (
            {"quantity_kg": "0"}, {"quantity_kg": "0.0001"}, {"budget_vnd": "2.5"},
            {"budget_vnd": "-2"}, {"commodity": "không hợp lệ"}, {"planned_for": "2026-02-30"},
        ):
            with self.subTest(inputs=inputs):
                response = self.client.post(url, PLAN | inputs)
                self.assertEqual(response.status_code, 400)
                field = next(iter(inputs))
                self.assertIn(field, response.context["form"].errors)
                self.assertEqual(response.context["form"][field].value(), inputs[field])
        enforcing = Client(enforce_csrf_checks=True)
        enforcing.force_login(self.owner)
        self.assertEqual(enforcing.post(url, PLAN).status_code, 403)
        form = enforcing.get(url)
        self.assertContains(form, 'name="csrfmiddlewaretoken"')
        token = enforcing.cookies["csrftoken"].value
        self.assertEqual(enforcing.post(url, PLAN, HTTP_X_CSRFTOKEN=token).status_code, 302)

    def test_version_conflict_keeps_input_and_old_snapshot(self):
        plan = self.create_plan()
        before = self.save_scenario(plan)
        self.assertEqual(before.status_code, 302)
        url = reverse("procurement-plan-edit", args=[plan.pk])
        first_edit = self.client.post(url, PLAN | {"name": "V2", "expected_plan_version": 1})
        self.assertEqual(first_edit.status_code, 302)
        stale = self.client.post(url, PLAN | {"name": "Giữ đầu vào", "expected_plan_version": 1})
        self.assertContains(stale, "Giữ đầu vào", status_code=409)
        self.assertEqual(self.save_scenario(plan).status_code, 409)
        plan.refresh_from_db()
        self.assertEqual((plan.name, plan.plan_version), ("V2", 2))
        self.assertEqual(ScenarioSnapshot.objects.get(plan=plan).plan_version, 1)

    def test_repeat_post_creates_distinct_revisions_per_api_contract(self):
        plan = self.create_plan()
        first = self.save_scenario(plan)
        second = self.save_scenario(plan)
        self.assertEqual(first.status_code, 302)
        self.assertEqual(second.status_code, 302)
        self.assertNotEqual(first.url, second.url)
        self.assertEqual(list(plan.scenarios.values_list("revision", flat=True)), [2, 1])

    def test_history_mode_and_invalid_price_or_fx(self):
        plan = self.create_plan()
        history = self.save_scenario(
            plan, selection_mode="historical_reference", reference_at="2026-12-01T20:00",
        )
        self.assertEqual(history.status_code, 302)
        self.assertContains(self.client.get(history.url), "Tham chiếu lịch sử")
        row = ScenarioSnapshot.objects.get(plan=plan)
        self.assertEqual(row.snapshot["reference_at"], datetime(2026, 12, 1, 13, tzinfo=UTC).isoformat())
        self.assertEqual(row.snapshot["price"]["effective_date"], date(2026, 12, 1).isoformat())
        self.assertEqual(self.save_scenario(plan, fx_observation_id=99999).status_code, 404)
        self.assertEqual(self.save_scenario(plan, price_observation_id=99999).status_code, 404)
        self.assertEqual(self.save_scenario(plan, fx_observation_id="", fx_rate_type="").status_code, 400)
        early = self.save_scenario(
            plan, selection_mode="historical_reference", reference_at="2026-12-01T12:00",
        )
        self.assertEqual(early.status_code, 400)
        self.assertEqual(plan.scenarios.count(), 1)

    def test_list_pagination(self):
        fields = PLAN | {"owner": self.owner}
        PurchasePlan.objects.bulk_create(PurchasePlan(**(fields | {"name": f"Kế hoạch {i}"})) for i in range(26))
        url = reverse("procurement-plan-list")
        first = self.client.get(url)
        second = self.client.get(url, {"page": 2})
        self.assertEqual(len(first.context["page"]), 25)
        self.assertEqual(len(second.context["page"]), 1)
        self.assertContains(first, "?page=2")

    def test_saving_over_budget_scenario_from_ui_triggers_alert_event(self):
        rule = AlertRule.objects.create(
            code="ui_budget_exceeded",
            name="UI budget exceeded",
            alert_type=AlertType.PROCUREMENT_BUDGET_EXCEEDED,
            rule_version="v1",
            enabled=True,
            configuration={},
        )
        plan = self.create_plan(quantity_kg="1000", budget_vnd="80000000")
        response = self.save_scenario(plan)
        self.assertEqual(response.status_code, 302)
        snapshot = ScenarioSnapshot.objects.get(plan=plan)
        self.assertTrue(snapshot.snapshot["cost"]["over_budget"])
        event = AlertEvent.objects.get(rule=rule, scenario=snapshot)
        self.assertEqual(event.alert_type, AlertType.PROCUREMENT_BUDGET_EXCEEDED)
        self.assertEqual(event.priority, "medium")

        # Re-evaluating the same snapshot deduplicates cleanly without creating a second AlertEvent.
        from cafeflow.procurement_plan_views import _evaluate_budget_alerts
        _evaluate_budget_alerts(snapshot)
        self.assertEqual(AlertEvent.objects.filter(rule=rule, scenario=snapshot).count(), 1)
