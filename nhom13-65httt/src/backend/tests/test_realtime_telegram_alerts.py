"""
Kiểm thử toàn diện dịch vụ Cảnh báo tức thì qua Telegram (`RealtimeAlertService`):
1. Định dạng HTML an toàn (`html.escape` chống lỗi ký tự `<`, `>`, `&`), hiển thị số dư Realtime,
   cảnh báo ngân sách >= 80% (WARNING) & >= 100% (CRITICAL), và cảnh báo bất thường Z-score.
2. Cô lập đa người dùng (Fail-Closed): chỉ gửi khi user có `telegram_chat_id` hợp lệ hoặc
   `TELEGRAM_USER_ID` khớp đúng `user_id`, tuyệt đối không gửi chéo sang chat_id user khác.
3. Endpoint `POST /api/v1/sources/telegram/test-alert` yêu cầu JWT và gọi `RealtimeAlertService.send_test_alert`.
"""

from unittest.mock import patch
from fastapi.testclient import TestClient

from api.main import app
from api.security import encrypt_config, get_current_user
from notification.realtime_alert_service import (
    RealtimeAlertService,
    evaluate_category_budget_status,
    format_realtime_alert_html,
    resolve_user_telegram_chat_id,
)

client = TestClient(app)


class _FakeMappings:
    def __init__(self, row):
        self._row = row

    def first(self):
        return self._row


class _FakeResult:
    def __init__(self, row=None, scalar_val=None):
        self._row = row
        self._scalar = scalar_val

    def mappings(self):
        return _FakeMappings(self._row)

    def scalar(self):
        return self._scalar


def test_format_realtime_alert_html_escapes_special_chars_and_shows_budget_and_anomaly():
    msg = format_realtime_alert_html(
        [
            {
                "amount": -450000.0,
                "direction": "EXPENSE",
                "is_internal_transfer": False,
                "bank_name": "MBBank",
                "account_number_mask": "****0000",
                "category_name": "Ăn uống & Cà phê",
                "counterparty_name": "A & B <Restaurant>",
                "clean_description": "Thanh toan bill_123 *vip* <test>",
                "balance_after": 665522.0,
                "balance_is_estimated": True,
                "reference_code": "FT2635199999",
                "budget_status": {
                    "spent": 4200000.0,
                    "monthly_budget": 4000000.0,
                    "pct": 105.0,
                    "level": "CRITICAL",
                },
                "anomaly_info": {
                    "is_anomaly": True,
                    "z_score": 3.2,
                    "anomaly_score": 0.634,
                    "avg_amt": 85000.0,
                },
            }
        ],
        channel_label="SePay Open Banking (Tự động)",
    )
    assert "BIẾN ĐỘNG SỐ DƯ MỚI" in msg
    assert "-450.000 đ" in msg
    assert "MBBank (****0000)" in msg
    assert "665.522 đ" in msg and "(Realtime)" in msg
    assert "VƯỢT NGÂN SÁCH THÁNG (105.0%)" in msg
    assert "Cảnh báo giao dịch bất thường AI" in msg
    assert "&lt;Restaurant&gt;" in msg
    assert "&lt;test&gt;" in msg


def test_evaluate_category_budget_status_levels():
    class _BudgetDB:
        def __init__(self, spent):
            self.spent = spent

        def execute(self, *args, **kwargs):
            return _FakeResult(scalar_val=self.spent)

    ok_res = evaluate_category_budget_status(_BudgetDB(2000000), 1, 1, 2026, 12, 4000000)
    assert ok_res["level"] == "OK" and ok_res["pct"] == 50.0

    warn_res = evaluate_category_budget_status(_BudgetDB(3400000), 1, 1, 2026, 12, 4000000)
    assert warn_res["level"] == "WARNING" and warn_res["pct"] == 85.0

    crit_res = evaluate_category_budget_status(_BudgetDB(4100000), 1, 1, 2026, 12, 4000000)
    assert crit_res["level"] == "CRITICAL" and crit_res["pct"] == 102.5


def test_resolve_user_telegram_chat_id_fail_closed_cross_user(monkeypatch):
    class _UserSourceDB:
        def __init__(self, row):
            self.row = row

        def execute(self, *args, **kwargs):
            return _FakeResult(row=self.row)

    monkeypatch.setenv("TELEGRAM_USER_ID", "4")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "999888777")

    # 1. User 1 chưa cấu hình riêng và TELEGRAM_USER_ID=4 -> KHÔNG được gửi nhầm sang chat của user 4!
    assert resolve_user_telegram_chat_id(_UserSourceDB(None), user_id=1) is None

    # 2. User 4 khớp TELEGRAM_USER_ID=4 -> dùng fallback hợp lệ
    assert resolve_user_telegram_chat_id(_UserSourceDB(None), user_id=4) == "999888777"

    # 3. User 1 đã tự lưu telegram_chat_id riêng và bật -> dùng đúng chat_id riêng của user 1
    enc = encrypt_config({"telegram_chat_id": "123456789"})
    assert (
        resolve_user_telegram_chat_id(_UserSourceDB({"config_encrypted": enc, "is_enabled": True}), user_id=1)
        == "123456789"
    )


def test_telegram_test_alert_endpoint_requires_jwt_and_calls_service():
    assert client.post("/api/v1/sources/telegram/test-alert").status_code == 401

    app.dependency_overrides[get_current_user] = lambda: {"user_id": 1, "email": "demo@finance.local"}
    try:
        with patch.object(RealtimeAlertService, "send_test_alert") as mock_send:
            mock_send.return_value = {"sent": True, "mode": "telegram_live", "http_status": 200}
            resp = client.post("/api/v1/sources/telegram/test-alert")
            assert resp.status_code == 200
            assert resp.json()["status"] == "sent"
            mock_send.assert_called_once_with(user_id=1)
    finally:
        app.dependency_overrides.pop(get_current_user, None)
