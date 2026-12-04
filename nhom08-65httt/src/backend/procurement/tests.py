from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime
from decimal import Decimal
from threading import Barrier

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import IntegrityError, connections, transaction
from django.http import HttpRequest
from django.middleware.csrf import get_token
from django.test import TransactionTestCase
from rest_framework.test import APIClient, APITestCase

from accounts.roles import ADMIN_GROUP, ANALYST_GROUP
from market.models import CollectionRun, ExchangeRateObservation, PriceObservation, PriceSeries, RawDocument, Source

from .models import PurchasePlan, ScenarioSnapshot
from .services import create_scenario


PLANS = "/api/v1/plans/"
PLAN = {
    "name": "Robusta procurement",
    "commodity": "robusta",
    "planned_for": "2026-12-15",
    "quantity_kg": "1000.125",
    "budget_vnd": "85000000",
}
REFERENCE_AT = datetime(2026, 12, 2, 9, tzinfo=UTC)


def make_user(username, role=None):
    user = get_user_model().objects.create_user(username=username)
    if role:
        user.groups.add(Group.objects.get_or_create(name=role)[0])
    return user


def market_observations():
    price_source = Source.objects.create(code="ico", name="ICO")
    fx_source = Source.objects.create(code="vietcombank", name="VCB")
    # A collector URL is intentionally credential-bearing to check the API projection.
    source_url = "https://example.test/report?private=must-not-leak"
    raw = RawDocument.objects.create(
        source=price_source, source_url=source_url, content_hash="a" * 64, payload=b"raw",
        first_collected_at=REFERENCE_AT,
    )
    price_run = CollectionRun.objects.create(
        source=price_source, source_url=source_url, raw_document=raw, status=CollectionRun.Status.SUCCEEDED,
    )
    fx_run = CollectionRun.objects.create(
        source=fx_source, source_url=source_url, status=CollectionRun.Status.SUCCEEDED,
    )
    series = PriceSeries.objects.create(
        source=price_source, code="robusta", name="Robustas", commodity="robusta",
        price_type=PriceSeries.PriceType.INDICATOR, market="international", currency="USD", unit="usd_cent_per_lb",
    )
    price = PriceObservation.objects.create(
        series=series, run=price_run, effective_date=date(2026, 12, 1), value=Decimal("140.2700"),
    )
    fx = ExchangeRateObservation.objects.create(
        source=fx_source, run=fx_run, currency_code="USD", currency_name="US Dollar",
        rate_type=ExchangeRateObservation.RateType.SELL,
        effective_at=datetime(2026, 12, 1, 10, tzinfo=UTC), value=Decimal("26030.0000"),
    )
    return price, fx


class ProcurementAPITests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = make_user("owner", ANALYST_GROUP)
        cls.other = make_user("other", ANALYST_GROUP)
        cls.admin = make_user("admin", ADMIN_GROUP)
        cls.outsider = make_user("outsider")
        cls.price, cls.fx = market_observations()

    def setUp(self):
        self.client.force_login(self.owner)

    def new_plan(self, **changes):
        response = self.client.post(PLANS, {**PLAN, **changes}, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["owner_id"], self.owner.pk)
        return f"{PLANS}{response.data['id']}/"

    def scenario_data(self, **changes):
        return {
            "expected_plan_version": 1, "reference_at": REFERENCE_AT.isoformat(),
            "price_observation_id": self.price.pk, "fx_observation_id": self.fx.pk, **changes,
        }

    def save_scenario(self, plan_url, **changes):
        response = self.client.post(f"{plan_url}scenarios/", self.scenario_data(**changes), format="json")
        self.assertEqual(response.status_code, 201, response.data)
        return response.json()

    def test_plan_crud_version_and_validation(self):
        bad = self.client.post(PLANS, {**PLAN, "owner_id": self.other.pk}, format="json")
        self.assertEqual(bad.status_code, 400)
        self.assertIn("owner_id", bad.data["fields"])
        for invalid in ("NaN", "0", "2.5"):
            bad = self.client.post(PLANS, {**PLAN, "budget_vnd": invalid}, format="json")
            self.assertEqual(bad.status_code, 400)
            self.assertIn("budget_vnd", bad.data["fields"])

        plan_url = self.new_plan()
        plan = self.client.get(plan_url).json()
        self.assertEqual(plan["quantity_kg"], "1000.125")
        self.assertEqual(plan["budget_vnd"], "85000000")
        self.assertEqual(plan["plan_version"], 1)

        patch = {"name": "December purchase", "expected_plan_version": 1}
        updated = self.client.patch(plan_url, patch, format="json")
        self.assertEqual(updated.status_code, 200, updated.data)
        self.assertEqual(updated.data["plan_version"], 2)
        stale = self.client.patch(plan_url, patch, format="json")
        self.assertEqual(stale.status_code, 409)
        self.assertEqual(stale.data["code"], "plan_version_conflict")
        self.assertEqual(self.client.delete(f"{plan_url}?expected_plan_version=2").status_code, 204)
        self.assertEqual(self.client.get(plan_url).status_code, 404)

    def test_object_permissions_on_plans_and_scenarios(self):
        plan_url = self.new_plan()
        snapshot = self.save_scenario(plan_url)
        scenario_url = f"{plan_url}scenarios/{snapshot['snapshot_id']}/"
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(PLANS).data["count"], 0)
        for url in (plan_url, f"{plan_url}scenarios/", scenario_url):
            self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(
            f"{plan_url}scenarios/", self.scenario_data(), format="json",
        ).status_code, 404)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(PLANS).data["count"], 1)
        self.assertEqual(self.client.get(scenario_url).status_code, 200)

        self.client.force_login(self.outsider)
        self.assertEqual(self.client.get(PLANS).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(PLANS).status_code, 403)

    def test_session_writes_require_csrf(self):
        client = APIClient(enforce_csrf_checks=True)
        client.force_login(self.owner)
        blocked = client.post(PLANS, PLAN, format="json")
        self.assertEqual(blocked.status_code, 403)
        self.assertEqual(blocked.data["code"], "permission_denied")
        request = HttpRequest()
        token = get_token(request)
        client.cookies["csrftoken"] = request.META["CSRF_COOKIE"]
        self.assertEqual(client.post(PLANS, PLAN, format="json", HTTP_X_CSRFTOKEN=token).status_code, 201)

    def test_snapshot_stays_identical_after_plan_and_market_revisions(self):
        plan_url = self.new_plan()
        first = self.save_scenario(plan_url)
        saved = first["snapshot"]
        self.assertEqual(saved["selection_mode"], "historical_reference")
        self.assertEqual(saved["price"]["revision"], 1)
        self.assertEqual(saved["fx"]["revision"], 1)
        self.assertEqual(saved["price"]["trace"]["content_hash"], "a" * 64)
        self.assertNotIn("source_url", saved["price"]["trace"])
        self.assertNotIn("source_url", saved["fx"]["trace"])
        self.assertEqual(first["reference_cost_vnd"], "80505863")
        self.assertEqual(first["budget_delta_vnd"], "-4494137")

        edit = self.client.patch(plan_url, {"quantity_kg": "2000", "expected_plan_version": 1}, format="json")
        self.assertEqual(edit.status_code, 200, edit.data)
        PriceObservation.objects.filter(pk=self.price.pk).update(is_current=False)
        new_price = PriceObservation.objects.create(
            series=self.price.series, run=self.price.run, effective_date=self.price.effective_date,
            revision=2, value=Decimal("150"),
        )
        ExchangeRateObservation.objects.filter(pk=self.fx.pk).update(is_current=False)
        ExchangeRateObservation.objects.create(
            source=self.fx.source, run=self.fx.run, effective_at=self.fx.effective_at,
            currency_code="USD", rate_type="sell", revision=2, value=Decimal("26100"),
        )
        scenarios_url = f"{plan_url}scenarios/"
        detail_url = f"{scenarios_url}{first['snapshot_id']}/"
        stale = self.client.post(scenarios_url, self.scenario_data(), format="json")
        self.assertEqual(stale.status_code, 409)
        second_request = self.scenario_data(
            expected_plan_version=2, price_observation_id=new_price.pk, fx_rate_type="sell",
        )
        second_request.pop("fx_observation_id")
        created = self.client.post(scenarios_url, second_request, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        self.assertEqual(created.data["revision"], 2)
        self.assertEqual(created.data["plan_version"], 2)
        self.assertEqual(created.data["snapshot"]["fx"]["revision"], 2)
        self.assertEqual(self.client.get(detail_url).json(), first)
        self.assertEqual(self.client.get(scenarios_url).data["count"], 2)
        self.assertEqual(self.client.patch(detail_url, {"revision": 3}, format="json").status_code, 405)
        self.assertEqual(self.client.delete(detail_url).status_code, 405)
        blocked = self.client.delete(f"{plan_url}?expected_plan_version=2")
        self.assertEqual(blocked.status_code, 409)
        self.assertEqual(blocked.data["code"], "plan_has_scenarios")

        rows = ScenarioSnapshot.objects.filter(pk=first["snapshot_id"])
        with self.assertRaises(IntegrityError), transaction.atomic():
            rows.update(snapshot={})
        with self.assertRaises(IntegrityError), transaction.atomic():
            rows.delete()
        self.assertEqual(rows.get().snapshot, saved)

    def test_missing_fx_and_historical_cutoff_leave_no_partial_snapshot(self):
        plan_url = self.new_plan()
        url = f"{plan_url}scenarios/"
        missing = self.client.post(
            url, self.scenario_data(fx_observation_id=self.fx.pk + 100), format="json",
        )
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(missing.data["code"], "fx_not_found")
        ExchangeRateObservation.objects.filter(pk=self.fx.pk).update(effective_at=REFERENCE_AT)
        too_late = self.client.post(url, self.scenario_data(), format="json")
        self.assertEqual(too_late.status_code, 400)
        self.assertEqual(too_late.data["code"], "fx_after_reference")
        invalid = self.client.post(
            url, self.scenario_data(reference_at="2026-12-02T16:00:00"), format="json",
        )
        self.assertEqual(invalid.status_code, 400)
        self.assertIn("reference_at", invalid.data["fields"])
        self.assertEqual(self.client.get(url).data["count"], 0)
        current = self.save_scenario(plan_url, selection_mode="current_planning")
        self.assertEqual(current["revision"], 1)
        self.assertEqual(current["snapshot"]["fx_reference_at"], REFERENCE_AT.isoformat())

    def test_price_must_match_plan_commodity(self):
        plan_url = self.new_plan(commodity="arabica")
        url = f"{plan_url}scenarios/"
        response = self.client.post(url, self.scenario_data(), format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["code"], "price_commodity_mismatch")
        self.assertEqual(self.client.get(url).data["count"], 0)

    def test_vnd_price_snapshot_has_no_fx(self):
        plan_url = self.new_plan(commodity="coffee")
        series = self.price.series
        series.commodity = "coffee"
        series.currency = "VND"
        series.unit = "vnd_per_kg"
        series.price_type = PriceSeries.PriceType.DOMESTIC
        series.save(update_fields=["commodity", "currency", "unit", "price_type"])
        payload = self.scenario_data()
        payload.pop("fx_observation_id")
        response = self.client.post(f"{plan_url}scenarios/", payload, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertIsNone(response.data["snapshot"]["fx"])
        self.assertIsNone(response.data["snapshot"]["fx_reference_at"])


class ScenarioConcurrencyTests(TransactionTestCase):
    def test_simultaneous_creates_get_distinct_revisions(self):
        user = make_user("concurrent", ANALYST_GROUP)
        plan = PurchasePlan.objects.create(owner=user, **PLAN)
        price, fx = market_observations()
        ready = Barrier(2)

        def create():
            try:
                ready.wait(timeout=10)
                return create_scenario(
                    plans=PurchasePlan.objects.filter(owner_id=user.pk), plan_id=plan.pk,
                    actor=user, expected_plan_version=1, reference_at=REFERENCE_AT,
                    price_observation_id=price.pk, fx_observation_id=fx.pk,
                ).revision
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as executor:
            requests = [executor.submit(create) for _ in range(2)]
            self.assertEqual(sorted(future.result(timeout=15) for future in requests), [1, 2])
