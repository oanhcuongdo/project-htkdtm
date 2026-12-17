from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.db.models.expressions import RawSQL
from django.test import TestCase
from django.urls import reverse

from market.models import CollectionRun, PriceObservation, PriceSeries, Source


class OverviewPriceHistoryTests(TestCase):
    latest_day = date(2026, 10, 30)

    @classmethod
    def setUpTestData(cls):
        source = Source.objects.create(code="ico", name="International Coffee Organization")
        cls.collection_run = CollectionRun.objects.create(source=source, source_url="https://example.org/ico.pdf")
        cls.series = cls.make_series(source)

    @staticmethod
    def make_series(source, code="robustas"):
        return PriceSeries.objects.create(
            source=source, code=code, name=code, price_type=PriceSeries.PriceType.INDICATOR,
            commodity="coffee", market="global", currency="USD", unit="usd_cent_per_lb",
        )

    def add_price(self, days_before=0, value="156.8400", *, series=None, current=True, revision=1):
        return PriceObservation.objects.create(
            series=series or self.series, run=self.collection_run,
            effective_date=self.latest_day - timedelta(days=days_before),
            value=Decimal(value), is_current=current, revision=revision,
        )

    def overview(self, period="30"):
        with self.assertNumQueries(3):
            return self.client.get(reverse("overview"), {"range": period})

    def test_empty_database(self):
        CollectionRun.objects.all().delete()
        PriceSeries.objects.all().delete()
        Source.objects.all().delete()
        response = self.overview()
        self.assertContains(response, "Chưa có dữ liệu lịch sử hợp lệ.")
        self.assertNotContains(response, 'class="history-svg"')

    def test_single_observation_has_point_and_keyboard_accessible_table(self):
        observation = self.add_price()
        response = self.overview()
        self.assertContains(response, "Chỉ có một quan sát trong khoảng đã chọn.")
        self.assertContains(response, 'class="history-point"')
        self.assertNotContains(response, 'class="history-line"')
        self.assertContains(response, "<summary>Xem bảng giá theo ngày hiệu lực</summary>", html=True)
        self.assertEqual(response.context["history_chart"]["last"]["value"], observation.value)

    def test_orders_by_effective_date_keeps_gaps_and_uses_current_revision(self):
        self.add_price()
        self.add_price(4, "150")
        self.add_price(2, "143", current=False)
        self.add_price(2, "154", revision=2)

        response = self.overview()
        chart = response.context["history_chart"]
        self.assertEqual([p["date"] for p in chart["points"]], [
            self.latest_day - timedelta(days=4), self.latest_day - timedelta(days=2), self.latest_day,
        ])
        self.assertEqual([p["value"] for p in chart["points"]], [
            Decimal("150"), Decimal("154"), Decimal("156.84"),
        ])
        self.assertEqual(chart["last"]["value"], response.context["ico_price"]["value"])
        self.assertEqual(chart["end"], response.context["ico_price"]["effective_date"])
        self.assertContains(response, "Xem tỷ giá Vietcombank")

    def test_excludes_other_sources_series_and_nan(self):
        other = Source.objects.create(code="other", name="Another source")
        self.add_price(series=self.make_series(other))
        self.add_price(series=self.make_series(self.series.source, code="arabica"))
        invalid = self.add_price()
        PriceObservation.objects.filter(pk=invalid.pk).update(value=RawSQL("'NaN'::numeric", ()))
        valid = self.add_price(1)
        response = self.overview()
        self.assertEqual(response.context["history_chart"]["total"], 1)
        self.assertEqual(response.context["history_chart"]["end"], valid.effective_date)

    def test_wrong_price_type_unit_and_contract_do_not_appear_as_ico_history(self):
        self.add_price()
        for fields in (
            {"price_type": PriceSeries.PriceType.FUTURES_REPUBLISHED},
            {"price_type": PriceSeries.PriceType.INDICATOR, "unit": "usd_per_kg"},
            {"unit": "usd_cent_per_lb", "contract_code": "NOV26"},
        ):
            with self.subTest(fields=fields):
                PriceSeries.objects.filter(pk=self.series.pk).update(**fields)
                self.assertContains(self.overview(), "Chưa có dữ liệu lịch sử hợp lệ.")

    def test_ranges_include_both_endpoints_and_do_not_age_out_history(self):
        for days_before in (90, 30, 0, 29, 89):
            self.add_price(days_before)
        for period, total, start_offset in (("30", 2, 29), ("90", 4, 89), ("all", 5, 90)):
            with self.subTest(period=period):
                chart = self.overview(period).context["history_chart"]
                self.assertEqual(chart["total"], total)
                self.assertEqual(chart["period_start"], self.latest_day - timedelta(days=start_offset))
                self.assertEqual(chart["end"], self.latest_day)

    def test_all_discloses_display_limit_and_full_count(self):
        for days_before in range(5):
            self.add_price(days_before)
        with patch("cafeflow.views.HISTORY_LIMIT", 3):
            response = self.overview("all")
        self.assertEqual(response.context["history_chart"]["total"], 5)
        self.assertEqual(len(response.context["history_chart"]["points"]), 3)
        self.assertContains(response, "chỉ hiển thị 3 quan sát mới nhất trong 5 quan sát.")

    def test_invalid_range_falls_back_and_only_ascii_coordinates_reach_svg(self):
        self.add_price(3)
        self.add_price()
        payload = '"><script>alert("cafeflow_invalid_range_probe")</script>'
        response = self.overview(payload)
        self.assertEqual(response.context["history_range"], "30")
        self.assertNotContains(response, "cafeflow_invalid_range_probe")
        self.assertNotContains(
            response,
            '<script>alert("cafeflow_invalid_range_probe")</script>',
            html=False,
        )
        line = response.context["history_chart"]["line"]
        self.assertRegex(line, r"^[0-9.]+,[0-9.]+(?: [0-9.]+,[0-9.]+)+$")
        self.assertContains(response, f'points="{line}"')
