import logging
import os
from typing import Optional
import requests

logger = logging.getLogger(__name__)


class TelegramNotifier:
    """
    Kênh gửi cảnh báo tức thời (Biến động số dư SePay / Anomaly Alert / Over-budget Alert)
    và bản tin tài chính tuần qua Telegram Bot.
    Hỗ trợ truyền `chat_id` riêng từng user để đảm bảo cô lập đa người dùng (multi-tenant).
    """

    def __init__(self, token: Optional[str] = None, chat_id: Optional[str] = None):
        self.token = (token if token is not None else os.getenv("TELEGRAM_BOT_TOKEN", "")).strip()
        self.chat_id = (chat_id if chat_id is not None else os.getenv("TELEGRAM_CHAT_ID", "")).strip()

    def has_bot_token(self) -> bool:
        return bool(self.token and "placeholder" not in self.token.lower() and not self.token.lower().startswith("your_"))

    def is_configured(self, target_chat_id: Optional[str] = None) -> bool:
        effective_chat = (target_chat_id if target_chat_id is not None else self.chat_id).strip()
        return bool(
            self.has_bot_token()
            and effective_chat
            and "demo" not in effective_chat.lower()
            and "placeholder" not in effective_chat.lower()
        )

    def send_message(
        self,
        message_text: str,
        parse_mode: str = "Markdown",
        chat_id: Optional[str] = None,
    ) -> dict:
        effective_chat = (chat_id if chat_id is not None else self.chat_id).strip()
        if not self.is_configured(effective_chat):
            logger.info("Telegram chưa cấu hình token/chat_id hợp lệ -> chạy chế độ dry-run preview.")
            return {
                "sent": False,
                "mode": "dry_run_preview",
                "reason": "Chưa cấu hình TELEGRAM_BOT_TOKEN hoặc Telegram Chat ID cá nhân.",
                "preview_message": message_text,
            }

        url = f"https://api.telegram.org/bot{self.token}/sendMessage"
        try:
            resp = requests.post(
                url,
                json={
                    "chat_id": effective_chat,
                    "text": message_text,
                    "parse_mode": parse_mode,
                    "disable_web_page_preview": True,
                },
                timeout=10,
            )
            ok = resp.status_code == 200
            result = {
                "sent": ok,
                "mode": "telegram_live",
                "http_status": resp.status_code,
                "preview_message": message_text,
            }
            if not ok:
                try:
                    err_body = resp.json()
                    result["error"] = err_body.get("description") or resp.text[:200]
                except Exception:
                    result["error"] = resp.text[:200]
            return result
        except Exception as exc:
            logger.error("Lỗi gửi tin nhắn Telegram: %s", exc)
            return {"sent": False, "mode": "error", "error": str(exc), "preview_message": message_text}
