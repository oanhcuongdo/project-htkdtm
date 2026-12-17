"""
RealtimeAlertService — Cảnh báo tức thì qua Telegram Bot khi có giao dịch mới từ SePay Open Banking.

Tính năng:
1. Cô lập tuyệt đối theo `user_id` (Fail-Closed):
   - Ưu tiên `telegram_chat_id` đã mã hóa Fernet trong `user_data_sources` (`TELEGRAM_OCR`, `is_enabled = TRUE`).
   - Chỉ fallback sang biến môi trường `TELEGRAM_CHAT_ID` khi `TELEGRAM_USER_ID` khớp đúng `user_id` này.
2. Cảnh báo đa lớp cho từng giao dịch mới:
   - Biến động số dư (+Thu / -Chi), ngân hàng & số TK đã che, danh mục AI/HITL, số dư realtime mới nhất.
   - Cảnh báo Ngân sách tháng ngay lập tức khi danh mục chi tiêu đạt >= 80% (cảnh báo) hoặc >= 100% (vượt trần).
   - Kiểm tra nhanh giao dịch bất thường theo Z-score trên lịch sử danh mục của user (nếu lệch > 2.5 độ lệch chuẩn).
3. Dùng HTML (`html.escape`) để không bao giờ lỗi định dạng Telegram với ký tự đặc biệt trong nội dung chuyển khoản.
"""

import html
import logging
import os
from datetime import datetime
from typing import Any, Dict, List, Optional
from sqlalchemy import text
from sqlalchemy.orm import Session

from api.dependencies import get_db_session
from api.security import decrypt_config
from .telegram_notifier import TelegramNotifier

logger = logging.getLogger(__name__)

BUDGET_WARN_PCT = 80.0
BUDGET_CRITICAL_PCT = 100.0
MAX_DETAILED_ITEMS = 5


def _fmt_vnd(val: Optional[float], signed: bool = False) -> str:
    if val is None:
        return "0 đ"
    num = int(round(float(val)))
    if signed and num > 0:
        return f"+{num:,} đ".replace(",", ".")
    return f"{num:,} đ".replace(",", ".")


def resolve_user_telegram_chat_id(db: Session, user_id: int) -> Optional[str]:
    """
    Tìm `telegram_chat_id` đã xác thực của đúng `user_id` (fail-closed, không bao giờ gửi chéo user).
    """
    uid = int(user_id)
    row = db.execute(
        text("""
            SELECT config_encrypted, is_enabled
            FROM user_data_sources
            WHERE user_id = :uid AND source_type = 'TELEGRAM_OCR'
            LIMIT 1
        """),
        {"uid": uid},
    ).mappings().first()

    if row and row["is_enabled"] and row["config_encrypted"]:
        cfg = decrypt_config(row["config_encrypted"])
        chat_id = str(cfg.get("telegram_chat_id") or "").strip()
        if chat_id and "demo" not in chat_id.lower():
            return chat_id

    # Fallback an toàn: chỉ cho phép dùng TELEGRAM_CHAT_ID trong .env nếu TELEGRAM_USER_ID khớp đúng user_id này
    env_uid_raw = (os.getenv("TELEGRAM_USER_ID") or "").strip()
    env_chat = (os.getenv("TELEGRAM_CHAT_ID") or "").strip()
    if env_uid_raw.isdigit() and int(env_uid_raw) == uid and env_chat and "demo" not in env_chat.lower():
        return env_chat

    return None


def evaluate_category_budget_status(
    db: Session,
    user_id: int,
    category_id: int,
    year: int,
    month: int,
    monthly_budget: float,
) -> Optional[Dict[str, Any]]:
    """Tính % chi tiêu thực tế tháng hiện tại so với hạn mức ngân sách của danh mục."""
    if not monthly_budget or float(monthly_budget) <= 0:
        return None

    spent = float(
        db.execute(
            text("""
                SELECT COALESCE(SUM(ABS(f.amount)), 0)::FLOAT
                FROM fact_transactions f
                JOIN dim_date d ON f.date_id = d.date_id
                WHERE f.user_id = :uid
                  AND f.category_id = :cid
                  AND d.year = :yr
                  AND d.month = :mo
                  AND f.direction = 'EXPENSE'
                  AND f.is_internal_transfer = FALSE
            """),
            {"uid": int(user_id), "cid": int(category_id), "yr": int(year), "mo": int(month)},
        ).scalar()
        or 0.0
    )

    pct = round((spent / float(monthly_budget)) * 100.0, 1)
    level = "CRITICAL" if pct >= BUDGET_CRITICAL_PCT else ("WARNING" if pct >= BUDGET_WARN_PCT else "OK")
    return {
        "spent": round(spent, 2),
        "monthly_budget": round(float(monthly_budget), 2),
        "pct": pct,
        "level": level,
    }


def evaluate_quick_anomaly(
    db: Session,
    user_id: int,
    transaction_id: int,
    category_id: int,
    abs_amount: float,
) -> Optional[Dict[str, Any]]:
    """
    Kiểm tra nhanh giao dịch chi tiêu mới có vượt bất thường (> mean + 2.5*std)
    so với lịch sử cùng danh mục của user không. Nếu phát hiện, gắn cờ ngay trên DB.
    """
    stats = db.execute(
        text("""
            SELECT
                COUNT(*)::INT AS cnt,
                AVG(ABS(amount))::FLOAT AS avg_amt,
                STDDEV_SAMP(ABS(amount))::FLOAT AS std_amt
            FROM fact_transactions
            WHERE user_id = :uid
              AND category_id = :cid
              AND direction = 'EXPENSE'
              AND is_internal_transfer = FALSE
              AND transaction_id <> :tid
        """),
        {"uid": int(user_id), "cid": int(category_id), "tid": int(transaction_id)},
    ).mappings().first()

    if not stats or int(stats["cnt"] or 0) < 4:
        return None

    avg_amt = float(stats["avg_amt"] or 0.0)
    std_amt = float(stats["std_amt"] or 0.0)
    if std_amt <= 0 or avg_amt <= 0:
        return None

    z_score = (abs_amount - avg_amt) / std_amt
    if z_score >= 2.5 and abs_amount >= avg_amt * 1.8:
        norm_score = round(min(0.99, 0.55 + (z_score - 2.5) * 0.12), 4)
        db.execute(
            text("""
                UPDATE fact_transactions
                SET is_anomaly = TRUE,
                    anomaly_score = GREATEST(COALESCE(anomaly_score, 0), :score)
                WHERE transaction_id = :tid AND user_id = :uid
            """),
            {"score": norm_score, "tid": int(transaction_id), "uid": int(user_id)},
        )
        return {
            "is_anomaly": True,
            "z_score": round(z_score, 2),
            "anomaly_score": norm_score,
            "avg_amt": round(avg_amt, 2),
        }
    return None


def format_realtime_alert_html(
    tx_items: List[Dict[str, Any]],
    channel_label: str = "SePay Open Banking",
    total_new_count: Optional[int] = None,
) -> str:
    """Tạo nội dung cảnh báo Telegram HTML gọn gàng, dễ quét trên điện thoại."""
    total_cnt = total_new_count if total_new_count is not None else len(tx_items)
    header_suffix = f" ({total_cnt} giao dịch)" if total_cnt > 1 else ""
    lines = [
        f"🔔 <b>BIẾN ĐỘNG SỐ DƯ MỚI{header_suffix}</b>",
        f"<i>Nguồn: {html.escape(channel_label)} • {datetime.now().strftime('%d/%m/%Y %H:%M')}</i>",
    ]

    for item in tx_items[:MAX_DETAILED_ITEMS]:
        is_income = item["direction"] == "INCOME"
        is_transfer = item["direction"] == "TRANSFER" or item.get("is_internal_transfer")
        icon = "🔄" if is_transfer else ("🟢" if is_income else "🔴")
        bank_str = html.escape(str(item.get("bank_name") or "Ngân hàng"))
        mask = str(item.get("account_number_mask") or "").strip()
        bank_display = f"{bank_str} ({html.escape(mask)})" if mask and mask != "N/A" else bank_str
        cat_name = html.escape(str(item.get("category_name") or "Chưa phân loại"))
        cp_name = html.escape(str(item.get("counterparty_name") or "Khác / Cá nhân"))
        desc = html.escape(str(item.get("clean_description") or item.get("raw_description") or "")[:90])
        ref_code = html.escape(str(item.get("reference_code") or ""))

        lines.append("")
        lines.append(f"{icon} <b>{_fmt_vnd(item['amount'], signed=True)}</b> | <b>{bank_display}</b>")
        lines.append(f"• Danh mục: <b>{cat_name}</b>")
        if cp_name and cp_name != "Khác / Cá nhân":
            lines.append(f"• Đối tác: {cp_name}")
        if desc:
            lines.append(f"• Nội dung: <i>{desc}</i>")
        if item.get("balance_after") is not None:
            rt_tag = " (Realtime)" if item.get("balance_is_estimated") else ""
            lines.append(f"• Số dư tài khoản: <code>{_fmt_vnd(item['balance_after'])}</code>{rt_tag}")
        if ref_code:
            lines.append(f"• Mã GD: <code>{ref_code}</code>")

        # Cảnh báo ngân sách tháng nếu chạm >= 80% hoặc >= 100%
        budget = item.get("budget_status")
        if budget and budget["level"] == "CRITICAL":
            lines.append(
                f"🚨 <b>VƯỢT NGÂN SÁCH THÁNG ({budget['pct']}%):</b> "
                f"đã chi <code>{_fmt_vnd(budget['spent'])}</code> / <code>{_fmt_vnd(budget['monthly_budget'])}</code>"
            )
        elif budget and budget["level"] == "WARNING":
            lines.append(
                f"⚠️ <b>Sắp chạm ngân sách ({budget['pct']}%):</b> "
                f"đã chi <code>{_fmt_vnd(budget['spent'])}</code> / <code>{_fmt_vnd(budget['monthly_budget'])}</code>"
            )

        # Cảnh báo bất thường AI
        anom = item.get("anomaly_info")
        if anom and anom.get("is_anomaly"):
            lines.append(
                f"⚠️ <b>Cảnh báo giao dịch bất thường AI</b> (cao hơn mức TB danh mục {_fmt_vnd(anom.get('avg_amt'))}, Z={anom.get('z_score')})"
            )

    if total_cnt > MAX_DETAILED_ITEMS:
        lines.append("")
        lines.append(f"<i>...và còn {total_cnt - MAX_DETAILED_ITEMS} giao dịch mới khác trong Sổ Chi tiết Dòng tiền.</i>")

    return "\n".join(lines)


class RealtimeAlertService:
    """Dịch vụ gửi thông báo Telegram tức thì theo từng `user_id`."""

    @staticmethod
    def notify_new_transactions(
        user_id: int,
        transaction_ids: List[int],
        channel_label: str = "SePay Open Banking",
        notifier: Optional[TelegramNotifier] = None,
    ) -> Dict[str, Any]:
        """Truy vấn chi tiết các giao dịch mới nạp, kiểm tra ngân sách/bất thường và gửi Telegram cho đúng `user_id`."""
        uid = int(user_id)
        tids = [int(t) for t in (transaction_ids or []) if t]
        if not tids:
            return {"sent": False, "mode": "no_new_transactions", "notified_count": 0}

        with get_db_session() as db:
            chat_id = resolve_user_telegram_chat_id(db, uid)
            if not chat_id:
                return {
                    "sent": False,
                    "mode": "no_user_telegram_chat_id",
                    "notified_count": 0,
                    "reason": "Tài khoản chưa bật hoặc chưa cấu hình Telegram Chat ID cá nhân tại trang Nguồn Dữ liệu.",
                }

            rows = db.execute(
                text("""
                    SELECT
                        f.transaction_id,
                        f.amount::FLOAT AS amount,
                        ABS(f.amount)::FLOAT AS abs_amount,
                        f.direction,
                        f.is_internal_transfer,
                        f.balance_after::FLOAT AS balance_after,
                        COALESCE(f.balance_is_estimated, FALSE) AS balance_is_estimated,
                        f.clean_description,
                        f.raw_description,
                        COALESCE(NULLIF(TRIM(f.counterparty_name), ''), m.merchant_name, 'Khác / Cá nhân') AS counterparty_name,
                        f.reference_code,
                        f.category_id,
                        c.category_name,
                        COALESCE(c.monthly_budget, 0)::FLOAT AS monthly_budget,
                        a.bank_name,
                        a.account_number_mask,
                        d.year,
                        d.month
                    FROM fact_transactions f
                    JOIN dim_date d ON f.date_id = d.date_id
                    JOIN dim_category c ON f.category_id = c.category_id
                    JOIN dim_account a ON f.account_id = a.account_id
                    LEFT JOIN dim_merchant m ON f.merchant_id = m.merchant_id
                    WHERE f.user_id = :uid AND f.transaction_id = ANY(:tids)
                    ORDER BY d.full_date DESC, f.created_at DESC, f.transaction_id DESC
                """),
                {"uid": uid, "tids": tids},
            ).mappings().all()

            if not rows:
                return {"sent": False, "mode": "transactions_not_found", "notified_count": 0}

            enriched: List[Dict[str, Any]] = []
            budget_warnings = 0
            anomalies_flagged = 0
            for r in rows:
                item = dict(r)
                if item["direction"] == "EXPENSE" and not item["is_internal_transfer"]:
                    budget_status = evaluate_category_budget_status(
                        db=db,
                        user_id=uid,
                        category_id=int(item["category_id"]),
                        year=int(item["year"]),
                        month=int(item["month"]),
                        monthly_budget=float(item["monthly_budget"]),
                    )
                    item["budget_status"] = budget_status
                    if budget_status and budget_status["level"] in ("WARNING", "CRITICAL"):
                        budget_warnings += 1

                    anom_info = evaluate_quick_anomaly(
                        db=db,
                        user_id=uid,
                        transaction_id=int(item["transaction_id"]),
                        category_id=int(item["category_id"]),
                        abs_amount=float(item["abs_amount"]),
                    )
                    item["anomaly_info"] = anom_info
                    if anom_info:
                        anomalies_flagged += 1
                enriched.append(item)

        msg = format_realtime_alert_html(enriched, channel_label=channel_label, total_new_count=len(enriched))
        tg = notifier or TelegramNotifier()
        delivery = tg.send_message(msg, parse_mode="HTML", chat_id=chat_id)
        return {
            **delivery,
            "notified_count": len(enriched),
            "budget_warnings": budget_warnings,
            "anomalies_flagged": anomalies_flagged,
        }

    @staticmethod
    def send_test_alert(user_id: int, notifier: Optional[TelegramNotifier] = None) -> Dict[str, Any]:
        """Gửi 1 tin nhắn kiểm thử kết nối Telegram cảnh báo thời gian thực cho user."""
        uid = int(user_id)
        with get_db_session() as db:
            chat_id = resolve_user_telegram_chat_id(db, uid)
            user_row = db.execute(
                text("SELECT full_name, email FROM users WHERE user_id = :uid LIMIT 1"),
                {"uid": uid},
            ).mappings().first()

        if not chat_id:
            return {
                "sent": False,
                "mode": "no_user_telegram_chat_id",
                "reason": "Bạn chưa nhập và bật Telegram Chat ID cá nhân ở mục Kết nối Bot Telegram.",
            }

        full_name = html.escape(str(user_row["full_name"]) if user_row else f"User #{uid}")
        msg = "\n".join([
            "✅ <b>KẾT NỐI CẢNH BÁO REALTIME THÀNH CÔNG!</b>",
            f"Xin chào <b>{full_name}</b>,",
            "Hệ thống <b>Personal CFO (Nhóm 13)</b> đã kích hoạt cảnh báo tức thì cho tài khoản của bạn:",
            "• Tự động báo ngay khi <b>SePay Open Banking</b> đồng bộ giao dịch mới (mỗi 1 phút / Webhook).",
            "• Kèm <b>Số dư tài khoản Realtime</b> và <b>Danh mục AI/HITL</b>.",
            "• Cảnh báo ngay khi chi tiêu tháng chạm <b>80% / 100%</b> hạn mức ngân sách hoặc phát hiện giao dịch bất thường.",
            f"<i>Kiểm thử lúc: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}</i>",
        ])
        tg = notifier or TelegramNotifier()
        return tg.send_message(msg, parse_mode="HTML", chat_id=chat_id)
