import json
import math
import os
import time
import warnings
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sqlalchemy import text
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from statsmodels.tsa.statespace.sarimax import SARIMAX

from api.dependencies import get_db_session

warnings.filterwarnings("ignore")

MODEL_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models")
FORECAST_EVAL_PATH = os.path.join(MODEL_DIR, "forecast_eval.json")


class CashflowForecaster:
    """
    Mô hình dự báo dòng tiền chuỗi thời gian (Time-Series Cashflow Forecaster):
    - Dự báo chi tiêu theo ngày (mặc định 30 ngày) bằng SARIMAX/ARIMA (chu kỳ 7 ngày theo tuần) kèm dải tin cậy 95%.
    - Tự động chuyển sang mô hình đơn giản hoặc fallback trung bình động theo thứ trong tuần khi dữ liệu ngắn,
      bất biến hoặc SARIMAX không hội tụ ổn định.
    - Đánh giá sai số dự báo tổng chi tiêu tháng bằng walk-forward backtest (MAPE < 15%, kèm sMAPE, MAE, RMSE).
    - Ghi trực tiếp kết quả dự báo vào bảng PostgreSQL `ai_spending_forecast` theo từng `user_id`.
    """

    MODEL_VERSION = "SARIMAX_ARIMA_v1.1"
    MIN_HISTORY_DAYS = 14
    MIN_SEASONAL_HISTORY_DAYS = 28
    MAX_HORIZON_DAYS = 365
    WINSORIZE_PERCENTILE = 95.0
    KPI_TARGET_MAPE_PCT = 15.0

    @staticmethod
    def _validate_user_id(user_id: int) -> None:
        if user_id is None or isinstance(user_id, bool) or not isinstance(user_id, int) or user_id <= 0:
            raise ValueError("user_id phải là số nguyên dương hợp lệ.")

    @classmethod
    def _validate_horizon_days(cls, horizon_days: int) -> None:
        if (
            horizon_days is None
            or isinstance(horizon_days, bool)
            or not isinstance(horizon_days, int)
            or horizon_days <= 0
            or horizon_days > cls.MAX_HORIZON_DAYS
        ):
            raise ValueError(f"horizon_days phải là số nguyên trong khoảng 1..{cls.MAX_HORIZON_DAYS}.")

    @staticmethod
    def _sanitize_numeric(series: pd.Series) -> pd.Series:
        vals = pd.to_numeric(series, errors="coerce").astype(float)
        vals = vals.replace([np.inf, -np.inf], np.nan).fillna(0.0)
        return vals.clip(lower=0.0)

    @classmethod
    def prepare_daily_series(cls, raw_df: Optional[pd.DataFrame]) -> pd.DataFrame:
        """
        Chuẩn hóa chuỗi chi tiêu theo ngày:
        - Loại bỏ ngày không hợp lệ (NaT), làm sạch NaN/Inf/âm.
        - Gộp các bản ghi trùng ngày, sắp xếp tăng dần theo thời gian.
        - Lấp đầy các ngày không có giao dịch bằng 0.0 để tạo chuỗi liên tục tần suất ngày.
        """
        empty_cols = ["full_date", "daily_expense", "regular_expense"]
        if raw_df is None or len(raw_df) == 0:
            return pd.DataFrame(columns=empty_cols)

        df = raw_df.copy()
        if "full_date" not in df.columns:
            raise ValueError("Thiếu cột bắt buộc 'full_date' trong dữ liệu chuỗi thời gian.")

        df["full_date"] = pd.to_datetime(df["full_date"], errors="coerce").dt.normalize()
        df = df.dropna(subset=["full_date"])
        if df.empty:
            return pd.DataFrame(columns=empty_cols)

        if "regular_expense" not in df.columns and "daily_expense" in df.columns:
            df["regular_expense"] = df["daily_expense"]
        elif "daily_expense" not in df.columns and "regular_expense" in df.columns:
            df["daily_expense"] = df["regular_expense"]
        elif "daily_expense" not in df.columns and "regular_expense" not in df.columns:
            raise ValueError("Cần ít nhất một cột 'regular_expense' hoặc 'daily_expense'.")

        df["daily_expense"] = cls._sanitize_numeric(df["daily_expense"])
        df["regular_expense"] = cls._sanitize_numeric(df["regular_expense"])

        grouped = (
            df.groupby("full_date", as_index=True)[["daily_expense", "regular_expense"]]
            .sum()
            .sort_index()
        )
        full_idx = pd.date_range(grouped.index.min(), grouped.index.max(), freq="D")
        continuous = grouped.reindex(full_idx, fill_value=0.0).reset_index()
        continuous.rename(columns={"index": "full_date"}, inplace=True)
        return continuous

    def _load_daily_expense_series(self, db, user_id: int) -> pd.DataFrame:
        rows = db.execute(
            text("""
                SELECT
                    d.full_date,
                    SUM(ABS(f.amount))::FLOAT AS daily_expense,
                    SUM(CASE WHEN f.is_anomaly = FALSE THEN ABS(f.amount) ELSE 0 END)::FLOAT AS regular_expense
                FROM fact_transactions f
                JOIN dim_date d ON f.date_id = d.date_id
                WHERE f.user_id = :uid
                  AND f.direction = 'EXPENSE'
                  AND f.is_internal_transfer = FALSE
                GROUP BY d.full_date
                ORDER BY d.full_date
            """),
            {"uid": user_id},
        ).mappings().all()

        if not rows:
            return pd.DataFrame(columns=["full_date", "daily_expense", "regular_expense"])

        return self.prepare_daily_series(pd.DataFrame([dict(r) for r in rows]))

    @classmethod
    def _evaluate_monthly_mape(cls, daily_df: pd.DataFrame) -> Dict[str, Any]:
        """
        Kiểm thử ngược nhân quả (Walk-forward Backtest) trên chuỗi tổng chi tiêu các tháng đầy đủ.
        Ở mỗi bước t, mô hình chỉ học trên lịch sử < t để tránh rò rỉ dữ liệu tương lai (data leakage).
        Trả về MAPE (KPI < 15%) cùng các chỉ số bổ sung: sMAPE, MAE, RMSE.
        """
        clean_df = cls.prepare_daily_series(daily_df)
        if clean_df.empty:
            return {
                "evaluation_status": "insufficient_months",
                "months_available": 0,
                "mape_pct": 0.0,
                "smape_pct": 0.0,
                "mae": 0.0,
                "rmse": 0.0,
                "kpi_target_mape_pct": cls.KPI_TARGET_MAPE_PCT,
                "kpi_passed": False,
                "backtest_details": [],
            }

        df = clean_df.copy()
        df["year_month"] = df["full_date"].dt.to_period("M")

        # Chỉ giữ các tháng có đủ >= 25 ngày dữ liệu (loại bỏ tháng đầu/cuối thiếu ngày)
        month_days = df.groupby("year_month")["full_date"].count()
        full_months = month_days[month_days >= 25].index

        monthly = (
            df[df["year_month"].isin(full_months)]
            .groupby("year_month")["regular_expense"]
            .sum()
            .sort_index()
        )

        if len(monthly) < 6:
            return {
                "evaluation_status": "insufficient_months",
                "months_available": int(len(monthly)),
                "mape_pct": 0.0,
                "smape_pct": 0.0,
                "mae": 0.0,
                "rmse": 0.0,
                "kpi_target_mape_pct": cls.KPI_TARGET_MAPE_PCT,
                "kpi_passed": False,
                "backtest_details": [],
            }

        # Backtest 1-step-ahead trên tối đa 3 tháng gần nhất (chỉ dùng dữ liệu quá khứ < i)
        eval_horizon = min(3, len(monthly) - 5)
        backtest_details: List[Dict[str, Any]] = []
        abs_pct_errors: List[float] = []
        smape_errors: List[float] = []
        abs_errors: List[float] = []
        sq_errors: List[float] = []

        values = monthly.values.astype(float)
        periods = [str(p) for p in monthly.index]

        for i in range(len(values) - eval_horizon, len(values)):
            train_series = values[:i]
            actual = float(values[i])

            pred: Optional[float] = None
            if not np.allclose(train_series, train_series[0]):
                try:
                    model = ExponentialSmoothing(train_series, trend=None, seasonal=None).fit(optimized=True)
                    candidate = float(model.forecast(1)[0])
                    if math.isfinite(candidate):
                        pred = max(0.0, candidate)
                except Exception:
                    pred = None

            if pred is None:
                pred = max(0.0, float(np.mean(train_series[-3:])))

            abs_err = abs(actual - pred)
            abs_errors.append(abs_err)
            sq_errors.append((actual - pred) ** 2)

            denom_smape = abs(actual) + abs(pred)
            smape_val = (2.0 * abs_err / denom_smape * 100.0) if denom_smape > 0 else 0.0
            smape_errors.append(smape_val)

            if actual > 0:
                ape = (abs_err / actual) * 100.0
                abs_pct_errors.append(ape)
                ape_out: Optional[float] = round(ape, 2)
            else:
                ape_out = None

            backtest_details.append(
                {
                    "month": periods[i],
                    "actual_expense": round(actual, 0),
                    "predicted_expense": round(pred, 0),
                    "abs_error": round(abs_err, 0),
                    "ape_pct": ape_out,
                    "smape_pct": round(smape_val, 2),
                }
            )

        mae = round(float(np.mean(abs_errors)), 0)
        rmse = round(float(np.sqrt(np.mean(sq_errors))), 0)
        smape_pct = round(float(np.mean(smape_errors)), 2)

        if abs_pct_errors:
            mape_pct = round(float(np.mean(abs_pct_errors)), 2)
            kpi_passed = mape_pct < cls.KPI_TARGET_MAPE_PCT
            eval_status = "ok"
        else:
            mape_pct = 0.0
            kpi_passed = False
            eval_status = "no_positive_actuals"

        return {
            "evaluation_status": eval_status,
            "months_available": int(len(monthly)),
            "backtest_months": eval_horizon,
            "mape_pct": mape_pct,
            "smape_pct": smape_pct,
            "mae": mae,
            "rmse": rmse,
            "kpi_target_mape_pct": cls.KPI_TARGET_MAPE_PCT,
            "kpi_passed": kpi_passed,
            "backtest_details": backtest_details,
        }

    @staticmethod
    def _day_of_week_fallback(
        dates: pd.Series,
        y_train: np.ndarray,
        future_dates: List[date],
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Fallback trung bình động theo thứ trong tuần (tối đa 56 ngày gần nhất), có fallback toàn cục."""
        recent_n = min(len(y_train), 56)
        recent_dates = pd.to_datetime(dates.iloc[-recent_n:])
        recent_vals = y_train[-recent_n:]

        global_window = y_train[-min(len(y_train), 30):]
        global_mean = max(0.0, float(np.mean(global_window)))
        global_std = float(np.std(global_window, ddof=1)) if len(global_window) > 1 else 0.0

        dow_stats: Dict[int, Tuple[float, float]] = {}
        weekdays = recent_dates.dt.weekday.values
        for dow in range(7):
            vals = recent_vals[weekdays == dow]
            if len(vals) >= 2:
                dow_stats[dow] = (max(0.0, float(np.mean(vals))), float(np.std(vals, ddof=1)))
            elif len(vals) == 1:
                dow_stats[dow] = (max(0.0, float(vals[0])), global_std)
            else:
                dow_stats[dow] = (global_mean, global_std)

        mean_pred = np.zeros(len(future_dates), dtype=float)
        lower = np.zeros(len(future_dates), dtype=float)
        upper = np.zeros(len(future_dates), dtype=float)

        for idx, f_date in enumerate(future_dates):
            m, s = dow_stats[f_date.weekday()]
            mean_pred[idx] = m
            lower[idx] = max(0.0, m - 1.96 * s)
            upper[idx] = max(m, m + 1.96 * s)

        return mean_pred, lower, upper

    @classmethod
    def forecast_series(
        cls,
        daily_df: pd.DataFrame,
        horizon_days: int = 30,
        fixed_day_avg: Optional[Dict[int, float]] = None,
    ) -> Dict[str, Any]:
        """
        Hàm dự báo thuần túy trên DataFrame chuỗi chi tiêu theo ngày (không phụ thuộc DB),
        phục vụ cả luồng production và kiểm thử / đánh giá ngoại tuyến.
        """
        cls._validate_horizon_days(horizon_days)
        clean_df = cls.prepare_daily_series(daily_df)
        if len(clean_df) < cls.MIN_HISTORY_DAYS:
            return {
                "status": "insufficient_data",
                "history_days": int(len(clean_df)),
                "message": f"Cần tối thiểu {cls.MIN_HISTORY_DAYS} ngày lịch sử để dự báo.",
            }

        mape_eval = cls._evaluate_monthly_mape(clean_df)

        clean_fixed: Dict[int, float] = {}
        if fixed_day_avg:
            for day_num, amt in fixed_day_avg.items():
                try:
                    d_int = int(day_num)
                    a_val = float(amt)
                    if 1 <= d_int <= 31 and math.isfinite(a_val) and a_val > 0:
                        clean_fixed[d_int] = a_val
                except (TypeError, ValueError):
                    continue

        # Tách thành phần chi cố định định kỳ khỏi chuỗi nền trước khi khớp SARIMAX để tránh tính trùng (double-counting)
        series = clean_df["regular_expense"].copy()
        if clean_fixed:
            fixed_deduction = clean_df["full_date"].dt.day.map(lambda d: clean_fixed.get(int(d), 0.0))
            series = (series - fixed_deduction).clip(lower=0.0)

        # Làm mượt các điểm đột biến bất thường (> phân vị 95% của các ngày có chi tiêu > 0)
        positive_days = series[series > 0]
        cap_val = float(np.percentile(positive_days, cls.WINSORIZE_PERCENTILE)) if len(positive_days) > 0 else 0.0
        y_train = series.clip(lower=0.0, upper=cap_val).values.astype(float)

        last_date = clean_df["full_date"].max().date()
        future_dates = [last_date + timedelta(days=i + 1) for i in range(horizon_days)]

        model_used: str
        if np.allclose(y_train, y_train[0]):
            const_val = max(0.0, float(y_train[0]))
            mean_pred = np.full(horizon_days, const_val, dtype=float)
            lower = np.full(horizon_days, const_val, dtype=float)
            upper = np.full(horizon_days, const_val, dtype=float)
            model_used = "Constant_Series"
        else:
            use_seasonal = len(y_train) >= cls.MIN_SEASONAL_HISTORY_DAYS
            sarimax_ok = False
            mean_pred = np.zeros(horizon_days, dtype=float)
            lower = np.zeros(horizon_days, dtype=float)
            upper = np.zeros(horizon_days, dtype=float)

            try:
                if use_seasonal:
                    model = SARIMAX(
                        y_train,
                        order=(1, 0, 1),
                        seasonal_order=(1, 0, 0, 7),
                        enforce_stationarity=False,
                        enforce_invertibility=False,
                    )
                    candidate_name = "SARIMAX(1,0,1)(1,0,0,7)"
                else:
                    model = SARIMAX(
                        y_train,
                        order=(1, 0, 0),
                        enforce_stationarity=False,
                        enforce_invertibility=False,
                    )
                    candidate_name = "SARIMAX(1,0,0)"

                fitted = model.fit(disp=False)
                fc = fitted.get_forecast(steps=horizon_days)
                raw_mean = np.asarray(fc.predicted_mean, dtype=float)
                raw_ci = np.asarray(fc.conf_int(alpha=0.05), dtype=float)

                # Kiểm tra tính hữu hạn và chống bùng nổ biên độ bất ổn
                max_train = float(np.max(y_train))
                explosion_cap = max(5.0 * max_train, 1.0)
                if (
                    np.all(np.isfinite(raw_mean))
                    and np.all(np.isfinite(raw_ci))
                    and float(np.max(np.abs(raw_mean))) <= explosion_cap
                ):
                    mean_pred = np.maximum(raw_mean, 0.0)
                    lower = np.clip(raw_ci[:, 0], 0.0, mean_pred)
                    upper = np.maximum(raw_ci[:, 1], mean_pred)
                    model_used = candidate_name
                    sarimax_ok = True
            except Exception:
                sarimax_ok = False

            if not sarimax_ok:
                mean_pred, lower, upper = cls._day_of_week_fallback(clean_df["full_date"], y_train, future_dates)
                model_used = "DayOfWeek_MovingAverage_Fallback"

        forecast_rows: List[Dict[str, Any]] = []
        for idx, f_date in enumerate(future_dates):
            base_pred = max(0.0, float(mean_pred[idx]))
            base_low = max(0.0, min(float(lower[idx]), base_pred))
            base_high = max(base_pred, float(upper[idx]))

            extra_fixed = clean_fixed.get(f_date.day, 0.0)
            pred_val = round(base_pred + extra_fixed, 0)
            low_val = round(max(0.0, base_low + extra_fixed * 0.9), 0)
            high_val = round(base_high + extra_fixed * 1.1, 0)

            # Đảm bảo bất biến dải tin cậy: 0 <= lower_bound <= predicted_amount <= upper_bound
            low_val = min(low_val, pred_val)
            high_val = max(high_val, pred_val)

            forecast_rows.append(
                {
                    "forecast_date": f_date.isoformat(),
                    "predicted_amount": pred_val,
                    "lower_bound": low_val,
                    "upper_bound": high_val,
                }
            )

        total_pred = round(sum(r["predicted_amount"] for r in forecast_rows), 0)
        return {
            "status": "ok",
            "model_version": cls.MODEL_VERSION,
            "model_used": model_used,
            "history_days": int(len(clean_df)),
            "horizon_days": horizon_days,
            "forecast_start": future_dates[0].isoformat(),
            "forecast_end": future_dates[-1].isoformat(),
            "total_predicted_30d_expense": total_pred,
            "avg_daily_predicted_expense": round(total_pred / horizon_days, 0),
            "evaluation": mape_eval,
            "daily_forecast": forecast_rows,
        }

    def run_forecast(self, user_id: int, horizon_days: int = 30, persist: bool = True) -> Dict[str, Any]:
        """Huấn luyện SARIMAX trên dữ liệu hàng ngày của từng user_id, dự báo và ghi vào ai_spending_forecast."""
        self._validate_user_id(user_id)
        self._validate_horizon_days(horizon_days)

        t0 = time.time()
        started_at = datetime.now()

        with get_db_session() as db:
            daily_df = self._load_daily_expense_series(db, user_id=user_id)
            if len(daily_df) < self.MIN_HISTORY_DAYS:
                return {
                    "status": "insufficient_data",
                    "user_id": user_id,
                    "message": f"Cần tối thiểu {self.MIN_HISTORY_DAYS} ngày lịch sử để dự báo.",
                }

            fixed_day_avg = self._estimate_fixed_day_expenses(db, user_id=user_id)
            fc_result = self.forecast_series(
                daily_df=daily_df,
                horizon_days=horizon_days,
                fixed_day_avg=fixed_day_avg,
            )
            forecast_rows = fc_result["daily_forecast"]
            start_date = date.fromisoformat(fc_result["forecast_start"])

            if persist:
                # Chỉ làm mới các dự báo cũ của đúng user_id để không ghi đè dữ liệu người dùng khác
                db.execute(
                    text("DELETE FROM ai_spending_forecast WHERE user_id = :uid AND forecast_date >= :start_date"),
                    {"uid": user_id, "start_date": start_date},
                )
                run_ts = datetime.now()
                for row in forecast_rows:
                    db.execute(
                        text("""
                            INSERT INTO ai_spending_forecast (
                                user_id, forecast_date, category_id, predicted_amount,
                                lower_bound, upper_bound, model_version, run_date
                            ) VALUES (
                                :uid, :f_date, NULL, :pred, :low, :high, :ver, :run_ts
                            )
                        """),
                        {
                            "uid": user_id,
                            "f_date": row["forecast_date"],
                            "pred": row["predicted_amount"],
                            "low": row["lower_bound"],
                            "high": row["upper_bound"],
                            "ver": self.MODEL_VERSION,
                            "run_ts": run_ts,
                        },
                    )

                duration = round(time.time() - t0, 2)
                db.execute(
                    text("""
                        INSERT INTO pipeline_execution_logs (
                            pipeline_name, status, records_processed, records_failed,
                            duration_seconds, started_at, finished_at
                        ) VALUES (
                            'AI_Cashflow_Forecast', 'SUCCESS', :proc, 0, :dur, :start_at, :end_at
                        )
                    """),
                    {
                        "proc": len(forecast_rows),
                        "dur": duration,
                        "start_at": started_at,
                        "end_at": datetime.now(),
                    },
                )

        return {
            "model_version": self.MODEL_VERSION,
            "model_used": fc_result["model_used"],
            "user_id": user_id,
            "run_date": datetime.now().isoformat(),
            "horizon_days": horizon_days,
            "forecast_start": fc_result["forecast_start"],
            "forecast_end": fc_result["forecast_end"],
            "total_predicted_30d_expense": fc_result["total_predicted_30d_expense"],
            "avg_daily_predicted_expense": fc_result["avg_daily_predicted_expense"],
            "persisted_to_db": persist,
            "duration_seconds": round(time.time() - t0, 2),
            "evaluation": fc_result["evaluation"],
            "daily_forecast": forecast_rows,
        }

    @staticmethod
    def _estimate_fixed_day_expenses(db, user_id: int) -> Dict[int, float]:
        """Nhận diện các khoản chi cố định lặp lại theo ngày cố định trong tháng của đúng user_id."""
        rows = db.execute(
            text("""
                SELECT d.day, AVG(ABS(f.amount))::FLOAT AS avg_amt, COUNT(DISTINCT d.month) AS month_cnt
                FROM fact_transactions f
                JOIN dim_date d ON f.date_id = d.date_id
                WHERE f.user_id = :uid
                  AND f.category_id IN (2, 3, 10)
                  AND f.direction = 'EXPENSE'
                  AND f.is_internal_transfer = FALSE
                GROUP BY d.day
                HAVING COUNT(DISTINCT d.month) >= 3
            """),
            {"uid": user_id},
        ).fetchall()
        result: Dict[int, float] = {}
        for r in rows:
            try:
                day_num = int(r[0])
                avg_amt = float(r[1])
                if 1 <= day_num <= 31 and math.isfinite(avg_amt) and avg_amt > 0:
                    result[day_num] = avg_amt
            except (TypeError, ValueError):
                continue
        return result

    @staticmethod
    def load_evaluation_report():
        if os.path.exists(FORECAST_EVAL_PATH):
            with open(FORECAST_EVAL_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        return None
