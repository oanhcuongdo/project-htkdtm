from datetime import UTC, datetime
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

from accounts.roles import ADMIN_GROUP
from cafeflow.procurement_inputs import ProcurementInputError, SelectionMode, prepare_procurement_inputs
from market.models import CollectionRun, PriceObservation, PriceSeries, Source
from procurement.models import PurchasePlan
from procurement.services import create_scenario


class SimulatedFxInputsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.ico = Source.objects.create(code="ico", name="ICO")
        cls.series = PriceSeries.objects.create(
            source=cls.ico,
            code="robustas",
            name="Robustas",
            commodity="robustas",
            price_type="indicator",
            market="global",
            currency="USD",
            unit="usd_cent_per_lb",
        )
        cls.collection_run = CollectionRun.objects.create(
            source=cls.ico,
            status=CollectionRun.Status.SUCCEEDED,
            source_url="https://ico.org/cip",
        )
        PriceObservation.objects.create(
            series=cls.series,
            run=cls.collection_run,
            effective_date=datetime(2026, 12, 15, tzinfo=UTC).date(),
            value=Decimal("131.41"),
            revision=1,
            is_current=True,
        )

    def test_simulated_fx_vnd_computes_cost_without_vcb_row(self):
        inputs = prepare_procurement_inputs(
            quantity_kg=Decimal("1000"),
            budget_vnd=Decimal("85000000"),
            reference_at=datetime(2026, 12, 17, 8, 0, tzinfo=UTC),
            price_series_id=self.series.pk,
            simulated_fx_vnd=Decimal("25400"),
            max_price_age_days=7,
            selection_mode=SelectionMode.CURRENT_PLANNING,
        )
        self.assertIsNotNone(inputs.fx)
        self.assertEqual(inputs.fx.trace.source_code, "simulation_fx")
        self.assertEqual(inputs.fx.rate_type, "simulated")
        self.assertFalse(inputs.cost.over_budget)

    def test_missing_fx_still_fails_closed_when_simulated_fx_omitted(self):
        with self.assertRaises(ProcurementInputError) as ctx:
            prepare_procurement_inputs(
                quantity_kg=Decimal("1000"),
                budget_vnd=Decimal("85000000"),
                reference_at=datetime(2026, 12, 17, 8, 0, tzinfo=UTC),
                price_series_id=self.series.pk,
                selection_mode=SelectionMode.CURRENT_PLANNING,
            )
        self.assertEqual(ctx.exception.code, "fx_required")

    def test_snapshot_detail_renders_simulated_fx_without_500(self):
        group, _ = Group.objects.get_or_create(name=ADMIN_GROUP)
        admin = get_user_model().objects.create_user(username="sim-admin")
        admin.groups.add(group)
        plan = PurchasePlan.objects.create(
            owner=admin,
            name="[MO PHONG] Plan",
            commodity="robustas",
            planned_for=datetime(2026, 12, 25, tzinfo=UTC).date(),
            quantity_kg=Decimal("1200"),
            budget_vnd=Decimal("90000000"),
        )
        snap = create_scenario(
            plans=PurchasePlan.objects.all(),
            plan_id=plan.pk,
            actor=admin,
            expected_plan_version=plan.plan_version,
            price_series_id=self.series.pk,
            simulated_fx_vnd=Decimal("26200"),
            reference_at=datetime(2026, 12, 17, 8, 0, tzinfo=UTC),
            max_price_age_days=7,
            selection_mode=SelectionMode.CURRENT_PLANNING,
        )
        self.client.force_login(admin)
        resp = self.client.get(reverse("procurement-snapshot-detail", args=[plan.pk, snap.pk]))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Tỷ giá giả định [MO PHONG]")
        self.assertContains(resp, "Mô phỏng (không từ bảng VCB)")
