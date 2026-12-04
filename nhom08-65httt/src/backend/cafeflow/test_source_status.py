from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse

from market.models import CollectionRun, ExchangeRateObservation, PriceObservation, PriceSeries, Source


class OverviewSourceStatusTests(TestCase):
    # The business date is the 29th even though UTC is still on the 28th.
    reference = datetime(2026, 11, 28, 17, 30, tzinfo=timezone.utc)
    local_zone = timezone(timedelta(hours=7))

    def overview(self):
        with patch("cafeflow.views.timezone.now", return_value=self.reference):
            return self.client.get(reverse("overview"))

    def make_run(self, code, *, collected_at=None, status=CollectionRun.Status.SUCCEEDED, error=""):
        source, _ = Source.objects.get_or_create(code=code, defaults={"name": code.upper()})
        return CollectionRun.objects.create(
            source=source, source_url="https://example.org/data", collected_at=collected_at,
            status=status, error=error,
        )

    def record_ico(self, run, *, effective=None, current=True, series="robustas",
                   price_type=PriceSeries.PriceType.INDICATOR):
        price_series, _ = PriceSeries.objects.get_or_create(
            source=run.source, code=series,
            defaults={
                "name": series, "commodity": "coffee", "price_type": price_type,
                "market": "global", "currency": "USD", "unit": "usd_cent_per_lb",
            },
        )
        return PriceObservation.objects.create(
            series=price_series, run=run, effective_date=effective or self.reference.date(),
            value=Decimal("156.84"), is_current=current, revision=2 if current else 1,
        )

    def record_fx(self, run, *, currency="USD", rate_type="transfer_buy", effective=None, current=True):
        return ExchangeRateObservation.objects.create(
            source=run.source, run=run, currency_code=currency, currency_name=currency,
            rate_type=rate_type, effective_at=effective or self.reference - timedelta(hours=2),
            value=Decimal("26000"), is_current=current, revision=2 if current else 1,
        )

    def test_empty_database_keeps_integrated_and_pending_sources_distinct(self):
        with self.assertNumQueries(3):
            response = self.overview()

        self.assertContains(response, "Chưa có trạng thái thu thập tại đây", count=2)
        self.assertContains(response, "Chưa có dữ liệu hợp lệ.", count=2)
        self.assertContains(response, "Chưa có lịch sử chạy", count=2)
        self.assertContains(response, "Chưa cấu hình ngưỡng quá hạn.")
        self.assertContains(response, f'href="{reverse("exchange-rate-page")}"')

    def test_ico_calendar_days_and_fx_elapsed_hours_render_separately(self):
        collected_at = self.reference - timedelta(minutes=10)
        ico = self.record_ico(self.make_run("ico", collected_at=collected_at))
        fx = self.record_fx(
            self.make_run("vietcombank", collected_at=collected_at),
            effective=datetime(2026, 11, 28, 22, 45, tzinfo=self.local_zone),
        )

        response = self.overview()
        ico_card, vcb_card = response.context["source_statuses"][:2]
        self.assertEqual(ico_card["observations"][0]["effective"], ico.effective_date)
        self.assertEqual(ico_card["observations"][0]["age"], 1)
        transfer = vcb_card["observations"][1]
        self.assertEqual(transfer["effective"], fx.effective_at)
        self.assertEqual(transfer["age"], Decimal("1.75"))
        self.assertEqual(transfer["collected_at"], collected_at)
        self.assertContains(response, "1,75 giờ")
        self.assertContains(response, "28/11/2026 22:45:00")
        self.assertContains(response, "29/11/2026 00:20:00")
        self.assertContains(response, "29/11/2026 00:30:00")

    def test_recent_success_does_not_reset_age_or_observation_collection_time(self):
        old_collection = self.reference - timedelta(days=6)
        self.record_ico(
            self.make_run("ico", collected_at=old_collection),
            effective=old_collection.date(),
        )
        latest_run = self.make_run("ico", collected_at=self.reference)
        CollectionRun.objects.filter(pk=latest_run.pk).update(started_at=self.reference - timedelta(minutes=1))

        response = self.overview()
        ico = response.context["source_statuses"][0]
        self.assertEqual(ico["run"]["started_at"], self.reference - timedelta(minutes=1))
        self.assertEqual(ico["result_text"], "Thành công")
        self.assertEqual(ico["observations"][0]["age"], 7)
        self.assertEqual(ico["observations"][0]["collected_at"], old_collection)

    def test_failed_run_preserves_valid_data_and_does_not_expose_error(self):
        fx = self.record_fx(self.make_run("vietcombank", collected_at=self.reference - timedelta(minutes=10)))
        sensitive_error = "secret header, raw response and traceback"
        self.make_run("vietcombank", status=CollectionRun.Status.FAILED, error=sensitive_error)

        response = self.overview()
        vcb = response.context["source_statuses"][1]
        self.assertEqual(vcb["result_style"], "failure")
        self.assertEqual(vcb["observations"][1]["effective"], fx.effective_at)
        self.assertContains(response, "Thất bại")
        self.assertContains(response, "Vẫn có dữ liệu hợp lệ từ lần thu thập trước.")
        self.assertNotContains(response, sensitive_error)
        self.assertNotIn("error", vcb["run"])

    def test_data_without_collection_timestamp_keeps_its_effective_date(self):
        self.record_ico(self.make_run("ico"))

        response = self.overview()
        ico = response.context["source_statuses"][0]
        self.assertTrue(ico["has_data"])
        self.assertIsNone(ico["observations"][0]["collected_at"])
        self.assertContains(response, "Chưa ghi nhận thời điểm thu thập")
        self.assertContains(response, "Chưa cấu hình ngưỡng quá hạn.")

    def test_filters_current_revision_source_series_currency_and_rate_type(self):
        ico_run = self.make_run("ico", collected_at=self.reference)
        other_run = self.make_run("other")
        date_older = (self.reference - timedelta(days=2)).date()
        self.record_ico(ico_run, effective=date_older)
        self.record_ico(ico_run, current=False)
        self.record_ico(ico_run, series="arabica", price_type=PriceSeries.PriceType.FUTURES_REPUBLISHED)
        self.record_ico(other_run)

        vcb_run = self.make_run("vietcombank")
        transfer = self.record_fx(vcb_run)
        recent = self.reference - timedelta(minutes=15)
        self.record_fx(vcb_run, current=False, effective=recent)
        self.record_fx(vcb_run, currency="EUR", effective=recent)
        self.record_fx(vcb_run, rate_type="sell", effective=recent)
        self.record_fx(other_run, effective=recent)

        response = self.overview()
        ico, vcb = response.context["source_statuses"][:2]
        self.assertEqual(ico["observations"][0]["effective"], date_older)
        cash, transfer_status, sell = vcb["observations"]
        self.assertIsNone(cash["effective"])
        self.assertEqual(transfer_status["effective"], transfer.effective_at)
        self.assertEqual(sell["effective"], recent)
        self.assertEqual(sell["age"], Decimal("0.25"))
