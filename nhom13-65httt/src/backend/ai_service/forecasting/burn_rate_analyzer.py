import calendar
import math
from typing import Any, Dict, List, Optional

from sqlalchemy import text

from api.dependencies import get_db_session


class BurnRateAnalyzer:
    """
    Phân tích tốc độ đốt ngân sách (Burn-rate) và dự phóng số dư cuối tháng theo từng user_id
    nhằm trả lời trực tiếp Câu hỏi nghiệp vụ số 4 trong Đề cương.
    """

    @staticmethod
    def _validate_user_id(user_id: int) -> None:
        if user_id is None or isinstance(user_id, bool) or not isinstance(user_id, int) or user_id <= 0:
            raise ValueError("user_id phải là số nguyên dương hợp lệ.")

    @staticmethod
    def _validate_year_month(year: Optional[int], month: Optional[int]) -> None:
        if year is None and month is None:
            return
        if year is None or month is None:
            raise ValueError("Phải truyền đồng thời cả year và month, hoặc bỏ trống cả hai.")
        if isinstance(year, bool) or not isinstance(year, int) or not (1900 <= year <= 2100):
            raise ValueError("year phải là số nguyên hợp lệ trong khoảng 1900..2100.")
        if isinstance(month, bool) or not isinstance(month, int) or not (1 <= month <= 12):
            raise ValueError("month phải là số nguyên hợp lệ trong khoảng 1..12.")

    @staticmethod
    def _safe_non_negative_float(value: Any) -> float:
        try:
            num = float(value)
        except (TypeError, ValueError):
            return 0.0
        if not math.isfinite(num) or num < 0.0:
            return 0.0
        return num

    @classmethod
    def compute_burn_rate_metrics(
        cls,
        user_id: int,
        year: int,
        month: int,
        days_elapsed: int,
        mtd_income: float,
        mtd_expense: float,
        total_budget: float,
        forecast_remaining_sum: Optional[float] = None,
        forecast_days_count: int = 0,
        over_budget_categories: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """
        Hàm tính toán Burn-rate thuần túy (không phụ thuộc DB), bảo đảm an toàn chia cho 0,
        NaN/Inf, năm nhuận, ngày cuối tháng và phân mức cảnh báo SAFE / WARNING / DANGER / INFO.
        """
        cls._validate_user_id(user_id)
        cls._validate_year_month(year, month)

        days_in_month = calendar.monthrange(year, month)[1]
        safe_elapsed = max(1, min(int(days_elapsed or 1), days_in_month))
        days_remaining = max(0, days_in_month - safe_elapsed)

        income_val = cls._safe_non_negative_float(mtd_income)
        expense_val = cls._safe_non_negative_float(mtd_expense)
        budget_val = cls._safe_non_negative_float(total_budget)

        daily_burn_rate = expense_val / max(safe_elapsed, 1)

        fc_count = max(0, int(forecast_days_count or 0))
        fc_sum_valid = (
            forecast_remaining_sum is not None
            and isinstance(forecast_remaining_sum, (int, float))
            and not isinstance(forecast_remaining_sum, bool)
            and math.isfinite(float(forecast_remaining_sum))
        )

        if days_remaining == 0:
            projected_remaining_expense = 0.0
            projection_source = "month_completed"
            forecast_days_covered = 0
            forecast_coverage_ratio = 1.0
        elif fc_count > 0 and fc_sum_valid:
            projected_remaining_expense = max(0.0, float(forecast_remaining_sum))
            projection_source = "ai_spending_forecast (SARIMAX/ARIMA)"
            forecast_days_covered = min(fc_count, days_remaining)
            forecast_coverage_ratio = round(forecast_days_covered / days_remaining, 2)
        else:
            projected_remaining_expense = daily_burn_rate * days_remaining
            projection_source = "linear_daily_burn_rate"
            forecast_days_covered = 0
            forecast_coverage_ratio = 0.0

        projected_eom_expense = round(expense_val + projected_remaining_expense, 0)
        projected_eom_balance = round(income_val - projected_eom_expense, 0)
        projected_savings_rate_pct = (
            round((projected_eom_balance * 100.0) / income_val, 2) if income_val > 0 else 0.0
        )
        budget_utilization_pct = (
            round((expense_val * 100.0) / budget_val, 2) if budget_val > 0 else 0.0
        )
        projected_budget_pct = (
            round((projected_eom_expense * 100.0) / budget_val, 2) if budget_val > 0 else 0.0
        )

        remaining_cash = max(0.0, income_val - expense_val)
        days_until_zero = int(remaining_cash / daily_burn_rate) if daily_burn_rate > 0 else 999

        if income_val == 0.0 and expense_val == 0.0 and projected_eom_expense == 0.0:
            alert_level = "INFO"
            advice = (
                f"Chưa có dữ liệu thu chi trong tháng {month:02d}/{year}. "
                f"Hãy bổ sung giao dịch để hệ thống phân tích tốc độ đốt ngân sách."
            )
        elif projected_eom_balance < 0:
            alert_level = "DANGER"
            advice = (
                f"Cảnh báo thâm hụt! Với tốc độ chi {daily_burn_rate:,.0f} VND/ngày, bạn dự kiến âm "
                f"{abs(projected_eom_balance):,.0f} VND vào cuối tháng {month:02d}/{year}. "
                f"Cần cắt giảm ngay các danh mục Linh hoạt (Mua sắm, Giải trí)."
            )
        elif projected_budget_pct > 100:
            alert_level = "WARNING"
            advice = (
                f"Tốc độ đốt ngân sách cao ({projected_budget_pct:.1f}% ngân sách tháng). "
                f"Số dư dự kiến cuối tháng còn {projected_eom_balance:,.0f} VND "
                f"(tỷ lệ tiết kiệm {projected_savings_rate_pct:.1f}%)."
            )
        else:
            alert_level = "SAFE"
            advice = (
                f"Sức khỏe dòng tiền tốt! Dự kiến cuối tháng {month:02d}/{year} bạn còn dư "
                f"{projected_eom_balance:,.0f} VND (tỷ lệ tiết kiệm ròng {projected_savings_rate_pct:.1f}%)."
            )

        return {
            "user_id": user_id,
            "period": f"{year}-{month:02d}",
            "days_elapsed": safe_elapsed,
            "days_in_month": days_in_month,
            "days_remaining": days_remaining,
            "mtd_income": round(income_val, 0),
            "mtd_expense": round(expense_val, 0),
            "current_net_balance": round(income_val - expense_val, 0),
            "total_monthly_budget": round(budget_val, 0),
            "daily_burn_rate": round(daily_burn_rate, 0),
            "projected_eom_expense": projected_eom_expense,
            "projected_eom_balance": projected_eom_balance,
            "projected_savings_rate_pct": projected_savings_rate_pct,
            "budget_utilization_pct": budget_utilization_pct,
            "projected_budget_utilization_pct": projected_budget_pct,
            "days_until_income_depleted": days_until_zero,
            "projection_source": projection_source,
            "forecast_days_covered": forecast_days_covered,
            "forecast_coverage_ratio": forecast_coverage_ratio,
            "alert_level": alert_level,
            "advice": advice,
            "over_budget_categories": list(over_budget_categories or []),
        }

    @classmethod
    def analyze_month(cls, user_id: int, year: Optional[int] = None, month: Optional[int] = None) -> Dict[str, Any]:
        cls._validate_user_id(user_id)
        cls._validate_year_month(year, month)

        with get_db_session() as db:
            if year is None and month is None:
                latest = db.execute(
                    text("""
                        SELECT d.year, d.month, MAX(d.day) AS latest_day
                        FROM fact_transactions f
                        JOIN dim_date d ON f.date_id = d.date_id
                        WHERE f.user_id = :uid AND f.is_internal_transfer = FALSE
                        GROUP BY d.year, d.month
                        ORDER BY d.year DESC, d.month DESC
                        LIMIT 1
                    """),
                    {"uid": user_id},
                ).first()
                if not latest:
                    return {
                        "status": "empty",
                        "user_id": user_id,
                        "period": "N/A",
                        "mtd_income": 0,
                        "mtd_expense": 0,
                        "current_net_balance": 0,
                        "daily_burn_rate": 0,
                        "projected_eom_expense": 0,
                        "projected_eom_balance": 0,
                        "projected_savings_rate_pct": 0,
                        "budget_utilization_pct": 0,
                        "alert_level": "INFO",
                        "advice": "Bạn chưa có giao dịch nào. Hãy tải lên sao kê Excel/CSV hoặc kết nối Email để hệ thống phân tích!",
                        "over_budget_categories": [],
                    }
                year, month, days_elapsed = int(latest[0]), int(latest[1]), int(latest[2])
            else:
                latest_day_row = db.execute(
                    text("""
                        SELECT COALESCE(MAX(d.day), 1)
                        FROM fact_transactions f
                        JOIN dim_date d ON f.date_id = d.date_id
                        WHERE f.user_id = :uid AND d.year = :y AND d.month = :m AND f.is_internal_transfer = FALSE
                    """),
                    {"uid": user_id, "y": year, "m": month},
                ).scalar()
                days_elapsed = int(latest_day_row or 1)

            totals = db.execute(
                text("""
                    SELECT
                        COALESCE(SUM(CASE WHEN direction = 'INCOME' THEN amount ELSE 0 END), 0)::FLOAT AS mtd_income,
                        COALESCE(SUM(CASE WHEN direction = 'EXPENSE' THEN ABS(amount) ELSE 0 END), 0)::FLOAT AS mtd_expense
                    FROM vw_clean_transactions
                    WHERE user_id = :uid AND year = :y AND month = :m
                """),
                {"uid": user_id, "y": year, "m": month},
            ).first()

            mtd_income = cls._safe_non_negative_float(totals[0] if totals else 0.0)
            mtd_expense = cls._safe_non_negative_float(totals[1] if totals else 0.0)

            total_budget = cls._safe_non_negative_float(
                db.execute(
                    text("SELECT COALESCE(SUM(monthly_budget), 0)::FLOAT FROM dim_category WHERE category_type = 'EXPENSE'")
                ).scalar()
            )

            forecast_rem = db.execute(
                text("""
                    SELECT COALESCE(SUM(predicted_amount), 0)::FLOAT, COUNT(*)
                    FROM ai_spending_forecast
                    WHERE user_id = :uid
                      AND EXTRACT(YEAR FROM forecast_date) = :y
                      AND EXTRACT(MONTH FROM forecast_date) = :m
                      AND EXTRACT(DAY FROM forecast_date) > :d_elapsed
                """),
                {"uid": user_id, "y": year, "m": month, "d_elapsed": days_elapsed},
            ).first()

            forecast_sum = float(forecast_rem[0]) if forecast_rem and forecast_rem[0] is not None else None
            forecast_cnt = int(forecast_rem[1]) if forecast_rem and forecast_rem[1] is not None else 0

            over_budget_rows = db.execute(
                text("""
                    SELECT
                        category_name,
                        monthly_budget::FLOAT,
                        SUM(abs_amount)::FLOAT AS actual_spent,
                        (SUM(abs_amount) - monthly_budget)::FLOAT AS over_budget_amount,
                        ROUND((SUM(abs_amount) - monthly_budget) * 100.0 / NULLIF(monthly_budget, 0), 2)::FLOAT AS over_budget_pct
                    FROM vw_clean_transactions
                    WHERE user_id = :uid AND year = :y AND month = :m AND direction = 'EXPENSE' AND monthly_budget > 0
                    GROUP BY category_name, monthly_budget
                    HAVING SUM(abs_amount) > monthly_budget
                    ORDER BY over_budget_pct DESC
                """),
                {"uid": user_id, "y": year, "m": month},
            ).mappings().all()

        return cls.compute_burn_rate_metrics(
            user_id=user_id,
            year=year,
            month=month,
            days_elapsed=days_elapsed,
            mtd_income=mtd_income,
            mtd_expense=mtd_expense,
            total_budget=total_budget,
            forecast_remaining_sum=forecast_sum,
            forecast_days_count=forecast_cnt,
            over_budget_categories=[dict(r) for r in over_budget_rows],
        )
