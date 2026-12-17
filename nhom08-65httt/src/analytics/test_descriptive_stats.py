"""Unit tests cho CF-013A-C: đọc dữ liệu sạch một chuỗi và thống kê mô tả."""

from __future__ import annotations

import unittest
from pathlib import Path

import pandas as pd

from analytics.descriptive_stats import (
    build_dataframe_from_records,
    compute_descriptive_stats,
    load_series_csv,
)

FIXTURE_CSV = Path(__file__).resolve().parent / "fixtures" / "ico_robustas_sample.csv"


class DescriptiveStatsTests(unittest.TestCase):
    def test_load_fixture_and_compute_stats(self) -> None:
        df = load_series_csv(FIXTURE_CSV)
        stats = compute_descriptive_stats(df)

        self.assertEqual(stats.source_code, "ico")
        self.assertEqual(stats.series_code, "robustas")
        self.assertEqual(stats.unit, "usd_cent_per_lb")
        self.assertEqual(stats.period_start, "2026-11-10")
        self.assertEqual(stats.period_end, "2026-11-27")
        self.assertEqual(stats.count, 14)
        self.assertEqual(stats.min_value, 132.5)
        self.assertEqual(stats.max_value, 141.1)
        self.assertAlmostEqual(stats.mean, 136.815, places=3)
        self.assertAlmostEqual(stats.median, 136.75, places=3)

    def test_empty_dataframe_returns_none_stats(self) -> None:
        empty_df = build_dataframe_from_records([])
        stats = compute_descriptive_stats(empty_df)

        self.assertEqual(stats.count, 0)
        self.assertIsNone(stats.mean)
        self.assertIsNone(stats.median)
        self.assertIsNone(stats.min_value)
        self.assertIsNone(stats.max_value)

    def test_rejects_mixed_series_or_units(self) -> None:
        df = pd.DataFrame(
            [
                {
                    "source_code": "ico",
                    "series_code": "robustas",
                    "unit": "usd_cent_per_lb",
                    "effective_date": "2026-11-25",
                    "value": 136.29,
                },
                {
                    "source_code": "giacaphe",
                    "series_code": "lam_dong",
                    "unit": "vnd_per_kg",
                    "effective_date": "2026-11-26",
                    "value": 115000,
                },
            ]
        )
        with self.assertRaises(ValueError):
            compute_descriptive_stats(df)

    def test_rejects_duplicate_date(self) -> None:
        df = build_dataframe_from_records(
            [
                {
                    "source_code": "ico",
                    "series_code": "robustas",
                    "unit": "usd_cent_per_lb",
                    "effective_date": "2026-11-26",
                    "value": 140.27,
                },
                {
                    "source_code": "ico",
                    "series_code": "robustas",
                    "unit": "usd_cent_per_lb",
                    "effective_date": "2026-11-26",
                    "value": 140.50,
                },
            ]
        )
        with self.assertRaises(ValueError):
            compute_descriptive_stats(df)

    def test_rejects_null_or_non_positive_value(self) -> None:
        df = build_dataframe_from_records(
            [
                {
                    "source_code": "ico",
                    "series_code": "robustas",
                    "unit": "usd_cent_per_lb",
                    "effective_date": "2026-11-26",
                    "value": 0,
                }
            ]
        )
        with self.assertRaises(ValueError):
            compute_descriptive_stats(df)


if __name__ == "__main__":
    unittest.main()

