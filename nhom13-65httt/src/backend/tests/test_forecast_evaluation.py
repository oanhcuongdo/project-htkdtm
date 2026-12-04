"""
Tests cho benchmark đánh giá Forecasting & Burn-rate (eval_benchmark.py):
- Xác minh tính tái lập (reproducibility) với seed cố định.
- Xác minh không ghi đè forecast_eval.json dùng chung.
- Xác minh KPI MAPE < 15% trên chuỗi tháng giả lập và toàn bộ 6 kịch bản Burn-rate đạt chuẩn.
"""

from ai_service.forecasting.eval_benchmark import run_benchmark
from ai_service.forecasting.prophet_forecaster import FORECAST_EVAL_PATH


def test_forecast_and_burn_rate_benchmark_is_reproducible_and_meets_kpi():
    with open(FORECAST_EVAL_PATH, "r", encoding="utf-8") as f:
        eval_before = f.read()

    rep_1 = run_benchmark(seed=42)
    rep_2 = run_benchmark(seed=42)

    # Tái lập hoàn toàn với cùng seed
    assert rep_1 == rep_2

    # Kiểm tra cấu trúc dữ liệu giả lập
    assert rep_1["dataset"]["type"] == "synthetic_reproducible_benchmark"
    assert rep_1["dataset"]["total_days"] == 304

    # Kiểm tra walk-forward 30 ngày có đủ 4 mô hình so sánh
    daily_models = rep_1["daily_30d_walk_forward"]["models"]
    assert set(daily_models.keys()) == {
        "Naive_Last_7d_Mean",
        "Seasonal_Naive_7d",
        "Moving_Average_30d",
        "CashflowForecaster_SARIMAX",
    }
    sarimax_daily = daily_models["CashflowForecaster_SARIMAX"]
    assert sarimax_daily["folds"] == 3
    assert sarimax_daily["avg_total_30d_mape_pct"] < 15.0
    assert 0.0 <= sarimax_daily["avg_ci_95_coverage_pct"] <= 100.0

    # Kiểm tra walk-forward theo tháng đạt KPI MAPE < 15%
    monthly = rep_1["monthly_walk_forward"]
    assert monthly["CashflowForecaster_ExpSmoothing"]["kpi_passed"] is True
    assert monthly["CashflowForecaster_ExpSmoothing"]["mape_pct"] < 15.0

    # Kiểm tra 6/6 kịch bản Burn-rate đều PASS
    burn = rep_1["burn_rate_scenarios"]
    assert burn["total_scenarios"] == 6
    assert burn["all_passed"] is True

    # Không ghi đè artifact forecast_eval.json
    with open(FORECAST_EVAL_PATH, "r", encoding="utf-8") as f:
        assert f.read() == eval_before
