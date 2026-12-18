"""
API Sổ Chi Tiết Dòng Tiền (Cashflow Ledger & CSV Audit).
Toàn bộ endpoint đều bắt buộc xác thực JWT (`get_current_user`) và khóa cứng `WHERE f.user_id = :uid`.
"""

import csv
import io
import math
from datetime import date
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from api.dependencies import get_db
from api.security import get_current_user
from ai_service.personal_rule_engine import PersonalRuleEngine
from etl_pipeline.balance_engine import BalanceEngine

router = APIRouter(prefix="/api/v1/transactions", tags=["Cashflow Detail Ledger"])

VALID_DIRECTIONS = {"INCOME", "EXPENSE", "TRANSFER"}
VALID_SOURCES = {"CSV", "PDF", "EMAIL", "TELEGRAM", "MANUAL", "OPEN_BANKING"}
SORT_CLAUSES = {
    "date_desc": "d.full_date DESC, f.created_at DESC, f.transaction_id DESC",
    "date_asc": "d.full_date ASC, f.created_at ASC, f.transaction_id ASC",
    "amount_desc": "ABS(f.amount) DESC, d.full_date DESC, f.transaction_id DESC",
    "amount_asc": "ABS(f.amount) ASC, d.full_date DESC, f.transaction_id DESC",
}


class UpdateCategoryRequest(BaseModel):
    category_id: int = Field(..., ge=1, description="Mã danh mục mới trong dim_category")
    remember_rule: bool = Field(default=False, description="Ghi nhớ quy tắc phân loại cho AI các lần sau (HITL)")
    match_field: str = Field(default="COUNTERPARTY", description="COUNTERPARTY | DESCRIPTION | ANY")
    match_pattern: Optional[str] = Field(default=None, max_length=200, description="Từ khóa đối khớp (tự suy nếu bỏ trống)")
    match_direction: Optional[str] = Field(default=None, description="Khóa theo chiều giao dịch (INCOME/EXPENSE/ALL)")
    apply_to_existing: bool = Field(default=False, description="Áp dụng ngay cho các giao dịch cũ khớp quy tắc")


class CalibrateBalanceRequest(BaseModel):
    current_balance: float = Field(..., ge=0, description="Số dư hiện tại chính xác theo app ngân hàng (VND)")


def _parse_iso_date(raw: Optional[str], field_name: str) -> Optional[date]:
    if not raw or not raw.strip():
        return None
    try:
        return date.fromisoformat(raw.strip())
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Tham số '{field_name}' phải có định dạng YYYY-MM-DD.",
        ) from exc


def _build_filters(
    user_id: int,
    direction: Optional[str],
    source_type: Optional[str],
    category_id: Optional[int],
    account_id: Optional[int],
    date_from: Optional[str],
    date_to: Optional[str],
    search: Optional[str],
    only_anomalies: bool,
    include_internal: bool,
) -> Tuple[str, Dict[str, Any]]:
    clauses: List[str] = ["f.user_id = :uid"]
    params: Dict[str, Any] = {"uid": int(user_id)}

    if direction and direction.strip():
        d_val = direction.strip().upper()
        if d_val not in VALID_DIRECTIONS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"direction '{direction}' không hợp lệ. Chỉ chấp nhận: INCOME, EXPENSE, TRANSFER.",
            )
        clauses.append("f.direction = :direction")
        params["direction"] = d_val

    if source_type and source_type.strip():
        s_val = source_type.strip().upper()
        if s_val not in VALID_SOURCES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"source_type '{source_type}' không hợp lệ. Chỉ chấp nhận: CSV, PDF, EMAIL, TELEGRAM, MANUAL, OPEN_BANKING.",
            )
        clauses.append("f.source_type = :source_type")
        params["source_type"] = s_val

    if category_id is not None:
        clauses.append("f.category_id = :category_id")
        params["category_id"] = int(category_id)

    if account_id is not None:
        clauses.append("f.account_id = :account_id")
        params["account_id"] = int(account_id)

    parsed_from = _parse_iso_date(date_from, "date_from")
    parsed_to = _parse_iso_date(date_to, "date_to")
    if parsed_from and parsed_to and parsed_from > parsed_to:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="'date_from' không được lớn hơn 'date_to'.",
        )
    if parsed_from:
        clauses.append("d.full_date >= :date_from")
        params["date_from"] = parsed_from
    if parsed_to:
        clauses.append("d.full_date <= :date_to")
        params["date_to"] = parsed_to

    if only_anomalies:
        clauses.append("f.is_anomaly = TRUE")

    if not include_internal:
        clauses.append("f.is_internal_transfer = FALSE")

    if search and search.strip():
        clauses.append(
            """(
                COALESCE(f.clean_description, '') ILIKE :kw
                OR COALESCE(f.raw_description, '') ILIKE :kw
                OR COALESCE(f.counterparty_name, '') ILIKE :kw
                OR COALESCE(f.counterparty_account_mask, '') ILIKE :kw
                OR COALESCE(f.counterparty_bank, '') ILIKE :kw
                OR COALESCE(f.reference_code, '') ILIKE :kw
                OR COALESCE(a.account_name, '') ILIKE :kw
                OR COALESCE(c.category_name, '') ILIKE :kw
            )"""
        )
        params["kw"] = f"%{search.strip()}%"

    return " AND ".join(clauses), params


BASE_JOIN_SQL = """
FROM fact_transactions f
JOIN dim_date d ON f.date_id = d.date_id
JOIN dim_category c ON f.category_id = c.category_id
JOIN dim_account a ON f.account_id = a.account_id
LEFT JOIN dim_merchant m ON f.merchant_id = m.merchant_id
"""

SELECT_FIELDS_SQL = """
SELECT
    f.transaction_id,
    d.full_date::TEXT AS full_date,
    d.year,
    d.month,
    d.day,
    d.hour,
    d.day_name,
    f.amount::FLOAT AS amount,
    ABS(f.amount)::FLOAT AS abs_amount,
    f.balance_after::FLOAT AS balance_after,
    COALESCE(f.balance_is_estimated, FALSE) AS balance_is_estimated,
    f.direction,
    c.category_id,
    c.category_name,
    c.parent_category,
    c.category_type,
    COALESCE(NULLIF(TRIM(f.counterparty_name), ''), m.merchant_name, 'Khác / Cá nhân') AS counterparty_name,
    COALESCE(NULLIF(TRIM(f.counterparty_account_mask), ''), 'N/A') AS counterparty_account_mask,
    COALESCE(NULLIF(TRIM(f.counterparty_bank), ''), '') AS counterparty_bank,
    a.account_id,
    a.account_name,
    a.bank_name,
    COALESCE(NULLIF(TRIM(a.account_number_mask), ''), 'N/A') AS account_number_mask,
    COALESCE(f.clean_description, f.raw_description) AS clean_description,
    f.raw_description,
    f.reference_code,
    f.source_type,
    f.is_internal_transfer,
    f.is_anomaly,
    COALESCE(f.anomaly_score, 0)::FLOAT AS anomaly_score,
    f.sender_account_number,
    f.receiver_account_number,
    f.sender_bank_name,
    f.receiver_bank_name,
    f.transaction_type,
    f.transaction_message,
    f.transaction_status,
    f.created_at::TEXT AS created_at
"""


@router.get("")
def list_transactions(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    direction: Optional[str] = Query(default=None),
    source_type: Optional[str] = Query(default=None),
    category_id: Optional[int] = Query(default=None, ge=1),
    account_id: Optional[int] = Query(default=None, ge=1),
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    only_anomalies: bool = Query(default=False),
    include_internal: bool = Query(default=True),
    sort_by: str = Query(default="date_desc"),
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Lấy sổ chi tiết dòng tiền của riêng user đang đăng nhập (hỗ trợ đa tài khoản ngân hàng)."""
    uid = int(current_user["user_id"])
    order_clause = SORT_CLAUSES.get(sort_by)
    if not order_clause:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"sort_by '{sort_by}' không hợp lệ. Chỉ chấp nhận: {', '.join(SORT_CLAUSES.keys())}.",
        )

    where_sql, params = _build_filters(
        user_id=uid,
        direction=direction,
        source_type=source_type,
        category_id=category_id,
        account_id=account_id,
        date_from=date_from,
        date_to=date_to,
        search=search,
        only_anomalies=only_anomalies,
        include_internal=include_internal,
    )

    summary_row = db.execute(
        text(f"""
            SELECT
                COUNT(f.transaction_id) AS transaction_count,
                COALESCE(SUM(CASE WHEN f.direction = 'INCOME' AND f.is_internal_transfer = FALSE THEN f.amount ELSE 0 END), 0)::FLOAT AS total_income,
                COALESCE(SUM(CASE WHEN f.direction = 'EXPENSE' AND f.is_internal_transfer = FALSE THEN ABS(f.amount) ELSE 0 END), 0)::FLOAT AS total_expense,
                COALESCE(SUM(CASE WHEN f.is_internal_transfer = TRUE THEN ABS(f.amount) ELSE 0 END), 0)::FLOAT AS internal_transfer_total,
                COALESCE(SUM(CASE WHEN f.is_anomaly = TRUE THEN 1 ELSE 0 END), 0)::INT AS anomaly_count
            {BASE_JOIN_SQL}
            WHERE {where_sql}
        """),
        params,
    ).mappings().first()

    total_items = int(summary_row["transaction_count"]) if summary_row else 0
    total_income = float(summary_row["total_income"]) if summary_row else 0.0
    total_expense = float(summary_row["total_expense"]) if summary_row else 0.0
    total_pages = max(1, math.ceil(total_items / page_size)) if total_items > 0 else 1

    # Lấy số dư mới nhất của TỪNG tài khoản ngân hàng của user bằng DISTINCT ON (f.account_id)
    bal_params: Dict[str, Any] = {"uid": uid}
    bal_acc_clause = ""
    if account_id is not None:
        bal_acc_clause = " AND f.account_id = :account_id"
        bal_params["account_id"] = int(account_id)

    account_balance_rows = db.execute(
        text(f"""
            SELECT DISTINCT ON (f.account_id)
                f.account_id,
                a.account_name,
                a.bank_name,
                COALESCE(NULLIF(TRIM(a.account_number_mask), ''), 'N/A') AS account_number_mask,
                f.balance_after::FLOAT AS balance,
                COALESCE(f.balance_is_estimated, FALSE) AS is_estimated,
                d.full_date::TEXT AS balance_as_of
            FROM fact_transactions f
            JOIN dim_date d ON f.date_id = d.date_id
            JOIN dim_account a ON f.account_id = a.account_id
            WHERE f.user_id = :uid AND f.balance_after IS NOT NULL{bal_acc_clause}
            ORDER BY f.account_id, d.full_date DESC, f.created_at DESC, f.transaction_id DESC
        """),
        bal_params,
    ).mappings().all()

    account_balances = [
        {
            "account_id": int(r["account_id"]),
            "account_name": r["account_name"],
            "bank_name": r["bank_name"],
            "account_number_mask": r["account_number_mask"],
            "balance": round(float(r["balance"]), 2),
            "is_estimated": bool(r.get("is_estimated", False)),
            "balance_as_of": r["balance_as_of"],
        }
        for r in account_balance_rows
    ]
    if account_balances:
        current_balance = round(sum(b["balance"] for b in account_balances), 2)
        current_balance_is_estimated = any(b["is_estimated"] for b in account_balances)
        latest_entry = max(account_balances, key=lambda b: b["balance_as_of"] or "")
        current_balance_as_of = latest_entry["balance_as_of"]
        current_balance_account = (
            latest_entry["account_name"]
            if len(account_balances) == 1
            else f"{len(account_balances)} tài khoản ngân hàng"
        )
        current_balance_bank = (
            latest_entry["bank_name"]
            if len(account_balances) == 1
            else " + ".join(dict.fromkeys(b["bank_name"] for b in account_balances))
        )
    else:
        current_balance = None
        current_balance_is_estimated = False
        current_balance_as_of = None
        current_balance_account = None
        current_balance_bank = None

    offset = (page - 1) * page_size
    list_params = {**params, "lim": page_size, "off": offset}
    rows = db.execute(
        text(f"""
            {SELECT_FIELDS_SQL}
            {BASE_JOIN_SQL}
            WHERE {where_sql}
            ORDER BY {order_clause}
            LIMIT :lim OFFSET :off
        """),
        list_params,
    ).mappings().all()

    return {
        "user_id": uid,
        "pagination": {
            "page": page,
            "page_size": page_size,
            "total_items": total_items,
            "total_pages": total_pages,
        },
        "summary": {
            "current_balance": current_balance,
            "current_balance_is_estimated": current_balance_is_estimated,
            "current_balance_as_of": current_balance_as_of,
            "current_balance_account": current_balance_account,
            "current_balance_bank": current_balance_bank,
            "account_balances": account_balances,
            "total_income": round(total_income, 2),
            "total_expense": round(total_expense, 2),
            "net_cashflow": round(total_income - total_expense, 2),
            "internal_transfer_total": round(float(summary_row["internal_transfer_total"]) if summary_row else 0.0, 2),
            "anomaly_count": int(summary_row["anomaly_count"]) if summary_row else 0,
            "transaction_count": total_items,
        },
        "items": [dict(r) for r in rows],
    }


@router.get("/categories")
def get_filter_metadata(
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Trả về danh mục chuẩn, danh sách tài khoản ngân hàng và thống kê nguồn dữ liệu của user."""
    uid = int(current_user["user_id"])
    categories = db.execute(
        text("""
            SELECT category_id, category_name, parent_category, category_type
            FROM dim_category
            WHERE is_active = TRUE AND (user_id IS NULL OR user_id = :uid)
            ORDER BY category_type, parent_category, category_name
        """),
        {"uid": uid},
    ).mappings().all()

    sources = db.execute(
        text("""
            SELECT source_type, COUNT(transaction_id)::INT AS tx_count
            FROM fact_transactions
            WHERE user_id = :uid
            GROUP BY source_type
            ORDER BY tx_count DESC
        """),
        {"uid": uid},
    ).mappings().all()

    accounts = db.execute(
        text("""
            SELECT
                a.account_id,
                a.account_name,
                a.bank_name,
                COALESCE(NULLIF(TRIM(a.account_number_mask), ''), 'N/A') AS account_number_mask,
                COUNT(f.transaction_id)::INT AS tx_count
            FROM fact_transactions f
            JOIN dim_account a ON f.account_id = a.account_id
            WHERE f.user_id = :uid
            GROUP BY a.account_id, a.account_name, a.bank_name, a.account_number_mask
            ORDER BY tx_count DESC, a.account_id ASC
        """),
        {"uid": uid},
    ).mappings().all()

    return {
        "user_id": uid,
        "categories": [dict(c) for c in categories],
        "sources": [dict(s) for s in sources],
        "accounts": [dict(a) for a in accounts],
    }


@router.patch("/{transaction_id}/category")
def update_transaction_category(
    transaction_id: int,
    payload: UpdateCategoryRequest,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Cho phép người dùng sửa lại danh mục phân loại của chính giao dịch thuộc user_id của mình."""
    uid = int(current_user["user_id"])

    cat = db.execute(
        text("""
            SELECT category_id, category_name, parent_category
            FROM dim_category
            WHERE category_id = :cid AND is_active = TRUE AND (user_id IS NULL OR user_id = :uid)
        """),
        {"cid": payload.category_id, "uid": uid},
    ).mappings().first()
    if not cat:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Danh mục category_id={payload.category_id} không tồn tại.",
        )

    updated = db.execute(
        text("""
            UPDATE fact_transactions
            SET category_id = :cid
            WHERE transaction_id = :tid AND user_id = :uid
            RETURNING transaction_id, counterparty_name, clean_description, raw_description, direction
        """),
        {"cid": payload.category_id, "tid": transaction_id, "uid": uid},
    ).mappings().first()
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy giao dịch thuộc tài khoản của bạn.",
        )

    saved_rule = None
    retro_count = 0
    if payload.remember_rule:
        raw_pattern = (payload.match_pattern or "").strip()
        effective_field = (payload.match_field or "COUNTERPARTY").strip().upper()
        if not raw_pattern:
            cp_val = (updated.get("counterparty_name") or "").strip()
            if cp_val and cp_val.lower() != "khác / cá nhân":
                raw_pattern = cp_val
                effective_field = "COUNTERPARTY"
            else:
                raw_pattern = (updated.get("clean_description") or updated.get("raw_description") or "").strip()[:80]
                effective_field = "DESCRIPTION"

        effective_dir = payload.match_direction
        if effective_dir is None:
            effective_dir = updated.get("direction")
        elif str(effective_dir).strip().upper() == "ALL":
            effective_dir = None

        try:
            saved_rule = PersonalRuleEngine.upsert_rule(
                db=db,
                user_id=uid,
                match_field=effective_field,
                match_pattern=raw_pattern,
                category_id=payload.category_id,
                direction=effective_dir,
            )
            if payload.apply_to_existing:
                retro_count = PersonalRuleEngine.apply_rule_to_history(
                    db=db,
                    user_id=uid,
                    rule_id=saved_rule["rule_id"],
                )
                saved_rule["hit_count"] = int(saved_rule["hit_count"]) + retro_count
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    db.commit()
    return {
        "status": "updated",
        "transaction_id": int(updated["transaction_id"]),
        "category_id": int(cat["category_id"]),
        "category_name": cat["category_name"],
        "parent_category": cat["parent_category"],
        "rule_saved": saved_rule is not None,
        "rule": saved_rule,
        "retroactive_updated_count": retro_count,
    }


@router.post("/accounts/{account_id}/calibrate-balance")
def calibrate_account_balance(
    account_id: int,
    payload: CalibrateBalanceRequest,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Chốt mốc số dư hiện tại cho 1 tài khoản ngân hàng của chính user đang đăng nhập.
    Hữu ích cho tài khoản chỉ liên kết qua SePay API (chưa có sao kê CSV) để từ đó trở đi
    mọi giao dịch SePay mới sẽ tự cộng/trừ cập nhật số dư theo thời gian thực.
    """
    uid = int(current_user["user_id"])
    acc = db.execute(
        text("""
            SELECT account_id, account_name, bank_name, account_number_mask
            FROM dim_account
            WHERE account_id = :aid AND user_id = :uid
            LIMIT 1
        """),
        {"aid": int(account_id), "uid": uid},
    ).mappings().first()

    if not acc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy tài khoản ngân hàng thuộc quyền sở hữu của bạn.",
        )

    try:
        res = BalanceEngine.calibrate_account_balance(
            db=db,
            user_id=uid,
            account_id=int(account_id),
            current_balance=payload.current_balance,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    db.commit()
    return {
        "status": "calibrated",
        "account_name": acc["account_name"],
        "bank_name": acc["bank_name"],
        "account_number_mask": acc["account_number_mask"],
        **res,
        "message": (
            f"Đã chốt mốc số dư {int(round(res['calibrated_balance'])):,} đ cho {acc['bank_name']} "
            f"({acc['account_number_mask']}). Các giao dịch SePay mới sẽ tự cộng/trừ từ mốc này."
        ),
    }


@router.get("/export")
def export_transactions_csv(
    direction: Optional[str] = Query(default=None),
    source_type: Optional[str] = Query(default=None),
    category_id: Optional[int] = Query(default=None, ge=1),
    account_id: Optional[int] = Query(default=None, ge=1),
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    only_anomalies: bool = Query(default=False),
    include_internal: bool = Query(default=True),
    sort_by: str = Query(default="date_desc"),
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Xuất file CSV sạch (UTF-8 BOM cho Excel) theo đúng bộ lọc và user_id đang đăng nhập."""
    uid = int(current_user["user_id"])
    order_clause = SORT_CLAUSES.get(sort_by, SORT_CLAUSES["date_desc"])
    where_sql, params = _build_filters(
        user_id=uid,
        direction=direction,
        source_type=source_type,
        category_id=category_id,
        account_id=account_id,
        date_from=date_from,
        date_to=date_to,
        search=search,
        only_anomalies=only_anomalies,
        include_internal=include_internal,
    )

    rows = db.execute(
        text(f"""
            {SELECT_FIELDS_SQL}
            {BASE_JOIN_SQL}
            WHERE {where_sql}
            ORDER BY {order_clause}
            LIMIT 5000
        """),
        params,
    ).mappings().all()

    buf = io.StringIO()
    buf.write("\ufeff")  # UTF-8 BOM để mở trực tiếp trên Excel không lỗi dấu tiếng Việt
    writer = csv.writer(buf)
    writer.writerow([
        "Mã GD",
        "Ngày",
        "Giờ",
        "Chiều",
        "Số tiền (VND)",
        "Số dư sau GD (VND)",
        "Danh mục",
        "Đối tác",
        "Số TK đối tác",
        "Ngân hàng đối tác",
        "Tài khoản nguồn",
        "Nội dung giao dịch",
        "Mã tham chiếu",
        "Nguồn nạp",
        "Chuyển nội bộ",
        "Bất thường AI",
    ])

    for r in rows:
        bal = "" if r["balance_after"] is None else int(round(float(r["balance_after"])))
        writer.writerow([
            r["transaction_id"],
            r["full_date"],
            f"{int(r['hour']):02d}:00",
            r["direction"],
            int(round(float(r["amount"]))),
            bal,
            r["category_name"],
            r["counterparty_name"],
            r["counterparty_account_mask"],
            r["counterparty_bank"],
            r["account_name"],
            r["clean_description"],
            r["reference_code"] or "",
            r["source_type"],
            "Có" if r["is_internal_transfer"] else "Không",
            "Có" if r["is_anomaly"] else "Không",
        ])

    buf.seek(0)
    filename = f"chi_tiet_dong_tien_u{uid}.csv"
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
