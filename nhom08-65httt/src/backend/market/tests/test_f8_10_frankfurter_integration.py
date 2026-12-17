from datetime import date, datetime, timedelta, timezone as dt_timezone
from decimal import Decimal
import json

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.test import TestCase, TransactionTestCase
from django.utils import timezone

from cafeflow.assistant_data_service import fetch_assistant_data
from cafeflow.brief_service import create_market_brief
from cafeflow.procurement_inputs import SelectionMode, prepare_procurement_inputs
from market.frankfurter import FRANKFURTER_SOURCE_CODE, parse_frankfurter_rates
from market.models import (
    CollectionRun,
    ExchangeRateObservation,
    PriceObservation,
    PriceSeries,
    RawDocument,
    Source,
)


class FrankfurterBusinessIntegrationTests(TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 17, 10, 45, tzinfo=dt_timezone.utc)
        self.fx_src = Source.objects.create(code=FRANKFURTER_SOURCE_CODE, name="Frankfurter Reference FX")
        fx_raw = RawDocument.objects.create(
            source=self.fx_src, source_url="https://api.frankfurter.dev/v2/rates",
            content_hash="e" * 64, payload=b"[]", first_collected_at=self.now - timedelta(minutes=10),
        )
        fx_run = CollectionRun.objects.create(
            source=self.fx_src, source_url=fx_raw.source_url, http_status=200,
            started_at=self.now - timedelta(minutes=11),
            collected_at=self.now - timedelta(minutes=10),
            finished_at=self.now - timedelta(minutes=10),
            raw_document=fx_raw, status=CollectionRun.Status.SUCCEEDED,
        )
        self.fx = ExchangeRateObservation.objects.create(
            source=self.fx_src, run=fx_run, currency_code="USD", currency_name="US Dollar",
            rate_type=ExchangeRateObservation.RateType.REFERENCE,
            effective_at=datetime(2026, 12, 17, 0, 0, tzinfo=dt_timezone.utc),
            value=Decimal("26065.0000"), revision=1, is_current=True,
        )

        self.ico_src = Source.objects.create(code="ico", name="ICO")
        ico_raw = RawDocument.objects.create(
            source=self.ico_src, source_url="https://ico.org/documents/I-CIP.pdf",
            content_hash="f" * 64, payload=b"%PDF", first_collected_at=self.now - timedelta(days=1),
        )
        ico_run = CollectionRun.objects.create(
            source=self.ico_src, source_url=ico_raw.source_url, http_status=200,
            started_at=self.now - timedelta(days=1),
            collected_at=self.now - timedelta(days=1),
            finished_at=self.now - timedelta(days=1),
            raw_document=ico_raw, status=CollectionRun.Status.SUCCEEDED,
        )
        self.ico_series = PriceSeries.objects.create(
            source=self.ico_src, code="robustas", name="ICO Robustas",
            commodity="robusta", price_type=PriceSeries.PriceType.INDICATOR,
            market="ICO", currency="USD", unit="usd_cent_per_lb",
        )
        PriceObservation.objects.create(
            series=self.ico_series, run=ico_run, effective_date=date(2026, 12, 15),
            value=Decimal("131.4100"), revision=1, is_current=True,
        )

    def test_parse_frankfurter_uses_utc_midnight_not_future_timestamp(self):
        payload = json.dumps([
            {"date": "2026-12-17", "base": "USD", "quote": "VND", "rate": 26065},
        ]).encode("utf-8")
        rows, issues = parse_frankfurter_rates(payload, as_of_date=date(2026, 12, 17))
        self.assertEqual(issues, [])
        self.assertEqual(rows[0]["effective_at"], datetime(2026, 12, 17, 0, 0, tzinfo=dt_timezone.utc))
        self.assertLessEqual(rows[0]["effective_at"], self.now)

    def test_procurement_accepts_frankfurter_reference_rate(self):
        result = prepare_procurement_inputs(
            selection_mode=SelectionMode.CURRENT_PLANNING,
            reference_at=self.now,
            price_series_id=self.ico_series.pk,
            fx_rate_type=ExchangeRateObservation.RateType.REFERENCE,
            quantity_kg=Decimal("1000"),
            budget_vnd=Decimal("80000000"),
        )
        self.assertEqual(result.fx.trace.source_code, FRANKFURTER_SOURCE_CODE)
        self.assertEqual(result.fx.rate_type, ExchangeRateObservation.RateType.REFERENCE)
        self.assertEqual(result.fx.value, Decimal("26065.0000"))

    def test_assistant_queries_frankfurter_and_preserves_vcb_missing_semantics(self):
        call_command("init_groups")
        user = get_user_model().objects.create_user(username="f810-analyst")
        user.groups.add(Group.objects.get(name="Analyst"))

        as_of = timezone.now() + timedelta(seconds=5)
        res_ref = fetch_assistant_data(
            user, "exchange_rates", "Tỷ giá USD/VND mới nhất?", as_of=as_of,
        )
        self.assertEqual(res_ref.availability, "available")
        self.assertIn("26065", str(res_ref.records[0].value))

        res_vcb = fetch_assistant_data(
            user, "exchange_rates", "Tỷ giá Vietcombank hôm nay?", as_of=as_of,
        )
        self.assertEqual(res_vcb.availability, "no_data")


class FrankfurterBriefIntegrationTests(TransactionTestCase):
    def test_market_brief_includes_frankfurter_and_keeps_vcb_missing_notice(self):
        now = timezone.now()
        today_ict = now.astimezone(dt_timezone(timedelta(hours=7))).date()
        fx_src = Source.objects.create(code=FRANKFURTER_SOURCE_CODE, name="Frankfurter Reference FX")
        fx_raw = RawDocument.objects.create(
            source=fx_src, source_url="https://api.frankfurter.dev/v2/rates",
            content_hash="1" * 64, payload=b"[]", first_collected_at=now,
        )
        fx_run = CollectionRun.objects.create(
            source=fx_src, source_url=fx_raw.source_url, http_status=200,
            collected_at=now, finished_at=now,
            raw_document=fx_raw, status=CollectionRun.Status.SUCCEEDED,
        )
        ExchangeRateObservation.objects.create(
            source=fx_src, run=fx_run, currency_code="USD", currency_name="US Dollar",
            rate_type=ExchangeRateObservation.RateType.REFERENCE,
            effective_at=datetime.combine(today_ict, datetime.min.time(), tzinfo=dt_timezone.utc),
            value=Decimal("26065.0000"), revision=1, is_current=True,
        )
        ico_src = Source.objects.create(code="ico", name="ICO")
        ico_raw = RawDocument.objects.create(
            source=ico_src, source_url="https://ico.org/documents/I-CIP.pdf",
            content_hash="2" * 64, payload=b"%PDF", first_collected_at=now,
        )
        ico_run = CollectionRun.objects.create(
            source=ico_src, source_url=ico_raw.source_url, http_status=200,
            collected_at=now, finished_at=now,
            raw_document=ico_raw, status=CollectionRun.Status.SUCCEEDED,
        )
        ico_series = PriceSeries.objects.create(
            source=ico_src, code="robustas", name="ICO Robustas",
            commodity="robusta", price_type=PriceSeries.PriceType.INDICATOR,
            market="ICO", currency="USD", unit="usd_cent_per_lb",
        )
        PriceObservation.objects.create(
            series=ico_series, run=ico_run, effective_date=today_ict - timedelta(days=2),
            value=Decimal("131.4100"), revision=1, is_current=True,
        )

        brief, created = create_market_brief(
            "daily",
            today_ict,
            as_of=timezone.now() + timedelta(seconds=5),
            price_max_age_days=7,
            fx_max_age=timedelta(hours=24),
            approved_for_external_processing=False,
        )
        self.assertTrue(created)
        metric_ids = {m["id"] for m in brief.snapshot.get("metrics", [])}
        self.assertIn("ico", metric_ids)
        self.assertIn("usd_reference", metric_ids)
        notices = {(n["scope"], n["code"]) for n in brief.snapshot.get("notices", [])}
        self.assertIn(("Vietcombank", "missing"), notices)
        self.assertIn(("Frankfurter", "within_threshold"), notices)
