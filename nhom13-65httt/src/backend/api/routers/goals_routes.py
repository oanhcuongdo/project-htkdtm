"""
API Hoạch định Tài chính Cá nhân: Tiến độ Ngân sách Tháng & Mục tiêu Tiết kiệm.
Toàn bộ endpoint đều yêu cầu JWT (`get_current_user`) và cô lập tuyệt đối theo `user_id`.
"""

from datetime import date
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from ai_service.planning import GoalsPlanningEngine, enrich_goal_projection
from api.dependencies import get_db
from api.security import get_current_user

router = APIRouter(prefix="/api/v1/planning", tags=["Budget Progress & Savings Goals"])

VALID_GOAL_STATUSES = {"ACTIVE", "COMPLETED", "PAUSED"}


class GoalCreateRequest(BaseModel):
    goal_name: str = Field(..., min_length=1, max_length=150, description="Tên mục tiêu tiết kiệm")
    target_amount: float = Field(..., gt=0, description="Số tiền mục tiêu (VND)")
    current_amount: float = Field(default=0.0, ge=0, description="Số tiền đã có ban đầu (VND)")
    target_date: Optional[str] = Field(default=None, description="Ngày dự kiến đạt mục tiêu (YYYY-MM-DD)")
    linked_account_id: Optional[int] = Field(default=None, ge=1)
    notes: Optional[str] = Field(default=None, max_length=500)


class GoalUpdateRequest(BaseModel):
    goal_name: Optional[str] = Field(default=None, min_length=1, max_length=150)
    target_amount: Optional[float] = Field(default=None, gt=0)
    target_date: Optional[str] = Field(default=None)
    status: Optional[str] = Field(default=None)
    notes: Optional[str] = Field(default=None, max_length=500)


class GoalContributionRequest(BaseModel):
    amount: float = Field(..., description="Số tiền nạp (>0) hoặc rút (<0) khỏi quỹ mục tiêu (VND)")
    note: Optional[str] = Field(default=None, max_length=255)


def _parse_optional_date(raw: Optional[str]) -> Optional[date]:
    if not raw or not str(raw).strip():
        return None
    try:
        return date.fromisoformat(str(raw).strip()[:10])
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="target_date phải đúng định dạng YYYY-MM-DD.",
        ) from exc


@router.get("/budget-progress")
def get_monthly_budget_progress(
    year: Optional[int] = Query(default=None, ge=2020, le=2100),
    month: Optional[int] = Query(default=None, ge=1, le=12),
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Lấy tiến độ chi tiêu thực tế so với hạn mức ngân sách tháng theo từng danh mục của user."""
    uid = int(current_user["user_id"])
    return GoalsPlanningEngine.compute_monthly_budget_progress(db=db, user_id=uid, year=year, month=month)


@router.get("/goals")
def list_savings_goals(
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Lấy danh sách mục tiêu tiết kiệm, lịch sử nạp gần nhất & dự báo cán đích theo tốc độ tiết kiệm thật."""
    uid = int(current_user["user_id"])
    savings_pace = GoalsPlanningEngine.compute_user_avg_monthly_savings(db=db, user_id=uid, lookback_months=3)
    avg_savings = float(savings_pace["avg_monthly_net_savings"])

    goal_rows = db.execute(
        text("""
            SELECT
                g.goal_id,
                g.goal_name,
                g.target_amount::FLOAT AS target_amount,
                g.current_amount::FLOAT AS current_amount,
                g.target_date::TEXT AS target_date,
                g.linked_account_id,
                a.account_name AS linked_account_name,
                g.status,
                g.notes,
                g.created_at::TEXT AS created_at,
                g.updated_at::TEXT AS updated_at
            FROM savings_goals g
            LEFT JOIN dim_account a ON a.account_id = g.linked_account_id
            WHERE g.user_id = :uid
            ORDER BY CASE g.status WHEN 'ACTIVE' THEN 0 WHEN 'PAUSED' THEN 1 ELSE 2 END, g.goal_id DESC
        """),
        {"uid": uid},
    ).mappings().all()

    contrib_rows = db.execute(
        text("""
            SELECT contribution_id, goal_id, amount::FLOAT AS amount, note, contributed_at::TEXT AS contributed_at
            FROM goal_contributions
            WHERE user_id = :uid
            ORDER BY contributed_at DESC, contribution_id DESC
            LIMIT 100
        """),
        {"uid": uid},
    ).mappings().all()

    contribs_by_goal: Dict[int, List[Dict[str, Any]]] = {}
    for c in contrib_rows:
        gid = int(c["goal_id"])
        lst = contribs_by_goal.setdefault(gid, [])
        if len(lst) < 5:
            lst.append(dict(c))

    goals = []
    for row in goal_rows:
        g_dict = dict(row)
        g_dict["goal_id"] = int(g_dict["goal_id"])
        g_dict["recent_contributions"] = contribs_by_goal.get(g_dict["goal_id"], [])
        goals.append(enrich_goal_projection(g_dict, avg_monthly_savings=avg_savings))

    total_target = round(sum(g["target_amount"] for g in goals), 2)
    total_saved = round(sum(g["current_amount"] for g in goals), 2)
    overall_pct = min(100.0, round((total_saved / total_target) * 100.0, 1)) if total_target > 0 else 0.0

    return {
        "user_id": uid,
        "savings_pace": savings_pace,
        "summary": {
            "total_goals": len(goals),
            "active_goals": sum(1 for g in goals if g["status"] == "ACTIVE"),
            "completed_goals": sum(1 for g in goals if g["status"] == "COMPLETED"),
            "total_target_amount": total_target,
            "total_saved_amount": total_saved,
            "overall_progress_pct": overall_pct,
        },
        "items": goals,
    }


@router.post("/goals", status_code=status.HTTP_201_CREATED)
def create_savings_goal(
    payload: GoalCreateRequest,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Tạo một mục tiêu tiết kiệm mới cho người dùng đang đăng nhập."""
    uid = int(current_user["user_id"])
    clean_name = payload.goal_name.strip()
    if not clean_name:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tên mục tiêu không được để trống.")

    parsed_date = _parse_optional_date(payload.target_date)
    target_amt = round(float(payload.target_amount), 2)
    current_amt = round(float(payload.current_amount), 2)
    initial_status = "COMPLETED" if current_amt >= target_amt else "ACTIVE"

    if payload.linked_account_id is not None:
        acc_ok = db.execute(
            text("SELECT 1 FROM dim_account WHERE account_id = :aid AND user_id = :uid"),
            {"aid": int(payload.linked_account_id), "uid": uid},
        ).first()
        if not acc_ok:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tài khoản liên kết không thuộc sở hữu của bạn.")

    row = db.execute(
        text("""
            INSERT INTO savings_goals (
                user_id, goal_name, target_amount, current_amount, target_date, linked_account_id, status, notes
            ) VALUES (
                :uid, :gname, :target, :curr, :tdate, :aid, :st, :notes
            )
            RETURNING goal_id, goal_name, target_amount::FLOAT, current_amount::FLOAT, target_date::TEXT, status, notes
        """),
        {
            "uid": uid,
            "gname": clean_name,
            "target": target_amt,
            "curr": current_amt,
            "tdate": parsed_date,
            "aid": payload.linked_account_id,
            "st": initial_status,
            "notes": (payload.notes or "").strip() or None,
        },
    ).mappings().first()

    gid = int(row["goal_id"])
    if current_amt > 0:
        db.execute(
            text("""
                INSERT INTO goal_contributions (goal_id, user_id, amount, note)
                VALUES (:gid, :uid, :amt, :note)
            """),
            {"gid": gid, "uid": uid, "amt": current_amt, "note": "Số dư khởi tạo ban đầu"},
        )
    db.commit()

    return {
        "status": "created",
        "item": enrich_goal_projection(dict(row), avg_monthly_savings=0.0),
        "message": f"Đã tạo mục tiêu tiết kiệm '{clean_name}'.",
    }


@router.put("/goals/{goal_id}")
def update_savings_goal(
    goal_id: int,
    payload: GoalUpdateRequest,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Chỉnh sửa thông tin mục tiêu tiết kiệm thuộc quyền sở hữu của user."""
    uid = int(current_user["user_id"])
    existing = db.execute(
        text("""
            SELECT goal_id, goal_name, target_amount::FLOAT AS target_amount,
                   current_amount::FLOAT AS current_amount, target_date, status, notes
            FROM savings_goals
            WHERE goal_id = :gid AND user_id = :uid
            LIMIT 1
        """),
        {"gid": int(goal_id), "uid": uid},
    ).mappings().first()

    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy mục tiêu tiết kiệm của bạn.")

    new_name = payload.goal_name.strip() if payload.goal_name is not None else existing["goal_name"]
    if not new_name:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tên mục tiêu không được để trống.")

    new_target = round(float(payload.target_amount), 2) if payload.target_amount is not None else float(existing["target_amount"])
    new_date = _parse_optional_date(payload.target_date) if payload.target_date is not None else existing["target_date"]
    new_notes = (payload.notes.strip() or None) if payload.notes is not None else existing["notes"]

    new_status = existing["status"]
    if payload.status is not None:
        st_up = payload.status.strip().upper()
        if st_up not in VALID_GOAL_STATUSES:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="status phải là ACTIVE, COMPLETED hoặc PAUSED.")
        new_status = st_up
    elif float(existing["current_amount"]) >= new_target:
        new_status = "COMPLETED"
    elif new_status == "COMPLETED" and float(existing["current_amount"]) < new_target:
        new_status = "ACTIVE"

    db.execute(
        text("""
            UPDATE savings_goals
            SET goal_name = :gname,
                target_amount = :target,
                target_date = :tdate,
                status = :st,
                notes = :notes,
                updated_at = CURRENT_TIMESTAMP
            WHERE goal_id = :gid AND user_id = :uid
        """),
        {
            "gname": new_name,
            "target": new_target,
            "tdate": new_date,
            "st": new_status,
            "notes": new_notes,
            "gid": int(goal_id),
            "uid": uid,
        },
    )
    db.commit()

    return {
        "status": "updated",
        "goal_id": int(goal_id),
        "message": f"Đã cập nhật mục tiêu '{new_name}'.",
    }


@router.post("/goals/{goal_id}/contribute")
def contribute_to_savings_goal(
    goal_id: int,
    payload: GoalContributionRequest,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Ghi nhận đợt nạp tiền (+) hoặc rút tiền (-) cho mục tiêu tiết kiệm của user."""
    uid = int(current_user["user_id"])
    delta = round(float(payload.amount), 2)
    if delta == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Số tiền nạp/rút phải khác 0.")

    existing = db.execute(
        text("""
            SELECT goal_id, goal_name, target_amount::FLOAT AS target_amount,
                   current_amount::FLOAT AS current_amount, status
            FROM savings_goals
            WHERE goal_id = :gid AND user_id = :uid
            LIMIT 1
        """),
        {"gid": int(goal_id), "uid": uid},
    ).mappings().first()

    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy mục tiêu tiết kiệm của bạn.")

    next_amount = round(float(existing["current_amount"]) + delta, 2)
    if next_amount < 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Số tiền rút vượt quá số dư hiện có trong mục tiêu tiết kiệm.",
        )

    next_status = "COMPLETED" if next_amount >= float(existing["target_amount"]) else (
        "ACTIVE" if existing["status"] == "COMPLETED" else existing["status"]
    )

    db.execute(
        text("""
            INSERT INTO goal_contributions (goal_id, user_id, amount, note)
            VALUES (:gid, :uid, :amt, :note)
        """),
        {
            "gid": int(goal_id),
            "uid": uid,
            "amt": delta,
            "note": (payload.note or "").strip() or ("Nạp thêm vào quỹ" if delta > 0 else "Rút bớt từ quỹ"),
        },
    )
    db.execute(
        text("""
            UPDATE savings_goals
            SET current_amount = :curr,
                status = :st,
                updated_at = CURRENT_TIMESTAMP
            WHERE goal_id = :gid AND user_id = :uid
        """),
        {"curr": next_amount, "st": next_status, "gid": int(goal_id), "uid": uid},
    )
    db.commit()

    action_text = f"nạp +{int(round(abs(delta))):,} đ" if delta > 0 else f"rút -{int(round(abs(delta))):,} đ"
    return {
        "status": "contributed",
        "goal_id": int(goal_id),
        "current_amount": next_amount,
        "goal_status": next_status,
        "message": f"Đã {action_text} cho mục tiêu '{existing['goal_name']}'.",
    }


@router.delete("/goals/{goal_id}")
def delete_savings_goal(
    goal_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Xóa một mục tiêu tiết kiệm thuộc quyền sở hữu của user."""
    uid = int(current_user["user_id"])
    deleted = db.execute(
        text("DELETE FROM savings_goals WHERE goal_id = :gid AND user_id = :uid RETURNING goal_name"),
        {"gid": int(goal_id), "uid": uid},
    ).first()
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy mục tiêu tiết kiệm của bạn.")
    db.commit()
    return {
        "status": "deleted",
        "goal_id": int(goal_id),
        "message": f"Đã xóa mục tiêu tiết kiệm '{deleted[0]}'.",
    }
