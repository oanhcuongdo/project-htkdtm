import math
from datetime import datetime, timezone, timedelta
from typing import Optional
from sqlalchemy import text
from sqlalchemy.orm import Session

VN_TZ = timezone(timedelta(hours=7))

VN_DAY_NAMES = {
    0: "Thứ Hai",
    1: "Thứ Ba",
    2: "Thứ Tư",
    3: "Thứ Năm",
    4: "Thứ Sáu",
    5: "Thứ Bảy",
    6: "Chủ Nhật",
}


class DataNormalizer:
    """Chuẩn hóa múi giờ Asia/Ho_Chi_Minh, số tiền và tự động ánh xạ các bảng Dimension."""

    @staticmethod
    def to_vn_datetime(dt: datetime) -> datetime:
        if dt.tzinfo is None:
            return dt.replace(tzinfo=VN_TZ)
        return dt.astimezone(VN_TZ)

    @staticmethod
    def to_date_id(dt: datetime) -> int:
        return int(dt.strftime("%Y%m%d%H"))

    @staticmethod
    def ensure_dim_date(db: Session, dt: datetime) -> int:
        vn_dt = DataNormalizer.to_vn_datetime(dt)
        date_id = DataNormalizer.to_date_id(vn_dt)

        exists = db.execute(
            text("SELECT 1 FROM dim_date WHERE date_id = :date_id"),
            {"date_id": date_id},
        ).first()

        if not exists:
            py_weekday = vn_dt.weekday()  # 0=Mon, 6=Sun
            # Quy chuẩn dim_date: 1=Chủ Nhật, 2=Thứ Hai ... 7=Thứ Bảy
            dow = 1 if py_weekday == 6 else py_weekday + 2
            db.execute(
                text("""
                    INSERT INTO dim_date (
                        date_id, full_date, year, quarter, month, day, hour,
                        day_of_week, day_name, is_weekend
                    ) VALUES (
                        :date_id, :full_date, :year, :quarter, :month, :day, :hour,
                        :dow, :day_name, :is_weekend
                    ) ON CONFLICT (date_id) DO NOTHING
                """),
                {
                    "date_id": date_id,
                    "full_date": vn_dt.date(),
                    "year": vn_dt.year,
                    "quarter": (vn_dt.month - 1) // 3 + 1,
                    "month": vn_dt.month,
                    "day": vn_dt.day,
                    "hour": vn_dt.hour,
                    "dow": dow,
                    "day_name": VN_DAY_NAMES[py_weekday],
                    "is_weekend": py_weekday >= 5,
                },
            )
        return date_id

    @staticmethod
    def resolve_account_id(db: Session, bank_name: str, account_mask: Optional[str] = None, user_id: int = 1) -> int:
        clean_bank = (bank_name or "Ngân hàng khác").strip()
        clean_mask = (account_mask or "").strip() or None

        if clean_mask:
            # 1. Tìm chính xác theo (user_id, bank_name, account_number_mask) để tách biệt nhiều STK cùng 1 ngân hàng
            exact_row = db.execute(
                text("""
                    SELECT account_id FROM dim_account
                    WHERE user_id = :uid AND LOWER(bank_name) = LOWER(:bank)
                      AND account_number_mask = :mask
                    LIMIT 1
                """),
                {"uid": user_id, "bank": clean_bank, "mask": clean_mask},
            ).first()
            if exact_row:
                return int(exact_row[0])

            # 2. Nếu user có tài khoản cùng ngân hàng nhưng chưa gắn STK (NULL / N/A), cập nhật mask cho tài khoản đó
            unmasked_row = db.execute(
                text("""
                    SELECT account_id FROM dim_account
                    WHERE user_id = :uid AND LOWER(bank_name) = LOWER(:bank)
                      AND (account_number_mask IS NULL OR account_number_mask IN ('', 'N/A'))
                    LIMIT 1
                """),
                {"uid": user_id, "bank": clean_bank},
            ).first()
            if unmasked_row:
                db.execute(
                    text("UPDATE dim_account SET account_number_mask = :mask WHERE account_id = :aid"),
                    {"mask": clean_mask, "aid": int(unmasked_row[0])},
                )
                return int(unmasked_row[0])
        else:
            row = db.execute(
                text("SELECT account_id FROM dim_account WHERE user_id = :uid AND LOWER(bank_name) = LOWER(:bank) LIMIT 1"),
                {"uid": user_id, "bank": clean_bank},
            ).first()
            if row:
                return int(row[0])

        acc_type = "EWALLET" if clean_bank.lower() in ("momo", "zalopay", "shopeepay") else (
            "CASH" if clean_bank.upper() == "CASH" else "BANK"
        )
        display_name = f"Tài khoản {clean_bank} ({clean_mask})" if clean_mask else f"Tài khoản {clean_bank}"
        inserted = db.execute(
            text("""
                INSERT INTO dim_account (user_id, account_name, bank_name, account_number_mask, account_type, currency, is_active)
                VALUES (:uid, :acc_name, :bank_name, :mask, :acc_type, 'VND', TRUE)
                RETURNING account_id
            """),
            {
                "uid": user_id,
                "acc_name": display_name,
                "bank_name": clean_bank,
                "mask": clean_mask or "N/A",
                "acc_type": acc_type,
            },
        ).first()
        return int(inserted[0])

    @staticmethod
    def normalize_amount_and_direction(amount: float, direction: str, is_internal: bool):
        if direction not in {"INCOME", "EXPENSE", "TRANSFER"}:
            raise ValueError(f"Chiều giao dịch không hợp lệ: {direction!r}")

        try:
            abs_val = abs(float(amount))
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Số tiền giao dịch không hợp lệ: {amount!r}") from exc
        if not math.isfinite(abs_val) or abs_val == 0:
            raise ValueError("Số tiền giao dịch phải hữu hạn và khác 0.")

        if is_internal:
            return -abs_val, "TRANSFER"
        if direction == "TRANSFER":
            return -abs_val, "TRANSFER"
        if direction == "INCOME":
            return abs_val, "INCOME"
        return -abs_val, "EXPENSE"
