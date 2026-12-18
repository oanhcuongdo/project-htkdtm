"""
BalanceEngine — Tính và đồng bộ Số dư Lũy kế theo Thời gian thực (Anchor-based Chronological Running Balance).

Nguyên lý:
1. Các giao dịch mang số dư chính xác trực tiếp từ ngân hàng (sao kê CSV/Excel/PDF, API có `accumulated`,
   hoặc mốc do người dùng tự chốt qua API hiệu chỉnh) có `balance_is_estimated = FALSE` và đóng vai trò
   là **Mốc Neo Số Dư (Bank Anchor)**.
2. Các giao dịch từ kênh không kèm số dư lũy kế (như SePay MB Bank / Sacombank, Email, Telegram OCR)
   khi được nạp vào kho dữ liệu sẽ tự động kích hoạt tính lại chuỗi số dư theo đúng thứ tự thời gian
   (`full_date ASC, created_at ASC, transaction_id ASC`):
   - Quét xuôi (Forward pass): từ mỗi Mốc Neo, cộng/trừ `amount` có dấu của các giao dịch kế tiếp và
     gắn cờ `balance_is_estimated = TRUE`. Khi gặp Mốc Neo mới hơn (VD: người dùng tải thêm sao kê tháng mới),
     tự động tái neo về số dư chính xác của ngân hàng.
   - Quét ngược (Backward pass): nếu trước Mốc Neo đầu tiên vẫn còn giao dịch chưa có số dư (VD: người dùng
     chốt số dư hiện tại cho tài khoản Sacombank chỉ dùng SePay), tự động suy ngược `prev = curr - amount`
     để toàn bộ lịch sử tài khoản nhất quán từng đồng.
"""

from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy import text
from sqlalchemy.orm import Session


class BalanceEngine:
    """Động cơ tính số dư lũy kế thời gian thực cho từng cặp (user_id, account_id)."""

    @staticmethod
    def recalculate_account_balances(db: Session, user_id: int, account_id: int) -> Dict[str, Any]:
        """Tính lại toàn bộ số dư ước tính còn thiếu/cần cập nhật cho 1 tài khoản theo trình tự thời gian."""
        rows = db.execute(
            text("""
                SELECT
                    f.transaction_id,
                    f.amount::FLOAT AS amount,
                    f.balance_after::FLOAT AS balance_after,
                    COALESCE(f.balance_is_estimated, FALSE) AS balance_is_estimated
                FROM fact_transactions f
                JOIN dim_date d ON f.date_id = d.date_id
                WHERE f.user_id = :uid AND f.account_id = :acc_id
                ORDER BY d.full_date ASC, f.created_at ASC, f.transaction_id ASC
            """),
            {"uid": int(user_id), "acc_id": int(account_id)},
        ).mappings().all()

        if not rows:
            return {
                "user_id": int(user_id),
                "account_id": int(account_id),
                "updated_rows": 0,
                "latest_balance": None,
                "latest_is_estimated": False,
            }

        items: List[Dict[str, Any]] = [
            {
                "transaction_id": int(r["transaction_id"]),
                "amount": float(r["amount"]),
                "orig_balance": float(r["balance_after"]) if r["balance_after"] is not None else None,
                "orig_estimated": bool(r["balance_is_estimated"]),
                "new_balance": float(r["balance_after"]) if r["balance_after"] is not None else None,
                "new_estimated": bool(r["balance_is_estimated"]),
                "is_anchor": (r["balance_after"] is not None) and (not bool(r["balance_is_estimated"])),
            }
            for r in rows
        ]

        first_anchor_idx: Optional[int] = None
        running: Optional[float] = None

        # 1. Quét xuôi từ mốc neo gần nhất trước đó
        for idx, it in enumerate(items):
            if it["is_anchor"]:
                if first_anchor_idx is None:
                    first_anchor_idx = idx
                running = round(float(it["orig_balance"]), 2)
                it["new_balance"] = running
                it["new_estimated"] = False
            elif running is not None:
                running = round(running + it["amount"], 2)
                it["new_balance"] = running
                it["new_estimated"] = True

        # 2. Quét ngược cho các giao dịch đứng trước mốc neo đầu tiên (nếu có)
        if first_anchor_idx is not None and first_anchor_idx > 0:
            next_balance = float(items[first_anchor_idx]["new_balance"])
            next_amount = float(items[first_anchor_idx]["amount"])
            for idx in range(first_anchor_idx - 1, -1, -1):
                it = items[idx]
                prev_balance = round(next_balance - next_amount, 2)
                it["new_balance"] = prev_balance
                it["new_estimated"] = True
                next_balance = prev_balance
                next_amount = float(it["amount"])

        # 3. Chỉ cập nhật các dòng thực sự thay đổi số dư hoặc cờ ước tính
        updated_rows = 0
        for it in items:
            if it["new_balance"] is None:
                continue
            orig_b = it["orig_balance"]
            same_balance = orig_b is not None and abs(orig_b - it["new_balance"]) < 0.005
            same_flag = it["orig_estimated"] == it["new_estimated"]
            if not (same_balance and same_flag):
                db.execute(
                    text("""
                        UPDATE fact_transactions
                        SET balance_after = :bal,
                            balance_is_estimated = :est
                        WHERE transaction_id = :tid AND user_id = :uid
                    """),
                    {
                        "bal": it["new_balance"],
                        "est": it["new_estimated"],
                        "tid": it["transaction_id"],
                        "uid": int(user_id),
                    },
                )
                updated_rows += 1

        latest = items[-1]
        return {
            "user_id": int(user_id),
            "account_id": int(account_id),
            "updated_rows": updated_rows,
            "latest_balance": latest["new_balance"],
            "latest_is_estimated": latest["new_estimated"],
        }

    @staticmethod
    def calibrate_account_balance(
        db: Session,
        user_id: int,
        account_id: int,
        current_balance: float,
    ) -> Dict[str, Any]:
        """
        Chốt mốc số dư thật mới nhất cho 1 tài khoản (dùng cho tài khoản chỉ kết nối SePay
        chưa từng tải sao kê CSV, hoặc khi người dùng muốn đồng bộ lại đúng số dư trên app ngân hàng).
        """
        latest_row = db.execute(
            text("""
                SELECT f.transaction_id, d.full_date::TEXT AS full_date
                FROM fact_transactions f
                JOIN dim_date d ON f.date_id = d.date_id
                WHERE f.user_id = :uid AND f.account_id = :acc_id
                ORDER BY d.full_date DESC, f.created_at DESC, f.transaction_id DESC
                LIMIT 1
            """),
            {"uid": int(user_id), "acc_id": int(account_id)},
        ).mappings().first()

        if not latest_row:
            raise ValueError("Tài khoản ngân hàng này chưa có giao dịch nào để chốt mốc số dư.")

        anchor_tid = int(latest_row["transaction_id"])
        rounded_bal = round(float(current_balance), 2)

        db.execute(
            text("""
                UPDATE fact_transactions
                SET balance_after = :bal,
                    balance_is_estimated = FALSE
                WHERE transaction_id = :tid AND user_id = :uid
            """),
            {"bal": rounded_bal, "tid": anchor_tid, "uid": int(user_id)},
        )

        recalc = BalanceEngine.recalculate_account_balances(db, user_id=int(user_id), account_id=int(account_id))
        return {
            "account_id": int(account_id),
            "anchor_transaction_id": anchor_tid,
            "anchor_date": latest_row["full_date"],
            "calibrated_balance": rounded_bal,
            "recalculated_rows": recalc["updated_rows"],
        }

    @staticmethod
    def recalculate_all_accounts(db: Session, user_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """Chạy tính lại số dư cho toàn bộ tài khoản (hoặc tất cả tài khoản của 1 user)."""
        params: Dict[str, Any] = {}
        where = ""
        if user_id is not None:
            where = "WHERE user_id = :uid"
            params["uid"] = int(user_id)

        pairs: List[Tuple[int, int]] = [
            (int(r[0]), int(r[1]))
            for r in db.execute(
                text(f"SELECT DISTINCT user_id, account_id FROM fact_transactions {where} ORDER BY 1, 2"),
                params,
            ).fetchall()
        ]
        return [BalanceEngine.recalculate_account_balances(db, uid, aid) for uid, aid in pairs]
