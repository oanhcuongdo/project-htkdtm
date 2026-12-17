from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import connection
from django.test import Client, TestCase
from django.urls import reverse
from django.utils.html import escape

from accounts.roles import ADMIN_GROUP, ANALYST_GROUP
from alerts.models import AlertEvent, AlertRule
from procurement.models import PurchasePlan
from procurement.tests import PLAN
from market.models import CollectionRun, ExchangeRateObservation, PriceObservation, PriceSeries, Source


class OverviewIntegrationTests(TestCase):
    latest_date = date(2026, 11, 28)
    reference = datetime(2026, 11, 28, 17, 30, tzinfo=UTC)

    def overview(self, period="30"):
        with patch("cafeflow.views.timezone.now", return_value=self.reference), self.assertNumQueries(3):
            return self.client.get(reverse("overview"), {"range": period})

    def run_for(self, source, **fields):
        return CollectionRun.objects.create(source=source, source_url="https://example.org/data", **fields)

    def series_for(self, source, code="robustas", price_type="indicator"):
        return PriceSeries.objects.create(
            source=source, code=code, name=code, commodity="coffee", price_type=price_type,
            market="global", currency="USD", unit="usd_cent_per_lb",
        )

    def test_empty_and_single_observation_keep_all_panels_consistent(self):
        empty = self.overview()
        self.assertContains(empty, "Chưa có dữ liệu lịch sử hợp lệ.")
        self.assertContains(empty, "Chưa đủ dữ liệu")
        self.assertIsNone(empty.context["ico_price"])
        self.assertFalse(any(card["has_data"] for card in empty.context["source_statuses"][:2]))

        source = Source.objects.create(code="ico", name="ICO")
        run = self.run_for(source, status=CollectionRun.Status.SUCCEEDED, collected_at=self.reference)
        observation = PriceObservation.objects.create(
            series=self.series_for(source), run=run, effective_date=self.latest_date, value=Decimal("150.0000"),
        )
        response = self.overview()
        point, = response.context["history_chart"]["points"]
        ico = response.context["source_statuses"][0]
        self.assertEqual(point["date"], response.context["ico_price"]["effective_date"])
        self.assertEqual(point["value"], observation.value)
        self.assertIsNone(response.context["ico_change"])
        self.assertEqual(ico["observations"][0]["effective"], point["date"])
        self.assertEqual(ico["observations"][0]["age"], 1)
        self.assertContains(response, "Chỉ có một quan sát trong khoảng đã chọn.")
        self.assertContains(response, "1 ngày")

    def load_long_history(self):
        ico = Source.objects.create(code="ico", name="<img src=x onerror=alarm()>")
        collected_at = self.reference - timedelta(minutes=10)
        successful = self.run_for(ico, status=CollectionRun.Status.SUCCEEDED, collected_at=collected_at)
        robustas = self.series_for(ico)
        offsets = [offset for offset in range(520) if offset not in (1, 4, 45)]
        rows = [
            PriceObservation(
                series=robustas, run=successful, effective_date=self.latest_date - timedelta(days=offset),
                value=Decimal({0: "156.8400", 2: "155.4900"}.get(offset, "150.0000")),
                revision=2 if offset == 0 else 1,
            )
            for offset in reversed(offsets)
        ]
        rows.append(PriceObservation(
            series=robustas, run=successful, effective_date=self.latest_date, value=Decimal("900"), is_current=False,
        ))
        other = Source.objects.create(code="other", name="Other")
        other_run = self.run_for(other)
        for series, run in (
            (self.series_for(other), other_run),
            (self.series_for(ico, "arabica"), successful),
            (self.series_for(ico, "futures", "futures_republished"), successful),
        ):
            rows.append(PriceObservation(
                series=series, run=run, effective_date=self.latest_date + timedelta(days=1), value=Decimal("999"),
            ))
        PriceObservation.objects.bulk_create(rows)
        self.run_for(ico, status=CollectionRun.Status.FAILED, error="private-collector-trace")
        return other_run, collected_at

    def load_exchange_rates(self, other_run):
        vcb = Source.objects.create(code="vietcombank", name="Vietcombank")
        run = self.run_for(vcb, status=CollectionRun.Status.SUCCEEDED, collected_at=self.reference)
        rows = []
        for kind, minutes in (("cash_buy", 75), ("transfer_buy", 105), ("sell", 15)):
            rows.append(ExchangeRateObservation(
                source=vcb, run=run, rate_type=kind, currency_code="USD", currency_name="USD",
                effective_at=self.reference - timedelta(minutes=minutes), value=Decimal("26000"), revision=2,
            ))
        for source_run, currency, minutes, current in (
            (run, "USD", 105, False), (run, "EUR", 0, True), (other_run, "USD", 0, True),
        ):
            rows.append(ExchangeRateObservation(
                source=source_run.source, run=source_run, rate_type="transfer_buy",
                currency_code=currency, currency_name=currency,
                effective_at=self.reference - timedelta(minutes=minutes), value=Decimal("100"), is_current=current,
            ))
        ExchangeRateObservation.objects.bulk_create(rows)

    def test_long_history_ranges_bounded_database_results_and_cross_panel_contract(self):
        other_run, collected_at = self.load_long_history()
        self.load_exchange_rates(other_run)
        result_sizes = []

        def track_ico_rows(execute, sql, params, many, context):
            result = execute(sql, params, many, context)
            if 'FROM "dw_price_observation"' in sql:
                result_sizes.append(context["cursor"].rowcount)
            return result

        for period, total, period_start, displayed_start, returned_rows in (
            ("30", 28, 29, 29, 30),
            ("90", 87, 89, 89, 90),
            ("all", 517, 519, 502, 500),
        ):
            with self.subTest(period=period), connection.execute_wrapper(track_ico_rows):
                response = self.overview(period)
                self.assertEqual(result_sizes, [returned_rows])
                result_sizes.clear()
                chart = response.context["history_chart"]
                points = chart["points"]
                self.assertEqual(chart["total"], total)
                self.assertEqual(len(points), min(total, 500))
                self.assertEqual(chart["period_start"], self.latest_date - timedelta(days=period_start))
                self.assertEqual(points[0]["date"], self.latest_date - timedelta(days=displayed_start))
                self.assertEqual(points[-1]["date"], self.latest_date)
                for point, kpi in zip(points[-2:], ("ico_previous_price", "ico_price")):
                    self.assertEqual(point["date"], response.context[kpi]["effective_date"])
                    self.assertEqual(point["value"], response.context[kpi]["value"])
                self.assertEqual(response.context["ico_change"]["percentage"], Decimal("0.8682"))
                coordinate_gap = Decimal(points[-1]["x"]) - Decimal(points[-2]["x"])
                self.assertAlmostEqual(coordinate_gap, Decimal(568 * 2) / displayed_start, delta=Decimal(".01"))
                self.assertRegex(chart["line"], r"^(?:[0-9]+\.[0-9]+,[0-9]+\.[0-9]+)(?: [0-9]+\.[0-9]+,[0-9]+\.[0-9]+)*$")
                self.assertContains(response, f'points="{chart["line"]}"')
                self.assertRegex(chart["middle_position"], r"^[0-9]+\.[0-9]+$")
                self.assertContains(response, f'?range={period}#price-trend-title" aria-current="true"')

                ico, vcb = response.context["source_statuses"][:2]
                ico_status, = ico["observations"]
                self.assertEqual(ico_status["effective"], points[-1]["date"])
                self.assertEqual(ico_status["collected_at"], collected_at)
                self.assertEqual(ico_status["age"], 1)
                self.assertEqual(ico["result_text"], "Thất bại")
                self.assertEqual(vcb["result_text"], "Thành công")
                self.assertEqual([row["age"] for row in vcb["observations"]], [
                    Decimal("1.25"), Decimal("1.75"), Decimal("0.25"),
                ])
                source_panel = response.content.decode().split('id="source-status-title"', 1)[1]
                ico_card, vcb_card = source_panel.split('class="card overview-panel source-card"')[1:3]
                self.assertIn("28/11/2026", ico_card.split("<details", 1)[0])
                self.assertIn("1 ngày", ico_card.split("<details", 1)[0])
                vcb_summary = vcb_card.split("<details", 1)[0]
                for label, age in (("Mua tiền mặt", "1,25"), ("Mua chuyển khoản", "1,75"), ("Bán", "0,25")):
                    self.assertIn(label, vcb_summary)
                    self.assertIn(f"{age} giờ", vcb_summary)
                self.assertContains(response, escape(ico["name"]))
                self.assertNotContains(response, ico["name"])
                self.assertNotContains(response, "private-collector-trace")
                if period == "all":
                    self.assertContains(response, "chỉ hiển thị 500 quan sát mới nhất trong 517 quan sát.")

    def test_overview_uses_feature_statuses_without_disclosing_private_totals(self):
        users = get_user_model().objects
        analyst_role, _ = Group.objects.get_or_create(name=ANALYST_GROUP)
        admin_role, _ = Group.objects.get_or_create(name=ADMIN_GROUP)
        a = users.create_user(username="overview-analyst-a")
        b = users.create_user(username="overview-analyst-b")
        outsider = users.create_user(username="overview-outsider")
        admin = users.create_user(username="overview-admin")
        for analyst in (a, b):
            analyst.groups.add(analyst_role)
        admin.groups.add(admin_role)
        PurchasePlan.objects.create(owner=a, **PLAN)
        PurchasePlan.objects.create(owner=b, **PLAN)
        rule = AlertRule.objects.create(code="overview-alert", rule_version="1", alert_type="market_price_threshold")
        AlertEvent.objects.create(
            rule=rule, rule_version="1", alert_type=rule.alert_type, priority="high",
            reason="fixture", evidence={}, dedup_key="c" * 64, status="open",
        )
        for actor in (None, outsider, a, b, admin):
            with self.subTest(actor=actor):
                browser = Client()
                if actor is not None:
                    browser.force_login(actor)
                page = browser.get(reverse("overview"))
                self.assertEqual(page.status_code, 200)
                self.assertEqual(page.context["module_statuses"]["procurement"][0], "Sẵn sàng")
                self.assertEqual(page.context["module_statuses"]["alerts"][0], "Sẵn sàng")
                self.assertNotContains(page, "2 kế hoạch")
                self.assertNotContains(page, "1 đang mở")
