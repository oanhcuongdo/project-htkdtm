"""Tests for open-license news importer and World Bank Pink Sheet parser."""

from __future__ import annotations

import tempfile
from datetime import date
from decimal import Decimal
from pathlib import Path

import openpyxl
from django.test import TestCase

from market.models import CollectionRun, NewsArticle, PriceObservation, RawDocument, Source
from market.news_permissions import permitted_excerpt
from market.open_data_import import import_verified_news_corpus, parse_worldbank_pink_sheet


class OpenDataImportTests(TestCase):
    def _sample_records(self):
        return [
            {
                "case_id": "DEV-001",
                "split": "DEVELOPMENT",
                "source_id": "noaa_climate_gov",
                "publisher": "NOAA Climate.gov",
                "original_url": "https://www.climate.gov/news-features/blogs/enso/sample-1",
                "title": "April 2025 ENSO update",
                "published_at": "2025-04-10",
                "permission_ref": "PR-NOAA-ENSO-01",
                "collect_right": "ALLOWED",
                "store_right": "ALLOWED",
                "display_right": "ALLOWED",
                "ai_right": "ALLOWED",
                "raw_sha256": "a" * 64,
                "topic_hint": "weather_crop",
                "content_excerpt": "La Nina conditions ended in April 2025 with neutral ENSO expected.",
            },
            {
                "case_id": "DEV-002",
                "split": "DEVELOPMENT",
                "source_id": "world_bank_okr",
                "publisher": "World Bank Open Knowledge Repository",
                "original_url": "https://openknowledge.worldbank.org/handle/10986/45735",
                "title": "Commodity Markets Outlook, October 2026",
                "published_at": "2026-10-28",
                "permission_ref": "PR-WB-OKR-01",
                "collect_right": "ALLOWED",
                "store_right": "ALLOWED",
                "display_right": "ALLOWED",
                "ai_right": "ALLOWED",
                "raw_sha256": "b" * 64,
                "topic_hint": "supply_demand",
                "content_excerpt": "Global beverage and coffee supply outlook report under CC BY 3.0 IGO.",
            },
        ]

    def test_import_verified_news_corpus_is_idempotent_and_preserves_daily_prices(self):
        records = self._sample_records()
        first = import_verified_news_corpus(records)
        self.assertEqual(first["noaa_climate_gov"].created_count, 1)
        self.assertEqual(first["world_bank_okr"].created_count, 1)
        self.assertEqual(NewsArticle.objects.count(), 2)
        self.assertEqual(RawDocument.objects.count(), 2)
        self.assertEqual(PriceObservation.objects.count(), 0)

        second = import_verified_news_corpus(records)
        self.assertEqual(second["noaa_climate_gov"].unchanged_count, 1)
        self.assertEqual(second["world_bank_okr"].unchanged_count, 1)
        self.assertEqual(NewsArticle.objects.count(), 2)
        self.assertEqual(Source.objects.count(), 2)
        self.assertEqual(CollectionRun.objects.count(), 4)

    def test_import_rejects_unapproved_record(self):
        bad = self._sample_records()[0]
        bad["ai_right"] = "PENDING"
        with self.assertRaises(ValueError):
            import_verified_news_corpus([bad])
        self.assertEqual(NewsArticle.objects.count(), 0)

    def test_parse_worldbank_pink_sheet_monthly_coffee_series(self):
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Monthly Prices"
        ws.append(["World Bank Commodity Price Data (The Pink Sheet)"])
        ws.append(["monthly prices"])
        ws.append(["nominal USD"])
        ws.append(["Updated on December 02, 2026"])
        ws.append([None, "Crude oil, average", "Coffee, Arabica", "Coffee, Robusta"])
        ws.append([None, "($/bbl)", "($/kg)", "($/kg)"])
        ws.append(["2026M10", 70.0, 7.40, 3.63])
        ws.append(["2026M11", 68.5, 7.05, 3.32])

        with tempfile.TemporaryDirectory() as tmp:
            xlsx = Path(tmp) / "pink.xlsx"
            wb.save(xlsx)
            rows = parse_worldbank_pink_sheet(xlsx)

        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0].series_code, "wb_coffee_arabica_monthly")
        self.assertEqual(rows[0].effective_month, date(2026, 10, 1))
        self.assertEqual(rows[0].value_usd_per_kg, Decimal("7.4"))
        self.assertEqual(rows[3].series_code, "wb_coffee_robusta_monthly")
        self.assertEqual(rows[3].effective_month, date(2026, 11, 1))
        self.assertEqual(rows[3].value_usd_per_kg, Decimal("3.32"))

    def test_display_grant_tracks_exact_revision_and_respects_revocation_on_reimport(self):
        record = self._sample_records()[0]
        import_verified_news_corpus([record])
        article = NewsArticle.objects.get(original_url=record["original_url"])
        self.assertEqual(permitted_excerpt(article), record["content_excerpt"])

        article.content_excerpt = "Unreviewed replacement"
        article.save(update_fields=["content_excerpt"])
        self.assertEqual(permitted_excerpt(article), "")

        revised = dict(record, raw_sha256="d" * 64, content_excerpt="New reviewed text")
        import_verified_news_corpus([revised])
        article.refresh_from_db()
        self.assertEqual(permitted_excerpt(article), revised["content_excerpt"])

        article.excerpt_permission_revoked = True
        article.save(update_fields=["excerpt_permission_revoked"])
        import_verified_news_corpus([revised])
        article.refresh_from_db()
        self.assertEqual(permitted_excerpt(article), "")
        self.assertTrue(article.excerpt_permission_revoked)

    def test_import_rejects_missing_or_malformed_grant_evidence(self):
        record = self._sample_records()[0]
        for invalid in ({"permission_ref": " "}, {"raw_sha256": "invalid"}, {"display_right": "PENDING"}):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                import_verified_news_corpus([record | invalid])
        self.assertFalse(NewsArticle.objects.exists())
