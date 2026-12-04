"""
Unit tests cho CashflowForecaster (prophet_forecaster.py):
- Chuẩn hóa chuỗi thời gian (lấp ngày thiếu, gộp trùng ngày, làm sạch NaN/Inf/âm).
- Kiểm tra validation horizon_days và user_id.
- Xử lý dữ liệu ngắn (< 14 ngày, 14-27 ngày), chuỗi hằng/toàn 0, ngoại lệ đột biến (winsorization).
- Kiểm tra fallback khi SARIMAX lỗi hoặc dự báo bùng nổ bất ổn.
- Kiểm tra bất biến dải tin cậy (0 <= lower <= predicted <= upper) và fixed-day overlay.
- Kiểm tra tính nhân quả (không data leakage) trong walk-forward backtest monthly MAPE/sMAPE/MAE/RMSE.
"""

from datetime import date, timedelta
from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest

from ai_service.forecasting import prophet_forecaster as fc_mod
from ai_service.forecasting.prophet_forecaster import CashflowForecaster


def _make_daily_df(n_days: int = 90, start: date = date(2026, 1, 1), base: float = 200_000.0) -> pd.DataFrame:
    rng = np.random.default_rng(42)
    rows = []
    for i in range(n_days):
        d = start + timedelta(days=i)
        weekend_boost = 120_000.0 if d.weekday() >= 5 else 0.0
        val = max(0.0, base + weekend_boost + float(rng.normal(0.0, 25_000.0)))
        rows.append({"full_date": d, "daily_expense": val, "regular_expense": val})
    return pd.DataFrame(rows)


def test_prepare_daily_series_fills_missing_days_aggregates_duplicates_and_sanitizes():
    raw = pd.DataFrame(
        [
            {"full_date": "2026-05-03", "daily_expense": 100_000.0, "regular_expense": 100_000.0},
            {"full_date": "2026-05-01", "daily_expense": 50_000.0, "regular_expense": 50_000.0},
            {"full_date": "2026-05-01", "daily_expense": 30_000.0, "regular_expense": 30_000.0},
            {"full_date": "2026-05-04", "daily_expense": np.nan, "regular_expense": float("inf")},
            {"full_date": "2026-05-05", "daily_expense": -90_000.0, "regular_expense": -10_000.0},
            {"full_date": "invalid-date", "daily_expense": 999_999.0, "regular_expense": 999_999.0},
        ]
    )
    clean = CashflowForecaster.prepare_daily_series(raw)

    assert len(clean) == 5  # 2026-05-01 .. 2026-05-05 liên tục
    assert list(clean["full_date"].dt.strftime("%Y-%m-%d")) == [
        "2026-05-01",
        "2026-05-02",
        "2026-05-03",
        "2026-05-04",
        "2026-05-05",
    ]
    assert clean.loc[0, "regular_expense"] == pytest.approx(80_000.0)
    assert clean.loc[1, "regular_expense"] == pytest.approx(0.0)  # ngày thiếu được lấp 0
    assert clean.loc[2, "regular_expense"] == pytest.approx(100_000.0)
    assert clean.loc[3, "regular_expense"] == pytest.approx(0.0)  # NaN/Inf -> 0
    assert clean.loc[4, "regular_expense"] == pytest.approx(0.0)  # âm -> 0


def test_forecast_series_rejects_invalid_horizon_days():
    df = _make_daily_df(35)
    for bad_h in (0, -7, 366, True, "30", None):
        with pytest.raises(ValueError):
            CashflowForecaster.forecast_series(df, horizon_days=bad_h)  # type: ignore[arg-type]


def test_forecast_series_handles_insufficient_and_short_history():
    short_df = _make_daily_df(10)
    res_short = CashflowForecaster.forecast_series(short_df, horizon_days=7)
    assert res_short["status"] == "insufficient_data"
    assert res_short["history_days"] == 10

    medium_df = _make_daily_df(20)
    res_med = CashflowForecaster.forecast_series(medium_df, horizon_days=10)
    assert res_med["status"] == "ok"
    assert res_med["model_used"] in ("SARIMAX(1,0,0)", "DayOfWeek_MovingAverage_Fallback")
    assert len(res_med["daily_forecast"]) == 10
    for row in res_med["daily_forecast"]:
        assert 0.0 <= row["lower_bound"] <= row["predicted_amount"] <= row["upper_bound"]


def test_forecast_series_handles_constant_and_all_zero_series():
    zeros = pd.DataFrame(
        {
            "full_date": pd.date_range("2026-01-01", periods=30, freq="D"),
            "daily_expense": [0.0] * 30,
            "regular_expense": [0.0] * 30,
        }
    )
    res_zero = CashflowForecaster.forecast_series(zeros, horizon_days=7)
    assert res_zero["status"] == "ok"
    assert res_zero["model_used"] == "Constant_Series"
    assert res_zero["total_predicted_30d_expense"] == 0.0
    assert all(
        r["lower_bound"] == 0.0 and r["predicted_amount"] == 0.0 and r["upper_bound"] == 0.0
        for r in res_zero["daily_forecast"]
    )


def test_forecast_series_winsorizes_extreme_spike_and_preserves_ci_invariants():
    df = _make_daily_df(60, base=150_000.0)
    # Bơm 1 ngày ngoại lệ cực lớn 50 triệu VND
    df.loc[20, "regular_expense"] = 50_000_000.0
    df.loc[20, "daily_expense"] = 50_000_000.0

    res = CashflowForecaster.forecast_series(
        df,
        horizon_days=30,
        fixed_day_avg={2: 3_500_000.0, 99: 1_000_000.0, 5: float("nan")},
    )
    assert res["status"] == "ok"
    assert len(res["daily_forecast"]) == 30
    # Dự báo trung bình ngày không bị kéo vọt bởi ngoại lệ 50M (cộng thêm 3.5M/30 ~ 117k nên vẫn < 600k)
    assert res["avg_daily_predicted_expense"] < 600_000.0
    for row in res["daily_forecast"]:
        assert np.isfinite(row["predicted_amount"])
        assert np.isfinite(row["lower_bound"])
        assert np.isfinite(row["upper_bound"])
        assert 0.0 <= row["lower_bound"] <= row["predicted_amount"] <= row["upper_bound"]

    # Ngày mùng 2 trong tương lai phải có mức dự báo cao hơn rõ rệt do fixed_day_avg[2] = 3.5M
    day_2_rows = [r for r in res["daily_forecast"] if r["forecast_date"].endswith("-02")]
    assert len(day_2_rows) == 1
    assert day_2_rows[0]["predicted_amount"] >= 3_500_000.0


def test_forecast_series_falls_back_to_dow_moving_average_when_sarimax_fails():
    df = _make_daily_df(60, base=180_000.0)
    with patch.object(fc_mod, "SARIMAX", side_effect=RuntimeError("convergence failed")):
        res = CashflowForecaster.forecast_series(df, horizon_days=14)

    assert res["status"] == "ok"
    assert res["model_used"] == "DayOfWeek_MovingAverage_Fallback"
    assert len(res["daily_forecast"]) == 14
    # Cuối tuần phải dự báo cao hơn ngày thường vì fallback nhận biết thứ trong tuần
    weekday_preds = [
        r["predicted_amount"]
        for r in res["daily_forecast"]
        if date.fromisoformat(r["forecast_date"]).weekday() < 5
    ]
    weekend_preds = [
        r["predicted_amount"]
        for r in res["daily_forecast"]
        if date.fromisoformat(r["forecast_date"]).weekday() >= 5
    ]
    assert np.mean(weekend_preds) > np.mean(weekday_preds)


def test_monthly_backtest_is_strictly_causal_no_future_leakage():
    """
    Thay đổi dữ liệu của tháng cuối cùng KHÔNG được làm thay đổi dự báo của các tháng backtest trước đó.
    """
    df_base = _make_daily_df(n_days=280, start=date(2026, 1, 1), base=200_000.0)
    eval_base = CashflowForecaster._evaluate_monthly_mape(df_base)
    assert eval_base["evaluation_status"] == "ok"
    assert eval_base["backtest_months"] == 3
    assert eval_base["kpi_passed"] is True
    assert eval_base["mape_pct"] < 15.0
    assert eval_base["mae"] >= 0.0
    assert eval_base["rmse"] >= eval_base["mae"]

    # Biến đổi mạnh dữ liệu tháng cuối cùng (tháng backtest thứ 3)
    df_perturbed = df_base.copy()
    last_full_month = eval_base["backtest_details"][-1]["month"]
    mask_last = pd.to_datetime(df_perturbed["full_date"]).dt.to_period("M").astype(str) == last_full_month
    df_perturbed.loc[mask_last, "regular_expense"] *= 5.0

    eval_perturbed = CashflowForecaster._evaluate_monthly_mape(df_perturbed)
    # Dự báo cho tháng 1 và tháng 2 trong backtest phải hoàn toàn bất biến (chứng minh không rò rỉ tương lai)
    for idx in (0, 1):
        assert (
            eval_perturbed["backtest_details"][idx]["predicted_expense"]
            == eval_base["backtest_details"][idx]["predicted_expense"]
        )
    # Ngay cả dự báo cho chính tháng cuối cũng chỉ dùng dữ liệu < tháng cuối nên predicted_expense phải giữ nguyên
    assert (
        eval_perturbed["backtest_details"][2]["predicted_expense"]
        == eval_base["backtest_details"][2]["predicted_expense"]
    )
    assert (
        eval_perturbed["backtest_details"][2]["actual_expense"]
        != eval_base["backtest_details"][2]["actual_expense"]
    )


def test_monthly_backtest_handles_zero_actual_month_safely():
    df = _make_daily_df(n_days=250, start=date(2026, 1, 1), base=200_000.0)
    # Đặt toàn bộ tháng 2026-08 bằng 0 để kiểm tra không chia cho 0 hoặc nổ MAPE
    mask = pd.to_datetime(df["full_date"]).dt.to_period("M").astype(str) == "2026-08"
    df.loc[mask, "regular_expense"] = 0.0

    ev = CashflowForecaster._evaluate_monthly_mape(df)
    assert ev["evaluation_status"] == "ok"
    assert np.isfinite(ev["mape_pct"])
    assert np.isfinite(ev["smape_pct"])
    aug_row = [r for r in ev["backtest_details"] if r["month"] == "2026-08"]
    if aug_row:
        assert aug_row[0]["ape_pct"] is None
        assert aug_row[0]["smape_pct"] == 200.0
