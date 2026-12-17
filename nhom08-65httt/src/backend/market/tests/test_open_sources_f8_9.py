from datetime import date, datetime, timezone as dt_timezone
from decimal import Decimal
import json

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from market.frankfurter import (
    FRANKFURTER_SOURCE_CODE,
    parse_frankfurter_rates,
    publish_frankfurter_rates,
)
from market.models import (
    CollectionRun,
    ExchangeRateObservation,
    PriceObservation,
    PriceSeries,
    RawDocument,
    Source,
)


class FrankfurterAndMarketPagesTests(TestCase):
    def test_parse_frankfurter_rates_validates_and_rejects_bad_rows(self):
        payload = json.dumps([
            {"date": "2026-12-16", "base": "USD", "quote": "VND", "rate": 26050},
            {"date": "2099-01-01", "base": "USD", "quote": "VND", "rate": 26100},
            {"date": "2026-12-15", "base": "EUR", "quote": "VND", "rate": 28000},
            {"date": "2026-12-14", "base": "USD", "quote": "VND", "rate": -5},
            {"date": "bad-date", "base": "USD", "quote": "VND", "rate": 26000},
        ]).encode("utf-8")

        rows, issues = parse_frankfurter_rates(payload, as_of_date=date(2026, 12, 17))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["value"], Decimal("26050.0000"))
        self.assertEqual(rows[0]["rate_type"], ExchangeRateObservation.RateType.REFERENCE)
        self.assertEqual([reason for _, reason in issues], [
            "future_effective_date",
            "unexpected_currency_pair",
            "non_positive_rate",
            "invalid_date",
        ])

    def test_publish_frankfurter_replay_is_idempotent(self):
        source = Source.objects.create(code=FRANKFURTER_SOURCE_CODE, name="Frankfurter")
        now = timezone.now()
        raw = RawDocument.objects.create(
            source=source, source_url="https://api.frankfurter.dev/v2/rates",
            content_hash="a" * 64, payload=b"[]", first_collected_at=now,
        )
        rows = [{
            "currency_code": "USD",
            "currency_name": "US Dollar (Tham chiếu Frankfurter)",
            "rate_type": ExchangeRateObservation.RateType.REFERENCE,
            "effective_at": datetime(2026, 12, 16, 16, 0, tzinfo=dt_timezone.utc),
            "value": Decimal("26050.0000"),
        }]
        run1 = CollectionRun.objects.create(source=source, source_url=raw.source_url, collected_at=now, raw_document=raw, rows_received=1)
        publish_frankfurter_rates(run1, rows)
        self.assertEqual(run1.created_count, 1)
        self.assertEqual(run1.unchanged_count, 0)

        run2 = CollectionRun.objects.create(source=source, source_url=raw.source_url, collected_at=now, raw_document=raw, rows_received=1)
        publish_frankfurter_rates(run2, rows)
        self.assertEqual(run2.created_count, 0)
        self.assertEqual(run2.unchanged_count, 1)
        self.assertEqual(ExchangeRateObservation.objects.filter(source=source, is_current=True).count(), 1)

    def test_market_exchange_rates_and_sources_pages_render_open_sources(self):
        now = timezone.now()
        fx_src = Source.objects.create(code=FRANKFURTER_SOURCE_CODE, name="Frankfurter Reference FX")
        fx_raw = RawDocument.objects.create(
            source=fx_src, source_url="https://api.frankfurter.dev/v2/rates",
            content_hash="b" * 64, payload=b"[]", first_collected_at=now,
        )
        fx_run = CollectionRun.objects.create(
            source=fx_src, source_url=fx_raw.source_url, http_status=200,
            collected_at=now, raw_document=fx_raw, status=CollectionRun.Status.SUCCEEDED,
        )
        ExchangeRateObservation.objects.create(
            source=fx_src, run=fx_run, currency_code="USD", currency_name="US Dollar",
            rate_type=ExchangeRateObservation.RateType.REFERENCE,
            effective_at=datetime(2026, 12, 16, 16, 0, tzinfo=dt_timezone.utc),
            value=Decimal("26065.0000"), revision=1, is_current=True,
        )

        ico_src = Source.objects.create(code="ico", name="ICO")
        ico_raw = RawDocument.objects.create(
            source=ico_src, source_url="https://ico.org/documents/I-CIP.pdf",
            content_hash="c" * 64, payload=b"%PDF", first_collected_at=now,
        )
        ico_run = CollectionRun.objects.create(
            source=ico_src, source_url=ico_raw.source_url, http_status=200,
            collected_at=now, raw_document=ico_raw, status=CollectionRun.Status.SUCCEEDED,
        )
        ico_series = PriceSeries.objects.create(
            source=ico_src, code="ico_robustas", name="ICO Robustas",
            commodity="robustas", price_type=PriceSeries.PriceType.INDICATOR,
            market="ICO", currency="USD", unit="usd_cent_per_lb",
        )
        PriceObservation.objects.create(
            series=ico_series, run=ico_run, effective_date=date(2026, 12, 15),
            value=Decimal("131.4100"), revision=1, is_current=True,
        )

        wb_src = Source.objects.create(code="world_bank_pink_sheet", name="World Bank Pink Sheet")
        wb_raw = RawDocument.objects.create(
            source=wb_src, source_url="https://www.worldbank.org/en/research/commodity-markets",
            content_hash="d" * 64, payload=b"PK", first_collected_at=now,
        )
        wb_run = CollectionRun.objects.create(
            source=wb_src, source_url=wb_raw.source_url, http_status=200,
            collected_at=now, raw_document=wb_raw, status=CollectionRun.Status.SUCCEEDED,
        )
        wb_series = PriceSeries.objects.create(
            source=wb_src, code="wb_coffee_robusta_monthly", name="Coffee, Robusta — World Bank",
            commodity="robustas", price_type=PriceSeries.PriceType.MONTHLY_BENCHMARK,
            market="World Bank Pink Sheet", currency="USD", unit="usd_per_kg",
        )
        PriceObservation.objects.create(
            series=wb_series, run=wb_run, effective_date=date(2026, 11, 1),
            value=Decimal("4.5200"), revision=1, is_current=True,
        )

        fx_resp = self.client.get(reverse("exchange-rate-page"))
        self.assertEqual(fx_resp.status_code, 200)
        self.assertContains(fx_resp, "Tỷ giá ngoại tệ")
        self.assertContains(fx_resp, "26065")
        self.assertContains(fx_resp, "Vietcombank: Chờ quyền nguồn.")

        price_resp = self.client.get(reverse("price-page"))
        self.assertEqual(price_resp.status_code, 200)
        self.assertContains(price_resp, "Giá tham chiếu quy đổi từ ICO — không phải giá giao dịch nội địa")
        self.assertContains(price_resp, "Benchmark tháng (World Bank Pink Sheet")
        self.assertContains(price_resp, "USD/kg")

        src_resp = self.client.get(reverse("sources-page"))
        self.assertEqual(src_resp.status_code, 200)
        self.assertContains(src_resp, "Frankfurter Reference FX")
        self.assertContains(src_resp, "World Bank Pink Sheet")
