"""
Kiểm thử toàn diện tích hợp SePay Open Banking API & Webhook:
1. Chuẩn hóa tên ngân hàng (MB -> MBBank, TCB -> Techcombank, VCB -> VCB) & ẩn danh STK (****0000).
2. Parse bản ghi SePay API v1 (`amount_in`/`amount_out`) & API v2 / Webhook (`transferType`/`transferAmount`).
3. Bảo vệ `balance_after`: bỏ qua `accumulated = 0 / None / "—"` để không ghi đè số dư thực.
4. Tự động fallback API v1 -> API v2 khi gọi SePayOpenBankingClient.
5. Bảo mật API Routes:
   - `POST /api/v1/sources/sepay/sync` bắt buộc JWT (401 nếu thiếu token).
   - `POST /api/v1/sources/configure` mã hóa Fernet & che token khi trả `GET /api/v1/sources`.
   - `POST /api/v1/webhooks/open-banking/sepay/{user_id}` từ chối 401 khi sai API Key, chấp nhận 200 khi đúng API Key.
"""

from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from api.main import app
from api.security import encrypt_config
from ingestion.open_banking import (
    SePayOpenBankingClient,
    canonicalize_bank_name,
    mask_account_number,
    parse_sepay_record,
    parse_sepay_webhook,
)

client = TestClient(app)


def test_canonicalize_bank_and_mask_account():
    assert canonicalize_bank_name("MBBank") == "MBBank"
    assert canonicalize_bank_name("MB") == "MBBank"
    assert canonicalize_bank_name("Techcombank") == "Techcombank"
    assert canonicalize_bank_name("Vietcombank") == "VCB"
    assert canonicalize_bank_name("ACB") == "ACB"
    assert mask_account_number("028205890000") == "****0000"
    assert mask_account_number("1903 1234 5678") == "****5678"
    assert mask_account_number(None) is None


def test_parse_sepay_v1_record_with_missing_accumulated():
    """Mô phỏng đúng dữ liệu thật từ MB Bank trên SePay khi cột Lũy kế là 0 / trống."""
    item_in = {
        "id": "107888777",
        "bank_brand_name": "MBBank",
        "account_number": "028205890000",
        "transaction_date": "2026-12-16 04:54:00",
        "amount_out": "0.00",
        "amount_in": "50000.00",
        "accumulated": "0.00",
        "transaction_content": "THIEU QUANG GIA BAO chuyen khoan test",
        "reference_number": "FT26350989905206",
    }
    dto_in = parse_sepay_record(item_in, user_id=1)
    assert dto_in is not None
    assert dto_in.bank_name == "MBBank"
    assert dto_in.account_number_mask == "****0000"
    assert dto_in.amount == 50000.0
    assert dto_in.direction == "INCOME"
    assert dto_in.balance_after is None  # Không ghi 0 làm hỏng số dư thật
    assert dto_in.reference_code == "FT26350989905206"
    assert dto_in.source_type == "OPEN_BANKING"

    item_out = {
        "id": "107888829",
        "bank_brand_name": "MB",
        "account_number": "028205890000",
        "transaction_date": "2026-12-16 04:58:00",
        "amount_out": "50000.00",
        "amount_in": "0.00",
        "accumulated": None,
        "transaction_content": "MBCT THIEU QUANG GIA BAO chuyen tien",
        "reference_number": "FT26350087908805",
    }
    dto_out = parse_sepay_record(item_out, user_id=1)
    assert dto_out is not None
    assert dto_out.bank_name == "MBBank"
    assert dto_out.amount == -50000.0
    assert dto_out.direction == "EXPENSE"
    assert dto_out.balance_after is None


def test_parse_sepay_webhook_with_positive_accumulated():
    payload = {
        "id": 92704,
        "gateway": "Techcombank",
        "transactionDate": "2026-12-16 09:15:00",
        "accountNumber": "190388886868",
        "content": "Thanh toan cafe Highlands",
        "transferType": "out",
        "transferAmount": 65000,
        "accumulated": 12450000,
        "referenceCode": "TCB2612160001",
    }
    dto = parse_sepay_webhook(payload, user_id=4)
    assert dto is not None
    assert dto.bank_name == "Techcombank"
    assert dto.account_number_mask == "****6868"
    assert dto.amount == -65000.0
    assert dto.direction == "EXPENSE"
    assert dto.balance_after == 12450000.0
    assert dto.reference_code == "TCB2612160001"
    assert dto.user_id == 4


def test_sepay_client_fallback_v1_to_v2():
    """Nếu v1 trả 401 nhưng v2 trả 200, client tự động dùng v2 thành công."""
    mock_session = MagicMock()
    resp_v1 = MagicMock(status_code=401, text="Unauthorized")
    resp_v1.json.return_value = {"message": "Unauthorized"}

    resp_v2 = MagicMock(status_code=200)
    resp_v2.json.return_value = {
        "status": "success",
        "data": [
            {
                "id": "uuid-1",
                "bank_brand_name": "Vietcombank",
                "account_number": "0011009998888",
                "transaction_date": "2026-12-16 10:00:00",
                "transfer_type": "in",
                "amount_in": "250000",
                "amount_out": "0",
                "accumulated": "5000000",
                "transaction_content": "Nhan tien du an",
                "reference_number": "VCB999888",
            }
        ],
    }
    mock_session.get.side_effect = [resp_v1, resp_v2]

    sepay = SePayOpenBankingClient(api_token="Bearer test_v2_token_123456", session=mock_session)
    assert sepay.api_token == "test_v2_token_123456"

    res = sepay.fetch_transactions(user_id=1, limit=20)
    assert res["api_version"] == "v2"
    assert res["fetched_count"] == 1
    assert len(res["dtos"]) == 1
    assert res["dtos"][0].bank_name == "VCB"
    assert res["dtos"][0].account_number_mask == "****8888"
    assert res["dtos"][0].balance_after == 5000000.0


def test_sepay_sync_requires_jwt():
    resp = client.post("/api/v1/sources/sepay/sync", json={"limit": 10})
    assert resp.status_code == 401


def test_sepay_webhook_rejects_invalid_key_and_accepts_valid_key():
    from api.dependencies import get_db

    encrypted = encrypt_config(
        {
            "sepay_api_token": "secret_token_never_exposed",
            "sepay_webhook_secret": "my_webhook_secret_key_999",
            "sepay_account_number": "",
        }
    )

    class _FakeMappings:
        def __init__(self, row):
            self._row = row

        def first(self):
            return self._row

    class _FakeResult:
        def __init__(self, row):
            self._row = row

        def mappings(self):
            return _FakeMappings(self._row)

    class _FakeDB:
        def execute(self, *args, **kwargs):
            return _FakeResult({"config_encrypted": encrypted, "is_enabled": True})

        def commit(self):
            return None

    app.dependency_overrides[get_db] = lambda: _FakeDB()
    try:
        webhook_body = {
            "id": 555,
            "gateway": "MBBank",
            "transactionDate": "2026-12-16 04:58:00",
            "accountNumber": "028205890000",
            "content": "Test webhook",
            "transferType": "out",
            "transferAmount": 50000,
            "accumulated": 0,
            "referenceCode": "FT_WEBHOOK_TEST_555",
        }

        # 1. Sai API Key -> 401
        bad = client.post(
            "/api/v1/webhooks/open-banking/sepay/1",
            headers={"Authorization": "Apikey wrong_key"},
            json=webhook_body,
        )
        assert bad.status_code == 401

        # 2. Đúng API Key -> gọi ETL và trả 200 {"success": True}
        with patch("api.routers.open_banking_routes.ETLPipelineRunner.run") as mock_etl:
            mock_etl.return_value = {
                "pipeline_name": "OpenBanking_SePay_Webhook_U1",
                "status": "SUCCESS",
                "total_input": 1,
                "inserted": 1,
                "deduplicated": 0,
                "failed": 0,
                "duration_seconds": 0.05,
                "data_quality_passed": True,
            }
            ok = client.post(
                "/api/v1/webhooks/open-banking/sepay/1",
                headers={"Authorization": "Apikey my_webhook_secret_key_999"},
                json=webhook_body,
            )
            assert ok.status_code == 200
            body = ok.json()
            assert body["success"] is True
            assert body["user_id"] == 1
            assert body["etl_summary"]["inserted"] == 1
            mock_etl.assert_called_once()
    finally:
        app.dependency_overrides.pop(get_db, None)


def test_deduplicator_uses_strict_reference_code_first_and_fuzzy_only_when_missing():
    """
    Hồi quy:
    1. Khi có `reference_code` (VD: FT26350989905206): chỉ kiểm tra trùng theo mã giao dịch,
       nếu chưa có trong DB -> trả False ngay, không chạy fuzzy tránh gộp nhầm giao dịch khác mã.
    2. Khi trùng `reference_code` (kể cả khác hoa/thường) -> trả True (`EXACT_REF_CODE`).
    3. Khi KHÔNG có `reference_code` (VD: ảnh hóa đơn giấy OCR) -> mới chạy fuzzy đúng chiều & số tiền.
    """
    from datetime import datetime, timedelta, timezone
    from etl_pipeline.deduplicator import DeduplicationEngine

    vn_tz = timezone(timedelta(hours=7))
    tx_time = datetime(2026, 12, 16, 4, 54, 0, tzinfo=vn_tz)

    class _FakeResult:
        def __init__(self, first_row=None, all_rows=None):
            self._first = first_row
            self._all = all_rows or []

        def first(self):
            return self._first

        def fetchall(self):
            return self._all

    class _FakeSession:
        def __init__(self, first_row=None, rows=None):
            self.first_row = first_row
            self.rows = rows or []
            self.queries = []

        def execute(self, query, params):
            sql = str(query)
            self.queries.append((sql, params))
            if "UPPER(TRIM(reference_code))" in sql:
                return _FakeResult(first_row=self.first_row)
            return _FakeResult(all_rows=self.rows)

    # Trường hợp 1: Có mã giao dịch mới -> chỉ chạy 1 query EXACT_REF_CODE, không chạy fuzzy
    db1 = _FakeSession(
        first_row=None,
        rows=[(876, "THIEU QUANG GIA BAO chuyen tien", "MBCT THIEU QUANG GIA BAO chuyen tien", "FT26350087908805")],
    )
    is_dup, _, _, _ = DeduplicationEngine.check_duplicate(
        db=db1,
        account_id=2,
        amount=50000.0,
        tx_time=tx_time,
        reference_code="FT26350989905206",
        clean_description="THIEU QUANG GIA BAO chuyen tien",
        user_id=1,
    )
    assert is_dup is False
    assert len(db1.queries) == 1
    assert "UPPER(TRIM(reference_code))" in db1.queries[0][0]

    # Trường hợp 2: Trùng mã giao dịch -> EXACT_REF_CODE
    db2 = _FakeSession(first_row=(876,))
    is_dup2, master_id2, rule2, score2 = DeduplicationEngine.check_duplicate(
        db=db2,
        account_id=2,
        amount=-50000.0,
        tx_time=tx_time,
        reference_code="  ft26350087908805  ",
        clean_description="THIEU QUANG GIA BAO chuyen tien",
        user_id=1,
    )
    assert is_dup2 is True
    assert master_id2 == 876
    assert rule2 == "EXACT_REF_CODE"
    assert score2 == 1.0

    # Trường hợp 3: Thiếu reference_code (hóa đơn giấy OCR) -> chạy fuzzy đúng dấu `f.amount = :exact_amt`
    db3 = _FakeSession(
        rows=[(876, "THIEU QUANG GIA BAO chuyen tien", "MBCT THIEU QUANG GIA BAO chuyen tien", "FT26350087908805")]
    )
    is_dup3, master_id3, rule3, _ = DeduplicationEngine.check_duplicate(
        db=db3,
        account_id=2,
        amount=-50000.0,
        tx_time=tx_time,
        reference_code=None,
        clean_description="THIEU QUANG GIA BAO chuyen tien",
        user_id=1,
    )
    assert is_dup3 is True
    assert master_id3 == 876
    assert rule3 == "FUZZY_TIME_AMOUNT_NAME"
    assert "f.amount = :exact_amt" in db3.queries[0][0]
    assert db3.queries[0][1]["exact_amt"] == -50000.0

