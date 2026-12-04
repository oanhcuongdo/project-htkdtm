"""Unit tests cho CF-013D-F: MA7, MA14, biến động có dấu, độ lệch chuẩn và tổng hợp tuần/tháng."""

from __future__ import annotations

import unittest
from pathlib import Path

import pandas as pd

from analytics.descriptive_stats import build_dataframe_from_records, load_series_csv
from analytics.trend_analysis import (
    aggregate_period_summary,
    compute_trend_metrics,
    compute_volatility_std,
)

FIXTURE_CSV = Path(__file__).resolve().parent / "fixtures" / "ico_robustas_sample.csv"


class TrendAnalysisTests(unittest.TestCase):
    def test_ma7_ma14_and_signed_change_on_fixture(self) -> None:
        df = load_series_csv(FIXTURE_CSV)
        trend = compute_trend_metrics(df)

        # Dong dau tien khong co gia truoc -> NaN, khong mac dinh 0
        self.assertTrue(pd.isna(trend.loc[0, "signed_change"]))
        self.assertTrue(pd.isna(trend.loc[0, "signed_pct_change"]))

        # 6 dong dau chua du 7 quan sat -> MA7 phai NaN
        self.assertTrue(trend.loc[:5, "ma7"].isna().all())
        self.assertFalse(pd.isna(trend.loc[6, "ma7"]))

        # Chi dong thu 14 (index 13) du 14 quan sat cho MA14
        self.assertTrue(trend.loc[:12, "ma14"].isna().all())
        self.assertAlmostEqual(float(trend.loc[13, "ma14"]), 136.815, places=3)

        # Kiem tra dau am/duong cua bien dong: ngay 2026-11-12 giam tu 134.00 xuong 133.25
        self.assertAlmostEqual(float(trend.loc[2, "signed_change"]), -0.75, places=4)
        self.assertLess(float(trend.loc[2, "signed_pct_change"]), 0.0)

    def test_volatility_std_requires_at_least_two_observations(self) -> None:
        single_df = build_dataframe_from_records(
            [
                {
                    "source_code": "ico",
                    "series_code": "robustas",
                    "unit": "usd_cent_per_lb",
                    "effective_date": "2026-11-26",
                    "value": 140.27,
                }
            ]
        )
        self.assertIsNone(compute_volatility_std(single_df))

        fixture_df = load_series_csv(FIXTURE_CSV)
        std_val = compute_volatility_std(fixture_df)
        self.assertIsNotNone(std_val)
        self.assertGreater(std_val, 0.0)

    def test_aggregate_weekly_and_monthly_preserves_counts(self) -> None:
        df = load_series_csv(FIXTURE_CSV)
        weekly = aggregate_period_summary(df, period="W")
        monthly = aggregate_period_summary(df, period="M")

        self.assertEqual(int(weekly["observation_count"].sum()), 14)
        self.assertEqual(len(monthly), 1)
        self.assertEqual(int(monthly.loc[0, "observation_count"]), 14)
        self.assertEqual(monthly.loc[0, "unit"], "usd_cent_per_lb")

    def test_rejects_unsupported_period(self) -> None:
        df = load_series_csv(FIXTURE_CSV)
        with self.assertRaises(ValueError):
            aggregate_period_summary(df, period="D")


if __name__ == "__main__":
    unittest.main()

