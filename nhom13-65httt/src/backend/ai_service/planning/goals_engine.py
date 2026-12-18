"""
GoalsPlanningEngine — Động cơ tính Tiến độ Ngân sách Tháng (Live Budget Progress)
và Dự báo Mục tiêu Tiết kiệm (Savings Goals ETA Projection) theo từng `user_id`.
"""

import math
from datetime import date, datetime
from typing import Any, Dict, List, Optional
from sqlalchemy import text
from sqlalchemy.orm import Session


def classify_budget_status(spent: float, monthly_budget: float) -> str:
    """Phân ngưỡng 3 màu trực quan cho ngân sách tháng."""
    if not monthly_budget or monthly_budget <= 0:
        return "NO_BUDGET"
    pct = (spent / monthly_budget) * 100.0
    if pct >= 100.0:
        return "OVER_BUDGET"
    if pct >= 75.0:
        return "WARNING"
    return "SAFE"


def enrich_goal_projection(
    goal: Dict[str, Any],
    avg_monthly_savings: float,
    today: Optional[date] = None,
) -> Dict[str, Any]:
    """Bổ sung % hoàn thành, số tiền còn thiếu, mức cần tiết kiệm/tháng và dự báo thời gian cán đích."""
    ref_day = today or date.today()
    target_amt = max(float(goal.get("target_amount") or 0.0), 1.0)
    current_amt = max(float(goal.get("current_amount") or 0.0), 0.0)
    remaining = max(0.0, round(target_amt - current_amt, 2))
    progress_pct = min(100.0, round((current_amt / target_amt) * 100.0, 1))

    target_date_raw = goal.get("target_date")
    parsed_target_date: Optional[date] = None
    if isinstance(target_date_raw, date):
        parsed_target_date = target_date_raw
    elif isinstance(target_date_raw, str) and target_date_raw.strip():
        try:
            parsed_target_date = date.fromisoformat(target_date_raw.strip()[:10])
        except ValueError:
            parsed_target_date = None

    days_left: Optional[int] = None
    months_left: Optional[float] = None
    required_monthly_saving: Optional[float] = None
    if parsed_target_date is not None:
        days_left = (parsed_target_date - ref_day).days
        months_left = round(max(days_left, 0) / 30.0, 1)
        if remaining > 0:
            effective_months = max(months_left, 1.0)
            required_monthly_saving = round(remaining / effective_months, 0)
        else:
            required_monthly_saving = 0.0

    if remaining <= 0:
        estimated_months_to_goal: Optional[int] = 0
        on_track = True
    elif avg_monthly_savings > 0:
        estimated_months_to_goal = int(math.ceil(remaining / avg_monthly_savings))
        if required_monthly_saving is not None:
            on_track = avg_monthly_savings >= required_monthly_saving
        else:
            on_track = True
    else:
        estimated_months_to_goal = None
        on_track = False

    return {
        **goal,
        "target_amount": round(target_amt, 2),
        "current_amount": round(current_amt, 2),
        "remaining_amount": remaining,
        "progress_pct": progress_pct,
        "target_date": parsed_target_date.isoformat() if parsed_target_date else None,
        "days_left": days_left,
        "months_left": months_left,
        "required_monthly_saving": required_monthly_saving,
        "estimated_months_to_goal": estimated_months_to_goal,
        "on_track": on_track,
    }


class GoalsPlanningEngine:
    """Tổng hợp tiến độ ngân sách tháng & dự báo mục tiêu tiết kiệm từ PostgreSQL."""

    @staticmethod
    def compute_monthly_budget_progress(
        db: Session,
        user_id: int,
        year: Optional[int] = None,
        month: Optional[int] = None,
    ) -> Dict[str, Any]:
        uid = int(user_id)

        # Lấy các tháng có dữ liệu của user để làm bộ chọn tháng
        month_rows = db.execute(
            text("""
                SELECT DISTINCT d.year, d.month
                FROM fact_transactions f
                JOIN dim_date d ON f.date_id = d.date_id
                WHERE f.user_id = :uid
                ORDER BY d.year DESC, d.month DESC
                LIMIT 24
            """),
            {"uid": uid},
        ).fetchall()
        available_months = [{"year": int(r[0]), "month": int(r[1])} for r in month_rows]

        if year is None or month is None:
            if available_months:
                eff_year = available_months[0]["year"]
                eff_month = available_months[0]["month"]
            else:
                now = datetime.now()
                eff_year, eff_month = now.year, now.month
        else:
            eff_year, eff_month = int(year), int(month)

        rows = db.execute(
            text("""
                SELECT
                    c.category_id,
                    c.category_name,
                    c.parent_category,
                    COALESCE(c.monthly_budget, 0)::FLOAT AS monthly_budget,
                    (c.user_id IS NULL) AS is_system,
                    COALESCE(s.spent_amount, 0)::FLOAT AS spent_amount,
                    COALESCE(s.tx_count, 0)::INT AS tx_count
                FROM dim_category c
                LEFT JOIN (
                    SELECT
                        f.category_id,
                        SUM(ABS(f.amount)) AS spent_amount,
                        COUNT(f.transaction_id) AS tx_count
                    FROM fact_transactions f
                    JOIN dim_date d ON f.date_id = d.date_id
                    WHERE f.user_id = :uid
                      AND d.year = :yr
                      AND d.month = :mo
                      AND f.direction = 'EXPENSE'
                      AND f.is_internal_transfer = FALSE
                    GROUP BY f.category_id
                ) s ON s.category_id = c.category_id
                WHERE c.is_active = TRUE
                  AND c.category_type = 'EXPENSE'
                  AND c.category_id <> 15
                  AND (c.user_id IS NULL OR c.user_id = :uid)
                ORDER BY c.parent_category, c.category_id
            """),
            {"uid": uid, "yr": eff_year, "mo": eff_month},
        ).mappings().all()

        categories = []
        total_budget = 0.0
        total_spent_budgeted = 0.0
        total_spent_all = 0.0
        over_count = 0
        warn_count = 0
        safe_count = 0

        for r in rows:
            budget = round(float(r["monthly_budget"]), 2)
            spent = round(float(r["spent_amount"]), 2)
            pct = round((spent / budget) * 100.0, 1) if budget > 0 else 0.0
            status_val = classify_budget_status(spent, budget)

            total_spent_all += spent
            if budget > 0:
                total_budget += budget
                total_spent_budgeted += spent
            if status_val == "OVER_BUDGET":
                over_count += 1
            elif status_val == "WARNING":
                warn_count += 1
            elif status_val == "SAFE":
                safe_count += 1

            categories.append(
                {
                    "category_id": int(r["category_id"]),
                    "category_name": r["category_name"],
                    "parent_category": r["parent_category"],
                    "is_system": bool(r["is_system"]),
                    "monthly_budget": budget,
                    "spent_amount": spent,
                    "remaining_budget": round(budget - spent, 2) if budget > 0 else 0.0,
                    "utilization_pct": pct,
                    "status": status_val,
                    "tx_count": int(r["tx_count"]),
                }
            )

        # Sắp xếp ưu tiên danh mục vượt ngân sách / cảnh báo lên trước
        rank_map = {"OVER_BUDGET": 0, "WARNING": 1, "SAFE": 2, "NO_BUDGET": 3}
        categories.sort(key=lambda x: (rank_map.get(x["status"], 4), -x["utilization_pct"], -x["spent_amount"]))

        overall_pct = round((total_spent_budgeted / total_budget) * 100.0, 1) if total_budget > 0 else 0.0
        return {
            "user_id": uid,
            "year": eff_year,
            "month": eff_month,
            "period": f"{eff_year}-{eff_month:02d}",
            "available_months": available_months,
            "summary": {
                "total_monthly_budget": round(total_budget, 2),
                "total_spent": round(total_spent_all, 2),
                "remaining_budget": round(total_budget - total_spent_budgeted, 2),
                "overall_utilization_pct": overall_pct,
                "overall_status": classify_budget_status(total_spent_budgeted, total_budget),
                "over_budget_count": over_count,
                "warning_count": warn_count,
                "safe_count": safe_count,
            },
            "categories": categories,
        }

    @staticmethod
    def compute_user_avg_monthly_savings(db: Session, user_id: int, lookback_months: int = 3) -> Dict[str, Any]:
        """Tính tốc độ tiết kiệm ròng trung bình/tháng trong N tháng gần nhất của user."""
        rows = db.execute(
            text("""
                SELECT
                    year,
                    month,
                    COALESCE(total_income, 0)::FLOAT AS total_income,
                    COALESCE(total_expense, 0)::FLOAT AS total_expense,
                    COALESCE(net_savings, 0)::FLOAT AS net_savings
                FROM vw_monthly_savings_rate
                WHERE user_id = :uid
                ORDER BY year DESC, month DESC
                LIMIT :lim
            """),
            {"uid": int(user_id), "lim": max(1, int(lookback_months))},
        ).mappings().all()

        if not rows:
            return {
                "months_analyzed": 0,
                "avg_monthly_income": 0.0,
                "avg_monthly_expense": 0.0,
                "avg_monthly_net_savings": 0.0,
            }

        n = len(rows)
        return {
            "months_analyzed": n,
            "avg_monthly_income": round(sum(float(r["total_income"]) for r in rows) / n, 2),
            "avg_monthly_expense": round(sum(float(r["total_expense"]) for r in rows) / n, 2),
            "avg_monthly_net_savings": round(sum(float(r["net_savings"]) for r in rows) / n, 2),
        }
