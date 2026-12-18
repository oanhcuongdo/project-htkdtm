"""
API Quản lý Danh mục Phân loại & Hạn mức Ngân sách (Categories CRUD).
- Toàn bộ endpoint bắt buộc xác thực JWT (`get_current_user`).
- Danh mục mặc định hệ thống có `user_id IS NULL`; danh mục người dùng tự tạo có `user_id = current_user['user_id']`.
- Xóa danh mục an toàn: không bao giờ gây lỗi khóa ngoại — nếu có giao dịch liên quan sẽ chuyển sang
  `replacement_category_id`; danh mục tùy chỉnh không còn tham chiếu sẽ xóa hẳn, danh mục hệ thống sẽ ẩn mềm (`is_active = FALSE`)
  và có thể khôi phục bất kỳ lúc nào.
"""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from api.dependencies import get_db
from api.security import get_current_user
from ai_service.personal_rule_engine import PersonalRuleEngine

router = APIRouter(prefix="/api/v1/categories", tags=["Categories & Budgets Management"])

VALID_CATEGORY_TYPES = {"INCOME", "EXPENSE"}
PROTECTED_SYSTEM_CATEGORY_IDS = {15}  # 15 = Chuyển tiền nội bộ giữa các ví (cần cho ETL/BI)


class CategoryCreateRequest(BaseModel):
    category_name: str = Field(..., min_length=1, max_length=100, description="Tên danh mục phân loại")
    parent_category: str = Field(default="Linh hoạt", min_length=1, max_length=50, description="Nhóm cha (Thiết yếu / Linh hoạt / Tiết kiệm / Đầu tư / Thu nhập / Khác)")
    category_type: str = Field(default="EXPENSE", description="EXPENSE hoặc INCOME")
    monthly_budget: float = Field(default=0.0, ge=0, description="Hạn mức ngân sách tháng (VND)")
    icon: str = Field(default="tag", max_length=50)


class CategoryUpdateRequest(BaseModel):
    category_name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    parent_category: Optional[str] = Field(default=None, min_length=1, max_length=50)
    category_type: Optional[str] = Field(default=None)
    monthly_budget: Optional[float] = Field(default=None, ge=0)
    icon: Optional[str] = Field(default=None, max_length=50)
    is_active: Optional[bool] = Field(default=None)


class PersonalRuleCreateRequest(BaseModel):
    match_field: str = Field(default="COUNTERPARTY", description="COUNTERPARTY | DESCRIPTION | ANY")
    match_pattern: str = Field(..., min_length=2, max_length=200, description="Từ khóa đối tác hoặc nội dung")
    category_id: int = Field(..., ge=1, description="Danh mục đích sẽ tự động gán")
    direction: Optional[str] = Field(default=None, description="INCOME | EXPENSE | TRANSFER hoặc None (mọi chiều)")
    priority: int = Field(default=100, ge=1, le=1000)
    apply_to_existing: bool = Field(default=False, description="Áp dụng ngay cho các giao dịch cũ khớp quy tắc")


def _normalize_category_type(raw_type: str) -> str:
    val = (raw_type or "").strip().upper()
    if val not in VALID_CATEGORY_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="category_type phải là 'EXPENSE' (Chi tiêu) hoặc 'INCOME' (Thu nhập).",
        )
    return val


@router.get("")
def list_categories(
    include_inactive: bool = Query(default=False, description="Hiển thị cả danh mục đã ẩn"),
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Lấy danh sách danh mục phân loại (hệ thống + cá nhân của user) kèm số giao dịch & tổng chi/thu."""
    uid = int(current_user["user_id"])
    active_filter = "" if include_inactive else "AND c.is_active = TRUE"

    rows = db.execute(
        text(f"""
            SELECT
                c.category_id,
                c.category_name,
                c.parent_category,
                c.category_type,
                COALESCE(c.monthly_budget, 0)::FLOAT AS monthly_budget,
                COALESCE(c.icon, 'tag') AS icon,
                COALESCE(c.is_active, TRUE) AS is_active,
                (c.user_id IS NULL) AS is_system,
                c.user_id,
                COALESCE(stats.tx_count, 0)::INT AS tx_count,
                COALESCE(stats.total_amount, 0)::FLOAT AS total_amount
            FROM dim_category c
            LEFT JOIN (
                SELECT
                    category_id,
                    COUNT(transaction_id) AS tx_count,
                    SUM(ABS(amount)) AS total_amount
                FROM fact_transactions
                WHERE user_id = :uid
                GROUP BY category_id
            ) stats ON stats.category_id = c.category_id
            WHERE (c.user_id IS NULL OR c.user_id = :uid)
            {active_filter}
            ORDER BY c.is_active DESC, c.category_type, c.parent_category, c.category_id
        """),
        {"uid": uid},
    ).mappings().all()

    items = []
    for r in rows:
        cid = int(r["category_id"])
        items.append(
            {
                "category_id": cid,
                "category_name": r["category_name"],
                "parent_category": r["parent_category"],
                "category_type": r["category_type"],
                "monthly_budget": round(float(r["monthly_budget"]), 2),
                "icon": r["icon"],
                "is_active": bool(r["is_active"]),
                "is_system": bool(r["is_system"]),
                "can_delete": cid not in PROTECTED_SYSTEM_CATEGORY_IDS,
                "tx_count": int(r["tx_count"]),
                "total_amount": round(float(r["total_amount"]), 2),
            }
        )

    active_items = [x for x in items if x["is_active"]]
    return {
        "user_id": uid,
        "summary": {
            "total_active": len(active_items),
            "expense_count": sum(1 for x in active_items if x["category_type"] == "EXPENSE"),
            "income_count": sum(1 for x in active_items if x["category_type"] == "INCOME"),
            "custom_count": sum(1 for x in active_items if not x["is_system"]),
            "total_monthly_budget": round(
                sum(x["monthly_budget"] for x in active_items if x["category_type"] == "EXPENSE"), 2
            ),
        },
        "items": items,
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create_category(
    payload: CategoryCreateRequest,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Tạo một danh mục phân loại mới thuộc riêng tài khoản người dùng đang đăng nhập."""
    uid = int(current_user["user_id"])
    clean_name = payload.category_name.strip()
    clean_parent = payload.parent_category.strip()
    cat_type = _normalize_category_type(payload.category_type)
    budget = 0.0 if cat_type == "INCOME" else round(float(payload.monthly_budget), 2)

    if not clean_name or not clean_parent:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Tên danh mục và nhóm cha không được để trống.",
        )

    dup = db.execute(
        text("""
            SELECT category_id FROM dim_category
            WHERE LOWER(TRIM(category_name)) = LOWER(:name)
              AND (user_id IS NULL OR user_id = :uid)
              AND is_active = TRUE
            LIMIT 1
        """),
        {"name": clean_name, "uid": uid},
    ).first()
    if dup:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Danh mục '{clean_name}' đã tồn tại.",
        )

    row = db.execute(
        text("""
            INSERT INTO dim_category (
                user_id, category_name, parent_category, category_type, monthly_budget, icon, is_active
            ) VALUES (
                :uid, :name, :parent, :ctype, :budget, :icon, TRUE
            )
            RETURNING category_id, category_name, parent_category, category_type, monthly_budget::FLOAT, icon, is_active
        """),
        {
            "uid": uid,
            "name": clean_name,
            "parent": clean_parent,
            "ctype": cat_type,
            "budget": budget,
            "icon": (payload.icon or "tag").strip()[:50],
        },
    ).mappings().first()
    db.commit()

    return {
        "status": "created",
        "item": {
            "category_id": int(row["category_id"]),
            "category_name": row["category_name"],
            "parent_category": row["parent_category"],
            "category_type": row["category_type"],
            "monthly_budget": round(float(row["monthly_budget"]), 2),
            "icon": row["icon"],
            "is_active": bool(row["is_active"]),
            "is_system": False,
            "can_delete": True,
            "tx_count": 0,
            "total_amount": 0.0,
        },
        "message": f"Đã thêm danh mục '{clean_name}'.",
    }


# =====================================================================
# QUẢN LÝ QUY TẮC AI HỌC TỪ NGƯỜI DÙNG (HUMAN-IN-THE-LOOP RULES)
# =====================================================================


@router.get("/rules")
def list_personal_rules(
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Liệt kê toàn bộ quy tắc phân loại cá nhân AI đã học cho user đang đăng nhập."""
    uid = int(current_user["user_id"])
    rows = db.execute(
        text("""
            SELECT
                r.rule_id,
                r.match_field,
                r.match_pattern,
                r.normalized_pattern,
                r.direction,
                r.category_id,
                c.category_name,
                c.parent_category,
                c.category_type,
                r.priority,
                r.hit_count,
                r.is_active,
                r.created_at::TEXT AS created_at,
                r.updated_at::TEXT AS updated_at
            FROM user_category_rules r
            JOIN dim_category c ON c.category_id = r.category_id
            WHERE r.user_id = :uid AND r.is_active = TRUE
            ORDER BY r.updated_at DESC, r.rule_id DESC
        """),
        {"uid": uid},
    ).mappings().all()

    items = [dict(r) for r in rows]
    return {
        "user_id": uid,
        "total_rules": len(items),
        "total_hits": sum(int(i.get("hit_count") or 0) for i in items),
        "items": items,
    }


@router.post("/rules", status_code=status.HTTP_201_CREATED)
def create_or_update_personal_rule(
    payload: PersonalRuleCreateRequest,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Tạo hoặc cập nhật 1 quy tắc phân loại cá nhân (tùy chọn áp dụng hồi tố cho giao dịch cũ)."""
    uid = int(current_user["user_id"])
    try:
        rule = PersonalRuleEngine.upsert_rule(
            db=db,
            user_id=uid,
            match_field=payload.match_field,
            match_pattern=payload.match_pattern,
            category_id=payload.category_id,
            direction=payload.direction,
            priority=payload.priority,
        )
        retro_count = 0
        if payload.apply_to_existing:
            retro_count = PersonalRuleEngine.apply_rule_to_history(db=db, user_id=uid, rule_id=rule["rule_id"])
            rule["hit_count"] = int(rule["hit_count"]) + retro_count
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    db.commit()
    msg = f"Đã lưu quy tắc AI cho '{rule['match_pattern']}' → '{rule['category_name']}'."
    if retro_count > 0:
        msg += f" Đã tự động cập nhật {retro_count} giao dịch cũ."
    return {
        "status": "saved",
        "rule": rule,
        "retroactive_updated_count": retro_count,
        "message": msg,
    }


@router.post("/rules/{rule_id}/apply")
def apply_personal_rule_to_history(
    rule_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Áp dụng lại 1 quy tắc cá nhân lên toàn bộ giao dịch lịch sử khớp của user."""
    uid = int(current_user["user_id"])
    try:
        updated_count = PersonalRuleEngine.apply_rule_to_history(db=db, user_id=uid, rule_id=int(rule_id))
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    db.commit()
    return {
        "status": "applied",
        "rule_id": int(rule_id),
        "updated_transactions": updated_count,
        "message": (
            f"Đã tự động cập nhật {updated_count} giao dịch lịch sử theo quy tắc."
            if updated_count > 0
            else "Tất cả giao dịch khớp quy tắc này đều đã ở đúng danh mục."
        ),
    }


@router.delete("/rules/{rule_id}")
def delete_personal_rule(
    rule_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Xóa 1 quy tắc phân loại cá nhân thuộc user đang đăng nhập."""
    uid = int(current_user["user_id"])
    deleted = db.execute(
        text("DELETE FROM user_category_rules WHERE rule_id = :rid AND user_id = :uid RETURNING rule_id"),
        {"rid": int(rule_id), "uid": uid},
    ).first()
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy quy tắc thuộc tài khoản của bạn.",
        )
    db.commit()
    return {"status": "deleted", "rule_id": int(rule_id), "message": "Đã xóa quy tắc AI cá nhân."}


@router.put("/{category_id}")
def update_category(
    category_id: int,
    payload: CategoryUpdateRequest,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Chỉnh sửa tên, nhóm cha, loại hoặc hạn mức ngân sách tháng của danh mục."""
    uid = int(current_user["user_id"])
    existing = db.execute(
        text("""
            SELECT category_id, user_id, category_name, parent_category, category_type,
                   COALESCE(monthly_budget, 0)::FLOAT AS monthly_budget,
                   COALESCE(icon, 'tag') AS icon,
                   COALESCE(is_active, TRUE) AS is_active
            FROM dim_category
            WHERE category_id = :cid AND (user_id IS NULL OR user_id = :uid)
            LIMIT 1
        """),
        {"cid": int(category_id), "uid": uid},
    ).mappings().first()

    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy danh mục thuộc quyền quản lý của bạn.",
        )

    new_name = payload.category_name.strip() if payload.category_name is not None else existing["category_name"]
    new_parent = payload.parent_category.strip() if payload.parent_category is not None else existing["parent_category"]
    new_type = (
        _normalize_category_type(payload.category_type)
        if payload.category_type is not None
        else existing["category_type"]
    )
    if int(category_id) in PROTECTED_SYSTEM_CATEGORY_IDS and new_type != existing["category_type"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Không thể đổi loại Thu/Chi của danh mục chuyển tiền nội bộ hệ thống.",
        )

    new_budget = (
        round(float(payload.monthly_budget), 2)
        if payload.monthly_budget is not None
        else float(existing["monthly_budget"])
    )
    if new_type == "INCOME":
        new_budget = 0.0
    new_icon = payload.icon.strip()[:50] if payload.icon is not None else existing["icon"]
    new_active = payload.is_active if payload.is_active is not None else bool(existing["is_active"])

    if not new_name or not new_parent:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tên danh mục và nhóm cha không được để trống.")

    dup = db.execute(
        text("""
            SELECT category_id FROM dim_category
            WHERE LOWER(TRIM(category_name)) = LOWER(:name)
              AND category_id <> :cid
              AND (user_id IS NULL OR user_id = :uid)
              AND is_active = TRUE
            LIMIT 1
        """),
        {"name": new_name, "cid": int(category_id), "uid": uid},
    ).first()
    if dup:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Tên danh mục '{new_name}' đang được sử dụng bởi danh mục khác.",
        )

    db.execute(
        text("""
            UPDATE dim_category
            SET category_name = :name,
                parent_category = :parent,
                category_type = :ctype,
                monthly_budget = :budget,
                icon = :icon,
                is_active = :active
            WHERE category_id = :cid
        """),
        {
            "name": new_name,
            "parent": new_parent,
            "ctype": new_type,
            "budget": new_budget,
            "icon": new_icon,
            "active": new_active,
            "cid": int(category_id),
        },
    )
    db.commit()

    return {
        "status": "updated",
        "item": {
            "category_id": int(category_id),
            "category_name": new_name,
            "parent_category": new_parent,
            "category_type": new_type,
            "monthly_budget": new_budget,
            "icon": new_icon,
            "is_active": new_active,
            "is_system": existing["user_id"] is None,
            "can_delete": int(category_id) not in PROTECTED_SYSTEM_CATEGORY_IDS,
        },
        "message": f"Đã cập nhật danh mục '{new_name}'.",
    }


@router.delete("/{category_id}")
def delete_category(
    category_id: int,
    replacement_category_id: Optional[int] = Query(
        default=None,
        ge=1,
        description="Danh mục thay thế để chuyển các giao dịch cũ sang trước khi xóa",
    ),
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Xóa danh mục an toàn:
    - Nếu user đang có giao dịch trong danh mục này, yêu cầu `replacement_category_id` để chuyển giao dịch sang trước.
    - Danh mục cá nhân không còn tham chiếu sẽ xóa vĩnh viễn khỏi `dim_category`.
    - Danh mục mặc định hệ thống (có tham chiếu seed/merchant) sẽ ẩn mềm (`is_active = FALSE`) và có thể khôi phục.
    """
    uid = int(current_user["user_id"])
    cid = int(category_id)

    if cid in PROTECTED_SYSTEM_CATEGORY_IDS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Không thể xóa danh mục 'Chuyển tiền nội bộ giữa các ví' vì hệ thống ETL cần để lọc nội bộ.",
        )

    existing = db.execute(
        text("""
            SELECT category_id, user_id, category_name
            FROM dim_category
            WHERE category_id = :cid AND (user_id IS NULL OR user_id = :uid)
            LIMIT 1
        """),
        {"cid": cid, "uid": uid},
    ).mappings().first()
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy danh mục thuộc quyền quản lý của bạn.",
        )

    user_tx_count = int(
        db.execute(
            text("SELECT COUNT(*) FROM fact_transactions WHERE user_id = :uid AND category_id = :cid"),
            {"uid": uid, "cid": cid},
        ).scalar()
        or 0
    )

    reassigned_count = 0
    if user_tx_count > 0:
        if replacement_category_id is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Danh mục '{existing['category_name']}' đang chứa {user_tx_count} giao dịch của bạn. "
                    "Vui lòng chọn danh mục thay thế (replacement_category_id) để chuyển giao dịch sang trước khi xóa."
                ),
            )
        if int(replacement_category_id) == cid:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Danh mục thay thế phải khác danh mục đang xóa.",
            )

        rep = db.execute(
            text("""
                SELECT category_id, category_name FROM dim_category
                WHERE category_id = :rcid AND is_active = TRUE AND (user_id IS NULL OR user_id = :uid)
                LIMIT 1
            """),
            {"rcid": int(replacement_category_id), "uid": uid},
        ).mappings().first()
        if not rep:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Danh mục thay thế không tồn tại hoặc đã bị ẩn.",
            )

        res_upd = db.execute(
            text("""
                UPDATE fact_transactions
                SET category_id = :rcid
                WHERE user_id = :uid AND category_id = :cid
            """),
            {"rcid": int(replacement_category_id), "uid": uid, "cid": cid},
        )
        reassigned_count = int(res_upd.rowcount or user_tx_count)
        db.execute(
            text("""
                UPDATE ai_spending_forecast
                SET category_id = :rcid
                WHERE user_id = :uid AND category_id = :cid
            """),
            {"rcid": int(replacement_category_id), "uid": uid, "cid": cid},
        )
        db.execute(
            text("""
                UPDATE user_category_rules
                SET category_id = :rcid, updated_at = CURRENT_TIMESTAMP
                WHERE user_id = :uid AND category_id = :cid
            """),
            {"rcid": int(replacement_category_id), "uid": uid, "cid": cid},
        )

    # Kiểm tra xem danh mục còn bất kỳ tham chiếu khóa ngoại nào trên toàn DB không
    total_refs = int(
        db.execute(
            text("""
                SELECT
                    (SELECT COUNT(*) FROM fact_transactions WHERE category_id = :cid)
                  + (SELECT COUNT(*) FROM dim_merchant WHERE default_category_id = :cid)
                  + (SELECT COUNT(*) FROM ai_spending_forecast WHERE category_id = :cid)
            """),
            {"cid": cid},
        ).scalar()
        or 0
    )

    is_custom = existing["user_id"] is not None
    if is_custom and total_refs == 0:
        db.execute(text("DELETE FROM dim_category WHERE category_id = :cid AND user_id = :uid"), {"cid": cid, "uid": uid})
        mode = "deleted"
        msg = f"Đã xóa vĩnh viễn danh mục '{existing['category_name']}'."
    else:
        db.execute(text("UPDATE dim_category SET is_active = FALSE WHERE category_id = :cid"), {"cid": cid})
        mode = "deactivated"
        msg = f"Đã ẩn danh mục '{existing['category_name']}' (có thể khôi phục lại khi cần)."

    if reassigned_count > 0:
        msg += f" Đã chuyển {reassigned_count} giao dịch sang danh mục mới."

    db.commit()
    return {
        "status": mode,
        "category_id": cid,
        "reassigned_transactions": reassigned_count,
        "message": msg,
    }


@router.post("/{category_id}/restore")
def restore_category(
    category_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Khôi phục lại một danh mục đã bị ẩn (`is_active = TRUE`)."""
    uid = int(current_user["user_id"])
    row = db.execute(
        text("""
            UPDATE dim_category
            SET is_active = TRUE
            WHERE category_id = :cid AND (user_id IS NULL OR user_id = :uid)
            RETURNING category_id, category_name
        """),
        {"cid": int(category_id), "uid": uid},
    ).mappings().first()
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy danh mục để khôi phục.",
        )
    db.commit()
    return {
        "status": "restored",
        "category_id": int(row["category_id"]),
        "message": f"Đã khôi phục danh mục '{row['category_name']}'.",
    }
