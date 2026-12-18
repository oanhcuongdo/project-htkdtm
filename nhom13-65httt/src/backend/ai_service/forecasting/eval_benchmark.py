"""
Benchmark đánh giá tái lập (reproducible, offline, không kết nối DB) cho:
1. CashflowForecaster (dự báo chi tiêu 30 ngày & backtest tổng chi tiêu tháng).
2. So sánh với các baseline chuẩn (Naive_Last_7d_Mean, Seasonal_Naive_7d, Moving_Average_30d,
   Naive_Last_Month, Moving_Average_3m) theo cơ chế walk-forward nhân quả (không data leakage).
3. Kiểm chứng ma trận kịch bản nghiệp vụ của BurnRateAnalyzer.

Lưu ý: Toàn bộ chuỗi thời gian là dữ liệu GIẢ LẬP (synthetic, cố định seed=42), không chứa dữ liệu
tài chính cá nhân thật và không đại diện cho số liệu production.
"""

from __future__ import annotations

import argparse
import json
from datetime import date, timedelta
from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd

from ai_service.forecasting.burn_rate_analyzer import BurnRateAnalyzer
from ai_service.forecasting.prophet_forecaster import CashflowForecaster


FIXED_BILLS: Dict[int, float] = {
    2: 4_500_000.0,   # Tiền nhà cố định ngày mùng 2
    6: 2_000_000.0,   # Trích tiết kiệm định kỳ ngày mùng 6
    12: 950_000.0,    # Điện nước & internet ngày 12
}


def generate_synthetic_expense_series(
    seed: int = 42,
    start_date: date = date(2026, 1, 1),
    n_days: int = 304,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Sinh chuỗi chi tiêu giả lập theo ngày (mặc định 10 tháng đầy đủ: 2026-01-01 .. 2026-10-31):
    - Chi tiêu biến đổi theo thứ trong tuần (cuối tuần cao hơn ngày thường) + nhiễu ngẫu nhiên.
    - ~10% ngày không phát sinh chi tiêu biến đổi (0 VND).
    - 3 khoản chi cố định định kỳ theo ngày trong tháng (ngày 2, 6, 12).
    - 3 ngày đột biến bất thường (anomaly spikes) để kiểm chứng khả năng chịu ngoại lệ.

    Trả về:
    - daily_df: gồm `full_date`, `daily_expense`, `regular_expense` (tổng biến đổi + cố định không anomaly),
      `variable_expense`, `fixed_expense`.
    - fixed_tx_df: các giao dịch cố định theo ngày để ước lượng `fixed_day_avg` thuần nhân quả theo cutoff.
    """
    rng = np.random.default_rng(seed)
    anomaly_days = {45: 7_500_000.0, 130: 9_000_000.0, 225: 6_500_000.0}

    rows: List[Dict[str, Any]] = []
    fixed_rows: List[Dict[str, Any]] = []

    for i in range(n_days):
        d = start_date + timedelta(days=i)
        is_zero_day = rng.random() < 0.10
        if is_zero_day:
            var_amt = 0.0
        else:
            base = 185_000.0
            weekend_lift = 115_000.0 if d.weekday() >= 5 else 0.0
            payday_lift = 40_000.0 if 1 <= d.day <= 7 else 0.0
            noise = float(rng.normal(0.0, 32_000.0))
            var_amt = max(25_000.0, round(base + weekend_lift + payday_lift + noise, 0))

        fixed_amt = 0.0
        if d.day in FIXED_BILLS:
            jitter = float(rng.normal(0.0, 30_000.0)) if d.day == 12 else 0.0
            fixed_amt = max(0.0, round(FIXED_BILLS[d.day] + jitter, 0))
            fixed_rows.append({"full_date": d, "day": d.day, "month": d.month, "amount": fixed_amt})

        anomaly_amt = anomaly_days.get(i, 0.0)
        regular_total = var_amt + fixed_amt
        daily_total = regular_total + anomaly_amt

        rows.append(
            {
                "full_date": pd.Timestamp(d),
                "variable_expense": var_amt,
                "fixed_expense": fixed_amt,
                "regular_expense": regular_total,
                "daily_expense": daily_total,
            }
        )

    return pd.DataFrame(rows), pd.DataFrame(fixed_rows)


def _compute_regression_metrics(actual: np.ndarray, pred: np.ndarray) -> Dict[str, float]:
    actual = np.asarray(actual, dtype=float)
    pred = np.maximum(np.asarray(pred, dtype=float), 0.0)
    abs_err = np.abs(actual - pred)
    mae = float(np.mean(abs_err))
    rmse = float(np.sqrt(np.mean((actual - pred) ** 2)))
    denom = np.abs(actual) + np.abs(pred)
    smape_terms = np.where(denom > 0, 2.0 * abs_err / denom * 100.0, 0.0)
    smape = float(np.mean(smape_terms))

    sum_actual = float(np.sum(actual))
    sum_pred = float(np.sum(pred))
    total_abs_err = abs(sum_actual - sum_pred)
    total_mape = (total_abs_err / sum_actual * 100.0) if sum_actual > 0 else 0.0
    return {
        "daily_mae": round(mae, 0),
        "daily_rmse": round(rmse, 0),
        "daily_smape_pct": round(smape, 2),
        "total_30d_abs_error": round(total_abs_err, 0),
        "total_30d_mape_pct": round(total_mape, 2),
    }


def _estimate_causal_fixed_day_avg(fixed_tx_df: pd.DataFrame, cutoff: pd.Timestamp) -> Dict[int, float]:
    """Ước lượng khoản chi cố định theo ngày CHỈ từ dữ liệu quá khứ <= cutoff (chống data leakage)."""
    hist = fixed_tx_df[pd.to_datetime(fixed_tx_df["full_date"]) <= cutoff]
    if hist.empty:
        return {}
    result: Dict[int, float] = {}
    for day_num, grp in hist.groupby("day"):
        if grp["month"].nunique() >= 3:
            result[int(day_num)] = float(grp["amount"].mean())
    return result


def evaluate_daily_walk_forward(
    daily_df: pd.DataFrame,
    fixed_tx_df: pd.DataFrame,
    horizon_days: int = 30,
) -> Dict[str, Any]:
    """
    So sánh 4 mô hình trên 3 cửa sổ walk-forward 30 ngày không chồng lấn rò rỉ tương lai.
    """
    cutoffs = [
        pd.Timestamp("2026-07-31"),
        pd.Timestamp("2026-08-31"),
        pd.Timestamp("2026-09-30"),
    ]

    per_model_folds: Dict[str, List[Dict[str, Any]]] = {
        "Naive_Last_7d_Mean": [],
        "Seasonal_Naive_7d": [],
        "Moving_Average_30d": [],
        "CashflowForecaster_SARIMAX": [],
    }
    ci_coverages: List[float] = []

    for cutoff in cutoffs:
        train_df = daily_df[daily_df["full_date"] <= cutoff].copy()
        test_df = daily_df[
            (daily_df["full_date"] > cutoff)
            & (daily_df["full_date"] <= cutoff + pd.Timedelta(days=horizon_days))
        ].copy()
        if len(test_df) < horizon_days:
            continue

        actual = test_df["regular_expense"].values.astype(float)
        train_vals = train_df["regular_expense"].values.astype(float)

        # 1. Baseline: Naive Last 7d Mean
        pred_n7 = np.full(horizon_days, float(np.mean(train_vals[-7:])))
        per_model_folds["Naive_Last_7d_Mean"].append(
            {"cutoff": cutoff.strftime("%Y-%m-%d"), **_compute_regression_metrics(actual, pred_n7)}
        )

        # 2. Baseline: Seasonal Naive (lặp lại đúng 7 ngày gần nhất)
        last_7 = train_vals[-7:]
        pred_s7 = np.resize(last_7, horizon_days)
        per_model_folds["Seasonal_Naive_7d"].append(
            {"cutoff": cutoff.strftime("%Y-%m-%d"), **_compute_regression_metrics(actual, pred_s7)}
        )

        # 3. Baseline: Moving Average 30d
        pred_ma30 = np.full(horizon_days, float(np.mean(train_vals[-30:])))
        per_model_folds["Moving_Average_30d"].append(
            {"cutoff": cutoff.strftime("%Y-%m-%d"), **_compute_regression_metrics(actual, pred_ma30)}
        )

        # 4. CashflowForecaster (SARIMAX + winsorization + causal fixed-day overlay)
        # Để không cộng trùng fixed_expense vào chuỗi nền, truyền chuỗi biến đổi khi có fixed_day_avg
        causal_fixed = _estimate_causal_fixed_day_avg(fixed_tx_df, cutoff)
        train_for_fc = train_df[["full_date", "daily_expense", "regular_expense"]].copy()
        fc_res = CashflowForecaster.forecast_series(
            daily_df=train_for_fc,
            horizon_days=horizon_days,
            fixed_day_avg=causal_fixed,
        )
        fc_rows = fc_res["daily_forecast"]
        pred_fc = np.array([r["predicted_amount"] for r in fc_rows], dtype=float)
        low_fc = np.array([r["lower_bound"] for r in fc_rows], dtype=float)
        high_fc = np.array([r["upper_bound"] for r in fc_rows], dtype=float)

        cov = float(np.mean((actual >= low_fc) & (actual <= high_fc)) * 100.0)
        ci_coverages.append(cov)

        per_model_folds["CashflowForecaster_SARIMAX"].append(
            {
                "cutoff": cutoff.strftime("%Y-%m-%d"),
                "model_used": fc_res["model_used"],
                "ci_95_coverage_pct": round(cov, 2),
                **_compute_regression_metrics(actual, pred_fc),
            }
        )

    summary: Dict[str, Any] = {}
    for name, folds in per_model_folds.items():
        summary[name] = {
            "folds": len(folds),
            "avg_daily_mae": round(float(np.mean([f["daily_mae"] for f in folds])), 0),
            "avg_daily_rmse": round(float(np.mean([f["daily_rmse"] for f in folds])), 0),
            "avg_daily_smape_pct": round(float(np.mean([f["daily_smape_pct"] for f in folds])), 2),
            "avg_total_30d_mape_pct": round(float(np.mean([f["total_30d_mape_pct"] for f in folds])), 2),
            "fold_details": folds,
        }
        if name == "CashflowForecaster_SARIMAX":
            summary[name]["avg_ci_95_coverage_pct"] = round(float(np.mean(ci_coverages)), 2)

    return {
        "horizon_days": horizon_days,
        "cutoffs": [c.strftime("%Y-%m-%d") for c in cutoffs],
        "models": summary,
    }


def evaluate_monthly_baselines(daily_df: pd.DataFrame) -> Dict[str, Any]:
    """
    So sánh walk-forward tổng chi tiêu tháng giữa CashflowForecaster (ExponentialSmoothing)
    với 2 baseline: Naive_Last_Month và Moving_Average_3m.
    """
    fc_monthly = CashflowForecaster._evaluate_monthly_mape(daily_df)

    df = CashflowForecaster.prepare_daily_series(daily_df)
    df["year_month"] = df["full_date"].dt.to_period("M")
    month_days = df.groupby("year_month")["full_date"].count()
    full_months = month_days[month_days >= 25].index
    monthly = (
        df[df["year_month"].isin(full_months)]
        .groupby("year_month")["regular_expense"]
        .sum()
        .sort_index()
    )
    values = monthly.values.astype(float)
    eval_horizon = min(3, len(monthly) - 5)

    def _eval_baseline(pred_fn) -> Dict[str, Any]:
        apes, aes, ses = [], [], []
        for i in range(len(values) - eval_horizon, len(values)):
            actual = float(values[i])
            pred = max(0.0, float(pred_fn(values[:i])))
            ae = abs(actual - pred)
            aes.append(ae)
            ses.append((actual - pred) ** 2)
            if actual > 0:
                apes.append(ae / actual * 100.0)
        mape = round(float(np.mean(apes)), 2) if apes else 0.0
        return {
            "mape_pct": mape,
            "mae": round(float(np.mean(aes)), 0),
            "rmse": round(float(np.sqrt(np.mean(ses))), 0),
            "kpi_passed": mape < CashflowForecaster.KPI_TARGET_MAPE_PCT,
        }

    return {
        "months_available": int(len(monthly)),
        "backtest_months": eval_horizon,
        "kpi_target_mape_pct": CashflowForecaster.KPI_TARGET_MAPE_PCT,
        "CashflowForecaster_ExpSmoothing": {
            "mape_pct": fc_monthly["mape_pct"],
            "smape_pct": fc_monthly["smape_pct"],
            "mae": fc_monthly["mae"],
            "rmse": fc_monthly["rmse"],
            "kpi_passed": fc_monthly["kpi_passed"],
            "backtest_details": fc_monthly["backtest_details"],
        },
        "Naive_Last_Month": _eval_baseline(lambda hist: hist[-1]),
        "Moving_Average_3m": _eval_baseline(lambda hist: np.mean(hist[-3:])),
    }


def evaluate_burn_rate_scenarios() -> Dict[str, Any]:
    """Kiểm chứng 6 kịch bản nghiệp vụ đại diện cho BurnRateAnalyzer."""
    scenarios = [
        (
            "SAFE_HEALTHY_CASHFLOW",
            dict(user_id=101, year=2026, month=11, days_elapsed=15, mtd_income=25_000_000, mtd_expense=5_000_000, total_budget=15_000_000),
            "SAFE",
        ),
        (
            "WARNING_OVER_BUDGET_POSITIVE_BALANCE",
            dict(user_id=101, year=2026, month=11, days_elapsed=15, mtd_income=25_000_000, mtd_expense=9_000_000, total_budget=15_000_000),
            "WARNING",
        ),
        (
            "DANGER_DEFICIT_LINEAR",
            dict(user_id=101, year=2026, month=11, days_elapsed=10, mtd_income=10_000_000, mtd_expense=6_000_000, total_budget=12_000_000),
            "DANGER",
        ),
        (
            "DANGER_ZERO_INCOME",
            dict(user_id=101, year=2026, month=11, days_elapsed=10, mtd_income=0, mtd_expense=3_000_000, total_budget=12_000_000),
            "DANGER",
        ),
        (
            "SAFE_LEAP_YEAR_MONTH_COMPLETED",
            dict(user_id=101, year=2024, month=2, days_elapsed=29, mtd_income=20_000_000, mtd_expense=12_000_000, total_budget=15_000_000),
            "SAFE",
        ),
        (
            "INFO_EMPTY_PERIOD",
            dict(user_id=101, year=2026, month=11, days_elapsed=1, mtd_income=0, mtd_expense=0, total_budget=12_000_000),
            "INFO",
        ),
    ]

    results = []
    passed = 0
    for name, kwargs, expected_alert in scenarios:
        out = BurnRateAnalyzer.compute_burn_rate_metrics(**kwargs)
        ok = out["alert_level"] == expected_alert
        if ok:
            passed += 1
        results.append(
            {
                "scenario": name,
                "expected_alert": expected_alert,
                "actual_alert": out["alert_level"],
                "passed": ok,
                "projection_source": out["projection_source"],
                "projected_eom_expense": out["projected_eom_expense"],
                "projected_eom_balance": out["projected_eom_balance"],
                "days_until_income_depleted": out["days_until_income_depleted"],
            }
        )

    return {
        "total_scenarios": len(scenarios),
        "passed_scenarios": passed,
        "all_passed": passed == len(scenarios),
        "details": results,
    }


def run_benchmark(seed: int = 42) -> Dict[str, Any]:
    daily_df, fixed_tx_df = generate_synthetic_expense_series(seed=seed)
    return {
        "dataset": {
            "type": "synthetic_reproducible_benchmark",
            "disclaimer": "Dữ liệu giả lập tổng hợp (không phải dữ liệu production hoặc dữ liệu tài chính cá nhân thật).",
            "seed": seed,
            "total_days": int(len(daily_df)),
            "date_start": daily_df["full_date"].min().strftime("%Y-%m-%d"),
            "date_end": daily_df["full_date"].max().strftime("%Y-%m-%d"),
            "anomaly_days_injected": 3,
            "fixed_bill_days": sorted(FIXED_BILLS.keys()),
        },
        "daily_30d_walk_forward": evaluate_daily_walk_forward(daily_df, fixed_tx_df, horizon_days=30),
        "monthly_walk_forward": evaluate_monthly_baselines(daily_df),
        "burn_rate_scenarios": evaluate_burn_rate_scenarios(),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Chạy benchmark đánh giá Forecasting & Burn-rate trên dữ liệu giả lập.")
    parser.add_argument("--seed", type=int, default=42, help="Seed ngẫu nhiên cố định (mặc định: 42)")
    parser.add_argument("--output", type=str, default="", help="Đường dẫn file JSON đầu ra (tùy chọn)")
    args = parser.parse_args()

    report = run_benchmark(seed=args.seed)
    text_out = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(text_out + "\n")
    print(text_out)


if __name__ == "__main__":
    main()
