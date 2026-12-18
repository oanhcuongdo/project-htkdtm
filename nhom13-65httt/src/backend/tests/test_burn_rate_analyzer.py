"""
Unit tests cho BurnRateAnalyzer (burn_rate_analyzer.py):
- Kiểm tra validation year/month (thiếu 1 trong 2, tháng 0/13, năm sai, bool).
- Kiểm tra phân mức cảnh báo SAFE / WARNING / DANGER / INFO.
- Kiểm tra các trường hợp biên: thu nhập = 0, chi tiêu = 0, ngân sách = 0, cuối tháng (days_remaining=0),
  năm nhuận tháng 02/2024 (29 ngày), NaN/Inf/âm, forecast coverage ratio và linear fallback.
"""

import pytest

from ai_service.forecasting.burn_rate_analyzer import BurnRateAnalyzer


def test_burn_rate_validates_year_and_month():
    for y, m in (
        (2026, None),
        (None, 11),
        (2026, 0),
        (2026, 13),
        (1800, 5),
        (True, 5),
        (2026, False),
    ):
        with pytest.raises(ValueError):
            BurnRateAnalyzer.analyze_month(user_id=101, year=y, month=m)  # type: ignore[arg-type]


def test_burn_rate_alert_levels_safe_warning_danger_info():
    # 1. SAFE: thu 25M, chi 5M trong 15 ngày, linear EOM = 10M <= budget 15M, balance +15M
    res_safe = BurnRateAnalyzer.compute_burn_rate_metrics(
        user_id=101,
        year=2026,
        month=11,
        days_elapsed=15,
        mtd_income=25_000_000,
        mtd_expense=5_000_000,
        total_budget=15_000_000,
    )
    assert res_safe["alert_level"] == "SAFE"
    assert res_safe["projected_eom_expense"] == 10_000_000
    assert res_safe["projected_eom_balance"] == 15_000_000
    assert res_safe["projected_savings_rate_pct"] == 60.0
    assert res_safe["projection_source"] == "linear_daily_burn_rate"

    # 2. WARNING: dư cuối tháng (>= 0) nhưng vượt ngân sách (> 100%)
    res_warn = BurnRateAnalyzer.compute_burn_rate_metrics(
        user_id=101,
        year=2026,
        month=11,
        days_elapsed=15,
        mtd_income=25_000_000,
        mtd_expense=9_000_000,
        total_budget=15_000_000,
    )
    assert res_warn["alert_level"] == "WARNING"
    assert res_warn["projected_eom_expense"] == 18_000_000
    assert res_warn["projected_eom_balance"] == 7_000_000
    assert res_warn["projected_budget_utilization_pct"] == 120.0

    # 3. DANGER: thâm hụt cuối tháng (projected_eom_balance < 0)
    res_danger = BurnRateAnalyzer.compute_burn_rate_metrics(
        user_id=101,
        year=2026,
        month=11,
        days_elapsed=10,
        mtd_income=10_000_000,
        mtd_expense=6_000_000,
        total_budget=12_000_000,
    )
    assert res_danger["alert_level"] == "DANGER"
    assert res_danger["projected_eom_expense"] == 18_000_000
    assert res_danger["projected_eom_balance"] == -8_000_000
    assert res_danger["days_until_income_depleted"] == 6  # (10M - 6M) / 600k = 6 ngày

    # 4. INFO: không có thu chi và không có dự báo
    res_info = BurnRateAnalyzer.compute_burn_rate_metrics(
        user_id=101,
        year=2026,
        month=11,
        days_elapsed=1,
        mtd_income=0,
        mtd_expense=0,
        total_budget=12_000_000,
    )
    assert res_info["alert_level"] == "INFO"
    assert res_info["days_until_income_depleted"] == 999


def test_burn_rate_zero_income_zero_budget_and_nan_safety():
    res = BurnRateAnalyzer.compute_burn_rate_metrics(
        user_id=101,
        year=2026,
        month=11,
        days_elapsed=10,
        mtd_income=0.0,
        mtd_expense=3_000_000.0,
        total_budget=0.0,
        forecast_remaining_sum=float("nan"),
        forecast_days_count=5,
    )
    # NaN forecast -> fallback an toàn sang linear_daily_burn_rate
    assert res["projection_source"] == "linear_daily_burn_rate"
    assert res["projected_eom_expense"] == 9_000_000
    assert res["projected_eom_balance"] == -9_000_000
    assert res["projected_savings_rate_pct"] == 0.0
    assert res["budget_utilization_pct"] == 0.0
    assert res["days_until_income_depleted"] == 0
    assert res["alert_level"] == "DANGER"


def test_burn_rate_leap_year_and_month_completed():
    # Tháng 02/2024 có 29 ngày (năm nhuận); days_elapsed = 29 -> month_completed
    res = BurnRateAnalyzer.compute_burn_rate_metrics(
        user_id=101,
        year=2024,
        month=2,
        days_elapsed=29,
        mtd_income=20_000_000,
        mtd_expense=12_000_000,
        total_budget=15_000_000,
        forecast_remaining_sum=5_000_000,
        forecast_days_count=3,
    )
    assert res["days_in_month"] == 29
    assert res["days_remaining"] == 0
    assert res["projection_source"] == "month_completed"
    assert res["projected_eom_expense"] == 12_000_000
    assert res["projected_eom_balance"] == 8_000_000
    assert res["forecast_coverage_ratio"] == 1.0
    assert res["alert_level"] == "SAFE"


def test_burn_rate_uses_ai_forecast_and_reports_coverage_ratio():
    res = BurnRateAnalyzer.compute_burn_rate_metrics(
        user_id=101,
        year=2026,
        month=11,
        days_elapsed=10,
        mtd_income=20_000_000,
        mtd_expense=4_000_000,
        total_budget=15_000_000,
        forecast_remaining_sum=6_000_000,
        forecast_days_count=10,
    )
    assert res["days_remaining"] == 20
    assert res["projection_source"] == "ai_spending_forecast (SARIMAX/ARIMA)"
    assert res["forecast_days_covered"] == 10
    assert res["forecast_coverage_ratio"] == 0.5
    assert res["projected_eom_expense"] == 10_000_000
    assert res["projected_eom_balance"] == 10_000_000
    assert res["alert_level"] == "SAFE"
