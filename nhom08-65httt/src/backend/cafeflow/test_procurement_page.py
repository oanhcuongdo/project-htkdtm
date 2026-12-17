from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import Client, TestCase
from django.urls import reverse

from accounts.roles import ADMIN_GROUP, ANALYST_GROUP, ensure_default_groups
from market.models import CollectionRun, ExchangeRateObservation, PriceObservation, PriceSeries, RawDocument, Source


class ProcurementPageTests(TestCase):
    now = datetime(2026, 11, 29, 8, 41, tzinfo=UTC)

    @classmethod
    def setUpTestData(cls):
        ensure_default_groups()
        user_model = get_user_model()
        cls.analyst = user_model.objects.create_user("analyst", password="analyst-test-password")
        cls.analyst.groups.add(Group.objects.get(name=ANALYST_GROUP))
        cls.admin = user_model.objects.create_user("admin")
        cls.admin.groups.add(Group.objects.get(name=ADMIN_GROUP))
        cls.other = user_model.objects.create_user("other")
        ico = Source.objects.create(code="ico", name="ICO")
        price_run = CollectionRun.objects.create(
            source=ico, source_url="https://example.org/ico.pdf", status=CollectionRun.Status.SUCCEEDED,
            raw_document=RawDocument.objects.create(
                source=ico, source_url="https://example.org/ico.pdf", content_hash="a" * 64,
                payload=b"fixture", first_collected_at=cls.now,
            ),
        )
        cls.series = PriceSeries.objects.create(
            source=ico, code="robustas", name="Robustas", commodity="coffee", market="global",
            currency="USD", unit="usd_cent_per_lb", price_type=PriceSeries.PriceType.INDICATOR,
        )
        cls.price = PriceObservation.objects.create(
            series=cls.series, run=price_run, value=Decimal("140.27"), effective_date=date(2026, 11, 26), revision=2,
        )
        vcb = Source.objects.create(code="vietcombank", name="Vietcombank")
        fx_run = CollectionRun.objects.create(
            source=vcb, source_url="https://example.org/fx", status=CollectionRun.Status.SUCCEEDED,
            raw_document=RawDocument.objects.create(
                source=vcb, source_url="https://example.org/fx", content_hash="b" * 64,
                payload=b"fixture", first_collected_at=cls.now,
            ),
        )
        cls.fx = ExchangeRateObservation.objects.create(
            source=vcb, run=fx_run, currency_code="USD", currency_name="USD", rate_type="sell",
            value=Decimal("26030"), effective_at=datetime(2026, 11, 29, 6, 18, 45, tzinfo=UTC),
        )

    def submit(self, **fields):
        data = {
            "selection_mode": "current_planning", "price_series_id": self.series.pk,
            "price_observation_id": self.price.pk, "fx_observation_id": self.fx.pk,
            "fx_rate_type": "sell", "quantity_kg": "1000", "budget_vnd": "85000000",
        }
        with patch("cafeflow.procurement_forms.timezone.now", return_value=self.now):
            return self.client.post(reverse("procurement-page"), data | fields)

    def test_route_active_and_roles(self):
        for user in (self.admin, self.analyst):
            with self.subTest(user=user.username):
                self.client.force_login(user)
                response = self.client.get(reverse("procurement-page"))
                self.assertContains(response, 'href="/procurement/plans/" aria-current="page"')
                self.assertContains(response, "Robustas")
                self.assertContains(response, "Chọn loại tỷ giá")
                self.assertContains(response, "Để lưu kết quả, hãy lập kịch bản từ một kế hoạch đã lưu.")

    def test_requires_login_and_denies_other_users(self):
        url = reverse("procurement-page")
        self.assertRedirects(self.client.get(url), "/procurement/login/?next=/procurement/")
        self.assertRedirects(self.client.post(url, {}), "/procurement/login/?next=/procurement/")
        self.client.force_login(self.other)
        self.assertContains(self.client.get(url), "Bạn chưa có quyền truy cập", status_code=403)
        self.assertEqual(self.client.post(url, {}).status_code, 403)

    def test_analyst_can_log_in_without_wagtail_access_and_csrf_is_enforced(self):
        client = Client(enforce_csrf_checks=True)
        login_url = reverse("procurement-login")
        target = reverse("procurement-page")
        self.assertEqual(client.get(login_url).status_code, 200)
        csrf = client.cookies["csrftoken"].value
        response = client.post(login_url, {
            "username": self.analyst.username, "password": "analyst-test-password", "csrfmiddlewaretoken": csrf,
        })
        self.assertRedirects(response, target)
        self.assertEqual(client.post(target, {}).status_code, 403)

    def test_current_post_uses_server_time_and_database_values_and_keeps_market_read_only(self):
        self.client.force_login(self.analyst)
        before = (PriceObservation.objects.count(), ExchangeRateObservation.objects.count(), CollectionRun.objects.count())
        response = self.submit(
            reference_at="2030-01-01T00:00:00+07:00", price="1", fx="1", reference_cost_vnd="1",
        )
        self.assertContains(response, "80.495.801 VND")
        self.assertContains(response, "-4.504.199 VND")
        self.assertContains(response, "-5,30%")
        self.assertContains(response, "Không vượt ngân sách")
        self.assertContains(response, "Chưa cấu hình ngưỡng quá hạn")
        self.assertContains(response, "FX muộn hơn 3 ngày")
        self.assertContains(response, "26/11/2026")
        self.assertContains(response, "29/11/2026 13:18:45")
        self.assertContains(response, "https://example.org/ico.pdf")
        self.assertContains(response, f"ID {self.price.pk} · Bản 2")
        self.assertContains(response, f"ID {self.fx.pk} · Bản 1")
        self.assertEqual(response.context["result"].reference_at, self.now)
        self.assertEqual(before, (PriceObservation.objects.count(), ExchangeRateObservation.objects.count(), CollectionRun.objects.count()))

    def test_historical_does_not_fallback_for_missing_fx(self):
        self.client.force_login(self.admin)
        missing = self.submit(
            selection_mode="historical_reference", reference_at="2026-11-26T16:00:00+07:00", fx_observation_id="",
        )
        self.assertContains(missing, "Không có tỷ giá phù hợp với mốc lịch sử")
        self.assertIsNone(missing.context.get("result"))
        older_fx = ExchangeRateObservation.objects.create(
            source=self.fx.source, run=self.fx.run, currency_code="USD", currency_name="USD", rate_type="sell",
            value=Decimal("25900"), effective_at=datetime(2026, 11, 26, 8, tzinfo=UTC),
        )
        valid = self.submit(
            selection_mode="historical_reference", reference_at="2026-11-26T16:00:00+07:00",
            fx_observation_id=older_fx.pk,
        )
        self.assertEqual(valid.context["result"].fx.fx_observation_id, older_fx.pk)
        self.assertContains(valid, "Tham chiếu lịch sử")

    def test_mode_descriptions_and_fallback_fields_are_in_html(self):
        self.client.force_login(self.analyst)
        response = self.client.get(reverse("procurement-page"))
        self.assertContains(response, 'data-mode-description="current_planning"')
        self.assertContains(response, 'data-mode-description="historical_reference"')
        self.assertContains(response, 'type="datetime-local" name="reference_at"')
        self.assertContains(response, '<details class="procurement-advanced">')
        self.assertContains(response, "giờ Việt Nam (UTC+7)")

    def test_historical_missing_invalid_and_future_times_keep_selection(self):
        self.client.force_login(self.analyst)
        for value in ("", "2026-11-26", "2026-11-31T16:00", "2026-11-30T00:00"):
            with self.subTest(value=value):
                response = self.submit(selection_mode="historical_reference", reference_at=value)
                form = response.context["form"]
                self.assertIn("reference_at", form.errors)
                self.assertEqual(form["reference_at"].value(), value)
                self.assertContains(response, '<option value="historical_reference" selected>')
        invalid = self.submit(selection_mode="historical_reference", reference_at="2026-11-31T16:00")
        self.assertContains(invalid, 'type="text" name="reference_at" value="2026-11-31T16:00"')

    def test_historical_local_input_applies_vietnam_day_boundary(self):
        self.client.force_login(self.analyst)
        midnight = datetime(2026, 11, 25, 17, tzinfo=UTC)
        ExchangeRateObservation.objects.filter(pk=self.fx.pk).update(effective_at=midnight)
        before = self.submit(selection_mode="historical_reference", reference_at="2026-11-25T23:59")
        self.assertIn("price_observation_id", before.context["form"].errors)
        at_midnight = self.submit(selection_mode="historical_reference", reference_at="2026-11-26T00:00")
        self.assertEqual(at_midnight.context["result"].reference_at, midnight)
        self.assertEqual(at_midnight.context["result"].reference_date, date(2026, 11, 26))
        self.assertEqual(at_midnight.context["result"].fx.fx_observation_id, self.fx.pk)

    def test_current_mode_ignores_malformed_client_reference(self):
        self.client.force_login(self.analyst)
        response = self.submit(reference_at="invalid" * 10)
        self.assertEqual(response.context["result"].reference_at, self.now)

    def test_bad_ids_and_numbers_keep_bound_values(self):
        self.client.force_login(self.analyst)
        for fields, error_field in (
            ({"price_observation_id": "abc"}, "price_observation_id"),
            ({"fx_observation_id": self.fx.pk + 100}, "fx_observation_id"),
            ({"quantity_kg": "NaN"}, "quantity_kg"),
            ({"budget_vnd": "100.50"}, "budget_vnd"),
            ({"selection_mode": ""}, "selection_mode"),
        ):
            with self.subTest(fields=fields):
                response = self.submit(**fields)
                self.assertIn(error_field, response.context["form"].errors)
                self.assertEqual(response.context["form"][error_field].value(), str(fields[error_field]))
                self.assertContains(response, '<details class="procurement-advanced" open>')

    def test_get_reports_missing_eligible_price_and_fx(self):
        CollectionRun.objects.update(status=CollectionRun.Status.FAILED)
        self.client.force_login(self.analyst)
        response = self.client.get(reverse("procurement-page"))
        self.assertContains(response, "Chưa có chuỗi giá ICO đủ điều kiện.")
        self.assertContains(
            response,
            "Chưa có dữ liệu tỷ giá USD Vietcombank (nguồn VCB đang tạm khóa tự động do chưa đủ quyền công bố; "
            "sử dụng môi trường DEMO hoặc kịch bản [MO PHONG] để thử nghiệm).",
        )

    def test_simulated_fx_vnd_works_from_ui_form_when_vcb_missing(self):
        ExchangeRateObservation.objects.all().delete()
        self.client.force_login(self.analyst)
        response = self.submit(fx_rate_type="", fx_observation_id="", simulated_fx_vnd="25400")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Tỷ giá giả định [MO PHONG]")

    def test_can_select_latest_without_observation_ids(self):
        self.client.force_login(self.analyst)
        response = self.submit(price_observation_id="", fx_observation_id="")
        result = response.context["result"]
        self.assertEqual(result.price.price_observation_id, self.price.pk)
        self.assertEqual(result.fx.fx_observation_id, self.fx.pk)
        self.assertContains(response, '<details class="procurement-advanced">')

    def test_future_price_and_fx_are_rejected(self):
        self.client.force_login(self.analyst)
        PriceObservation.objects.filter(pk=self.price.pk).update(effective_date=date(2026, 11, 30))
        response = self.submit()
        self.assertContains(response, "Ngày hiệu lực của giá sau ngày tham chiếu")
        PriceObservation.objects.filter(pk=self.price.pk).update(effective_date=self.price.effective_date)
        ExchangeRateObservation.objects.filter(pk=self.fx.pk).update(effective_at=self.now + timedelta(seconds=1))
        response = self.submit()
        self.assertContains(response, "Tỷ giá có hiệu lực sau mốc được phép")

    def test_existing_public_routes_still_work(self):
        for name in ("overview", "price-page", "exchange-rate-page", "price-list", "exchange-rate-list"):
            with self.subTest(route=name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 200)
