"""
PersonalRuleEngine — Động cơ Học từ Chỉnh sửa của Người dùng (Human-in-the-Loop).

- Cô lập tuyệt đối theo `user_id` (quy tắc của User A không bao giờ ảnh hưởng User B).
- Hỗ trợ đối khớp tiếng Việt không phân biệt dấu, chữ hoa/thường và khoảng trắng thừa.
- Hoạt động ở Tầng 0 (ưu tiên cao nhất) trong `ETLPipelineRunner`, ghi đè cả luật tổng quát
  và mô hình NLP cho mọi nguồn giao dịch (SePay Open Banking, CSV/Excel/PDF, Email, Telegram OCR).
- Hỗ trợ áp dụng hồi tố (retroactive) lên toàn bộ giao dịch lịch sử của người dùng.
"""

import re
import unicodedata
from typing import Any, Dict, List, Optional
from sqlalchemy import text
from sqlalchemy.orm import Session

VALID_MATCH_FIELDS = {"COUNTERPARTY", "DESCRIPTION", "ANY"}
VALID_DIRECTIONS = {"INCOME", "EXPENSE", "TRANSFER"}
FIELD_SPECIFICITY = {"COUNTERPARTY": 3, "DESCRIPTION": 2, "ANY": 1}


def normalize_pattern(raw: Optional[str]) -> str:
    """Chuẩn hóa chuỗi tiếng Việt về dạng không dấu, chữ thường, gọn khoảng trắng."""
    if not raw:
        return ""
    text_val = str(raw).replace("đ", "d").replace("Đ", "D")
    nfkd = unicodedata.normalize("NFKD", text_val)
    stripped = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", stripped.lower()).strip()


def rule_matches_record(
    match_field: str,
    normalized_pattern: str,
    rule_direction: Optional[str],
    raw_description: Optional[str],
    clean_description: Optional[str],
    counterparty_name: Optional[str],
    tx_direction: Optional[str],
) -> bool:
    """Kiểm tra 1 quy tắc cá nhân có khớp với 1 bản ghi giao dịch hay không."""
    if not normalized_pattern:
        return False

    norm_tx_dir = (tx_direction or "").strip().upper()
    if rule_direction and rule_direction.strip().upper() != norm_tx_dir:
        return False

    cp_norm = normalize_pattern(counterparty_name)
    desc_norm = normalize_pattern(f"{raw_description or ''} {clean_description or ''}")

    field = (match_field or "ANY").strip().upper()
    if field == "COUNTERPARTY":
        return bool(cp_norm) and normalized_pattern in cp_norm
    if field == "DESCRIPTION":
        return bool(desc_norm) and normalized_pattern in desc_norm
    return (bool(cp_norm) and normalized_pattern in cp_norm) or (bool(desc_norm) and normalized_pattern in desc_norm)


def rank_matching_rules(rules: List[Dict[str, Any]], tx_direction: Optional[str]) -> Optional[Dict[str, Any]]:
    """Chọn quy tắc cụ thể nhất khi có nhiều quy tắc cùng khớp."""
    if not rules:
        return None
    norm_dir = (tx_direction or "").strip().upper()

    def _sort_key(r: Dict[str, Any]):
        r_dir = (r.get("direction") or "").strip().upper()
        dir_exact = 1 if (r_dir and r_dir == norm_dir) else 0
        field_rank = FIELD_SPECIFICITY.get((r.get("match_field") or "ANY").upper(), 1)
        pattern_len = len(r.get("normalized_pattern") or "")
        priority = int(r.get("priority") or 100)
        rule_id = int(r.get("rule_id") or 0)
        return (dir_exact, field_rank, pattern_len, priority, rule_id)

    return max(rules, key=_sort_key)


class PersonalRuleEngine:
    """Quản lý và thực thi quy tắc phân loại cá nhân học từ người dùng (HITL)."""

    @staticmethod
    def match_transaction(
        db: Session,
        user_id: int,
        raw_description: Optional[str],
        clean_description: Optional[str],
        counterparty_name: Optional[str],
        direction: Optional[str],
        increment_hit: bool = True,
    ) -> Optional[Dict[str, Any]]:
        """Tìm quy tắc cá nhân khớp tốt nhất cho 1 giao dịch sắp nạp của `user_id`."""
        rows = db.execute(
            text("""
                SELECT
                    r.rule_id,
                    r.match_field,
                    r.match_pattern,
                    r.normalized_pattern,
                    r.direction,
                    r.category_id,
                    r.priority,
                    c.category_name,
                    c.parent_category
                FROM user_category_rules r
                JOIN dim_category c ON c.category_id = r.category_id
                WHERE r.user_id = :uid
                  AND r.is_active = TRUE
                  AND c.is_active = TRUE
                  AND (c.user_id IS NULL OR c.user_id = :uid)
            """),
            {"uid": int(user_id)},
        ).mappings().all()

        matched = [
            dict(r)
            for r in rows
            if rule_matches_record(
                match_field=r["match_field"],
                normalized_pattern=r["normalized_pattern"],
                rule_direction=r["direction"],
                raw_description=raw_description,
                clean_description=clean_description,
                counterparty_name=counterparty_name,
                tx_direction=direction,
            )
        ]

        best = rank_matching_rules(matched, tx_direction=direction)
        if not best:
            return None

        if increment_hit:
            db.execute(
                text("""
                    UPDATE user_category_rules
                    SET hit_count = hit_count + 1,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE rule_id = :rid AND user_id = :uid
                """),
                {"rid": int(best["rule_id"]), "uid": int(user_id)},
            )

        return {
            "rule_id": int(best["rule_id"]),
            "category_id": int(best["category_id"]),
            "category_name": best["category_name"],
            "parent_category": best["parent_category"],
            "match_field": best["match_field"],
            "match_pattern": best["match_pattern"],
            "direction": best["direction"],
            "source": "PERSONAL_RULE",
        }

    @staticmethod
    def upsert_rule(
        db: Session,
        user_id: int,
        match_field: str,
        match_pattern: str,
        category_id: int,
        direction: Optional[str] = None,
        priority: int = 100,
    ) -> Dict[str, Any]:
        """Tạo mới hoặc cập nhật quy tắc phân loại cá nhân của `user_id`."""
        uid = int(user_id)
        field = (match_field or "COUNTERPARTY").strip().upper()
        if field not in VALID_MATCH_FIELDS:
            raise ValueError("match_field phải là COUNTERPARTY, DESCRIPTION hoặc ANY.")

        clean_pattern = (match_pattern or "").strip()[:200]
        norm_pattern = normalize_pattern(clean_pattern)
        if len(norm_pattern) < 2:
            raise ValueError("Từ khóa quy tắc phải có ít nhất 2 ký tự hợp lệ.")

        norm_dir: Optional[str] = None
        if direction and str(direction).strip():
            d_up = str(direction).strip().upper()
            if d_up != "ALL":
                if d_up not in VALID_DIRECTIONS:
                    raise ValueError("direction phải là INCOME, EXPENSE, TRANSFER hoặc để trống (mọi chiều).")
                norm_dir = d_up

        cat = db.execute(
            text("""
                SELECT category_id, category_name, parent_category
                FROM dim_category
                WHERE category_id = :cid AND is_active = TRUE AND (user_id IS NULL OR user_id = :uid)
                LIMIT 1
            """),
            {"cid": int(category_id), "uid": uid},
        ).mappings().first()
        if not cat:
            raise ValueError("Danh mục đích không tồn tại hoặc đã bị ẩn.")

        existing = db.execute(
            text("""
                SELECT rule_id, hit_count
                FROM user_category_rules
                WHERE user_id = :uid
                  AND match_field = :field
                  AND normalized_pattern = :norm_pat
                  AND COALESCE(direction, 'ALL') = :dir_key
                LIMIT 1
            """),
            {
                "uid": uid,
                "field": field,
                "norm_pat": norm_pattern,
                "dir_key": norm_dir or "ALL",
            },
        ).mappings().first()

        if existing:
            rule_id = int(existing["rule_id"])
            db.execute(
                text("""
                    UPDATE user_category_rules
                    SET match_pattern = :pat,
                        category_id = :cid,
                        priority = :prio,
                        is_active = TRUE,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE rule_id = :rid AND user_id = :uid
                """),
                {
                    "pat": clean_pattern,
                    "cid": int(category_id),
                    "prio": int(priority),
                    "rid": rule_id,
                    "uid": uid,
                },
            )
            hit_count = int(existing["hit_count"])
        else:
            inserted = db.execute(
                text("""
                    INSERT INTO user_category_rules (
                        user_id, match_field, match_pattern, normalized_pattern,
                        direction, category_id, priority, hit_count, is_active
                    ) VALUES (
                        :uid, :field, :pat, :norm_pat,
                        :dir, :cid, :prio, 0, TRUE
                    )
                    RETURNING rule_id
                """),
                {
                    "uid": uid,
                    "field": field,
                    "pat": clean_pattern,
                    "norm_pat": norm_pattern,
                    "dir": norm_dir,
                    "cid": int(category_id),
                    "prio": int(priority),
                },
            ).first()
            rule_id = int(inserted[0])
            hit_count = 0

        return {
            "rule_id": rule_id,
            "user_id": uid,
            "match_field": field,
            "match_pattern": clean_pattern,
            "normalized_pattern": norm_pattern,
            "direction": norm_dir,
            "category_id": int(cat["category_id"]),
            "category_name": cat["category_name"],
            "parent_category": cat["parent_category"],
            "priority": int(priority),
            "hit_count": hit_count,
            "is_active": True,
        }

    @staticmethod
    def apply_rule_to_history(db: Session, user_id: int, rule_id: int) -> int:
        """Áp dụng hồi tố 1 quy tắc cá nhân lên toàn bộ giao dịch lịch sử của chính `user_id`."""
        uid = int(user_id)
        rule = db.execute(
            text("""
                SELECT rule_id, match_field, normalized_pattern, direction, category_id
                FROM user_category_rules
                WHERE rule_id = :rid AND user_id = :uid AND is_active = TRUE
                LIMIT 1
            """),
            {"rid": int(rule_id), "uid": uid},
        ).mappings().first()
        if not rule:
            raise ValueError("Không tìm thấy quy tắc cá nhân thuộc tài khoản của bạn.")

        dir_clause = ""
        params: Dict[str, Any] = {"uid": uid, "target_cid": int(rule["category_id"])}
        if rule["direction"]:
            dir_clause = "AND f.direction = :rdir"
            params["rdir"] = rule["direction"]

        candidates = db.execute(
            text(f"""
                SELECT
                    f.transaction_id,
                    f.raw_description,
                    f.clean_description,
                    COALESCE(NULLIF(TRIM(f.counterparty_name), ''), m.merchant_name, '') AS counterparty_name,
                    f.direction
                FROM fact_transactions f
                LEFT JOIN dim_merchant m ON f.merchant_id = m.merchant_id
                WHERE f.user_id = :uid
                  AND f.category_id <> :target_cid
                  {dir_clause}
            """),
            params,
        ).mappings().all()

        matched_ids = [
            int(row["transaction_id"])
            for row in candidates
            if rule_matches_record(
                match_field=rule["match_field"],
                normalized_pattern=rule["normalized_pattern"],
                rule_direction=rule["direction"],
                raw_description=row["raw_description"],
                clean_description=row["clean_description"],
                counterparty_name=row["counterparty_name"],
                tx_direction=row["direction"],
            )
        ]

        if not matched_ids:
            return 0

        db.execute(
            text("""
                UPDATE fact_transactions
                SET category_id = :target_cid
                WHERE user_id = :uid AND transaction_id = ANY(:tids)
            """),
            {"target_cid": int(rule["category_id"]), "uid": uid, "tids": matched_ids},
        )
        db.execute(
            text("""
                UPDATE user_category_rules
                SET hit_count = hit_count + :cnt,
                    updated_at = CURRENT_TIMESTAMP
                WHERE rule_id = :rid AND user_id = :uid
            """),
            {"cnt": len(matched_ids), "rid": int(rule_id), "uid": uid},
        )
        return len(matched_ids)
