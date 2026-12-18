"""
API Đồng bộ Open Banking (SePay REST API Pull & Real-time Webhook Push).
- Endpoint `/api/v1/sources/sepay/sync`: yêu cầu JWT (`get_current_user`), chỉ nạp dữ liệu cho đúng `user_id`.
- Endpoint `/api/v1/webhooks/open-banking/sepay/{user_id}`: xác thực chữ ký `Authorization: Apikey <secret>`
  bằng `hmac.compare_digest` đối chiếu với secret đã mã hóa Fernet của từng người dùng.
"""

import hmac
from datetime import datetime
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from api.dependencies import get_db
from api.security import decrypt_config, get_current_user
from etl_pipeline.pipeline_runner import ETLPipelineRunner
from ingestion.open_banking import (
    SePayAPIError,
    SePayOpenBankingClient,
    parse_sepay_webhook,
)
from notification import RealtimeAlertService

router = APIRouter(tags=["Open Banking API (SePay)"])


class SePaySyncRequest(BaseModel):
    limit: int = Field(default=50, ge=1, le=200, description="Số giao dịch gần nhất muốn kéo từ SePay")
    account_number: Optional[str] = Field(default=None, description="Lọc theo số tài khoản cụ thể (tùy chọn)")
    date_from: Optional[str] = Field(default=None, description="Từ ngày YYYY-MM-DD (tùy chọn)")
    date_to: Optional[str] = Field(default=None, description="Đến ngày YYYY-MM-DD (tùy chọn)")


def _extract_webhook_api_key(
    authorization: Optional[str],
    x_sepay_apikey: Optional[str],
) -> Optional[str]:
    """Trích xuất API Key từ header `Authorization: Apikey <key>` hoặc `X-SePay-ApiKey`."""
    if x_sepay_apikey and x_sepay_apikey.strip():
        return x_sepay_apikey.strip()
    if authorization and authorization.strip():
        parts = authorization.strip().split(None, 1)
        if len(parts) == 2 and parts[0].lower() in ("apikey", "bearer", "token"):
            return parts[1].strip()
        return authorization.strip()
    return None


@router.post("/api/v1/sources/sepay/sync")
def sync_sepay_transactions(
    payload: Optional[SePaySyncRequest] = None,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Kéo trực tiếp danh sách giao dịch ngân hàng thật từ SePay API (MB Bank, Techcombank, VCB, ACB...)
    bằng API Token đã mã hóa Fernet của chính người dùng đang đăng nhập, rồi chạy toàn trình ETL + AI.
    """
    uid = int(current_user["user_id"])
    req = payload or SePaySyncRequest()

    row = db.execute(
        text("""
            SELECT config_encrypted, is_enabled
            FROM user_data_sources
            WHERE user_id = :uid AND source_type = 'OPEN_BANKING_SEPAY'
            LIMIT 1
        """),
        {"uid": uid},
    ).mappings().first()

    if not row or not row["config_encrypted"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Bạn chưa lưu SePay API Token. Hãy dán API Token vào mục Kết nối Open Banking (SePay) và bấm Lưu trước.",
        )

    cfg = decrypt_config(row["config_encrypted"])
    api_token = (cfg.get("sepay_api_token") or "").strip()
    if not api_token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="SePay API Token đang trống. Vui lòng nhập API Token từ SePay -> API Access và lưu lại.",
        )

    effective_account = (req.account_number or cfg.get("sepay_account_number") or "").strip() or None

    try:
        client = SePayOpenBankingClient(api_token=api_token)
        fetch_res = client.fetch_transactions(
            user_id=uid,
            limit=req.limit,
            account_number=effective_account,
            date_from=req.date_from,
            date_to=req.date_to,
        )
        bank_accounts = client.fetch_bank_accounts()
    except SePayAPIError as exc:
        http_code = exc.status_code if exc.status_code in (400, 401, 403, 429) else 502
        raise HTTPException(status_code=http_code, detail=exc.message) from exc

    dtos = fetch_res["dtos"]
    etl_summary = ETLPipelineRunner().run(
        dtos=dtos,
        pipeline_name=f"OpenBanking_SePay_U{uid}",
        user_id=uid,
    )

    db.execute(
        text("""
            UPDATE user_data_sources
            SET last_sync_at = :now
            WHERE user_id = :uid AND source_type = 'OPEN_BANKING_SEPAY'
        """),
        {"now": datetime.now(), "uid": uid},
    )
    db.commit()

    telegram_alert = {"sent": False, "mode": "no_new_transactions", "notified_count": 0}
    if etl_summary.get("inserted_ids"):
        try:
            telegram_alert = RealtimeAlertService.notify_new_transactions(
                user_id=uid,
                transaction_ids=etl_summary["inserted_ids"],
                channel_label="SePay Open Banking (Đồng bộ ngay)",
            )
        except Exception as exc:
            telegram_alert = {"sent": False, "mode": "error", "error": str(exc)}

    return {
        "status": "completed",
        "provider": "sepay",
        "api_version": fetch_res["api_version"],
        "fetched_count": fetch_res["fetched_count"],
        "parsed_count": fetch_res["parsed_count"],
        "bank_accounts": bank_accounts,
        "etl_summary": etl_summary,
        "telegram_alert": {
            "sent": bool(telegram_alert.get("sent")),
            "mode": telegram_alert.get("mode"),
            "notified_count": int(telegram_alert.get("notified_count", 0)),
            "budget_warnings": int(telegram_alert.get("budget_warnings", 0)),
        },
        "message": (
            f"Đã đồng bộ {fetch_res['fetched_count']} giao dịch từ SePay API ({fetch_res['api_version']}): "
            f"nạp mới {etl_summary['inserted']}, khử trùng {etl_summary['deduplicated']}."
        ),
    }


@router.post("/api/v1/webhooks/open-banking/sepay/{user_id}")
async def receive_sepay_webhook(
    user_id: int,
    request: Request,
    authorization: Optional[str] = Header(default=None),
    x_sepay_apikey: Optional[str] = Header(default=None, alias="X-SePay-ApiKey"),
    db: Session = Depends(get_db),
):
    """
    Endpoint Webhook nhận biến động số dư thời gian thực từ SePay (`Tích hợp WebHooks`).
    Yêu cầu kiểu chứng thực 'API Key' với header `Authorization: Apikey <sepay_webhook_secret>`.
    """
    row = db.execute(
        text("""
            SELECT config_encrypted, is_enabled
            FROM user_data_sources
            WHERE user_id = :uid AND source_type = 'OPEN_BANKING_SEPAY'
            LIMIT 1
        """),
        {"uid": int(user_id)},
    ).mappings().first()

    if not row or not row["is_enabled"] or not row["config_encrypted"]:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Kênh Webhook SePay chưa được bật hoặc chưa cấu hình cho tài khoản này.",
        )

    cfg = decrypt_config(row["config_encrypted"])
    expected_secret = (cfg.get("sepay_webhook_secret") or "").strip()
    provided_key = _extract_webhook_api_key(authorization, x_sepay_apikey)

    if not expected_secret or not provided_key or not hmac.compare_digest(provided_key, expected_secret):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Webhook API Key không hợp lệ.",
        )

    try:
        body: Dict[str, Any] = await request.json()
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Payload JSON không hợp lệ.") from exc

    dto = parse_sepay_webhook(body, user_id=int(user_id))
    if dto is None:
        return {
            "success": True,
            "user_id": int(user_id),
            "ignored": True,
            "message": "Bỏ qua sự kiện không có biến động số tiền hợp lệ.",
        }

    etl_summary = ETLPipelineRunner().run(
        dtos=[dto],
        pipeline_name=f"OpenBanking_SePay_Webhook_U{user_id}",
        user_id=int(user_id),
    )

    db.execute(
        text("""
            UPDATE user_data_sources
            SET last_sync_at = :now
            WHERE user_id = :uid AND source_type = 'OPEN_BANKING_SEPAY'
        """),
        {"now": datetime.now(), "uid": int(user_id)},
    )
    db.commit()

    telegram_alert = {"sent": False, "mode": "no_new_transactions"}
    if etl_summary.get("inserted_ids"):
        try:
            telegram_alert = RealtimeAlertService.notify_new_transactions(
                user_id=int(user_id),
                transaction_ids=etl_summary["inserted_ids"],
                channel_label="SePay Webhook",
            )
        except Exception as exc:
            telegram_alert = {"sent": False, "mode": "error", "error": str(exc)}

    return {
        "success": True,
        "user_id": int(user_id),
        "etl_summary": etl_summary,
        "telegram_alert_sent": bool(telegram_alert.get("sent")),
    }
