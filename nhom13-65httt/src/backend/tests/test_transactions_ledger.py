"""
Unit & security tests cho API Sổ Chi Tiết Dòng Tiền (/api/v1/transactions).
Xác minh:
1. Toàn bộ 4 endpoint bắt buộc JWT hợp lệ (401 nếu thiếu token).
2. Validate đầu vào chặt chẽ (direction, source_type, sort_by, date_from > date_to -> 400).
3. Cô lập dữ liệu tuyệt đối theo user_id từ JWT khi truy vấn, xuất CSV và PATCH sửa danh mục.
4. Xuất CSV có UTF-8 BOM cho Excel và đủ cột tiếng Việt.
"""

from unittest.mock import MagicMock
from fastapi.testclient import TestClient

from api.dependencies import get_db
from api.main import app
from api.security import get_current_user


def test_transactions_endpoints_require_jwt():
    client = TestClient(app)
    assert client.get("/api/v1/transactions").status_code == 401
    assert client.get("/api/v1/transactions/categories").status_code == 401
    assert client.get("/api/v1/transactions/export").status_code == 401
    assert client.patch("/api/v1/transactions/1/category", json={"category_id": 2}).status_code == 401


def test_transactions_rejects_invalid_filter_params():
    fake_db = MagicMock()
    app.dependency_overrides[get_current_user] = lambda: {"user_id": 4, "email": "s1@gmail.com"}
    app.dependency_overrides[get_db] = lambda: fake_db
    try:
        client = TestClient(app)
        assert client.get("/api/v1/transactions?direction=INVALID").status_code == 400
        assert client.get("/api/v1/transactions?source_type=HACK").status_code == 400
        assert client.get("/api/v1/transactions?sort_by=drop_table").status_code == 400
        assert client.get("/api/v1/transactions?date_from=2026-11-30&date_to=2026-11-01").status_code == 400
        assert client.get("/api/v1/transactions?date_from=not-a-date").status_code == 400
    finally:
        app.dependency_overrides.clear()


def test_list_transactions_binds_jwt_user_id_and_computes_net_cashflow():
    fake_db = MagicMock()

    summary_res = MagicMock()
    summary_res.mappings.return_value.first.return_value = {
        "transaction_count": 2,
        "total_income": 10000000.0,
        "total_expense": 3500000.0,
        "internal_transfer_total": 500000.0,
        "anomaly_count": 1,
    }
    balance_res = MagicMock()
    balance_res.mappings.return_value.all.return_value = [
        {
            "account_id": 2,
            "account_name": "MB Bank Quân Đội",
            "bank_name": "MBBank",
            "account_number_mask": "****0000",
            "balance": 1115522.0,
            "balance_as_of": "2026-12-15",
        },
        {
            "account_id": 6,
            "account_name": "Tài khoản VCB (****4663)",
            "bank_name": "VCB",
            "account_number_mask": "****4663",
            "balance": 5000000.0,
            "balance_as_of": "2026-12-10",
        },
    ]
    items_res = MagicMock()
    items_res.mappings.return_value.all.return_value = [
        {
            "transaction_id": 101,
            "full_date": "2026-10-21",
            "year": 2026,
            "month": 10,
            "day": 21,
            "hour": 14,
            "day_name": "Thứ Tư",
            "amount": -3500000.0,
            "abs_amount": 3500000.0,
            "balance_after": 488671.0,
            "direction": "EXPENSE",
            "category_id": 1,
            "category_name": "Ăn uống",
            "parent_category": "Thiết yếu",
            "category_type": "EXPENSE",
            "counterparty_name": "HA KIEU LIEN",
            "counterparty_account_mask": "****6868",
            "counterparty_bank": "MB",
            "account_name": "MB Bank",
            "bank_name": "MB",
            "clean_description": "Chuyen khoan",
            "raw_description": "CK toi HA KIEU LIEN",
            "reference_code": "FT123",
            "source_type": "CSV",
            "is_internal_transfer": False,
            "is_anomaly": True,
            "anomaly_score": 0.91,
            "sender_account_number": None,
            "receiver_account_number": None,
            "sender_bank_name": None,
            "receiver_bank_name": None,
            "transaction_type": None,
            "transaction_message": None,
            "transaction_status": None,
            "created_at": "2026-10-21T14:00:00+00:00",
        }
    ]
    fake_db.execute.side_effect = [summary_res, balance_res, items_res]

    app.dependency_overrides[get_current_user] = lambda: {"user_id": 9, "email": "u9@test.local"}
    app.dependency_overrides[get_db] = lambda: fake_db
    try:
        client = TestClient(app)
        resp = client.get("/api/v1/transactions?source_type=CSV&only_anomalies=true&search=HA")
        assert resp.status_code == 200
        body = resp.json()
        assert body["user_id"] == 9
        assert body["summary"]["current_balance"] == 6115522.0
        assert body["summary"]["current_balance_as_of"] == "2026-12-15"
        assert len(body["summary"]["account_balances"]) == 2
        assert body["summary"]["total_income"] == 10000000.0
        assert body["summary"]["total_expense"] == 3500000.0
        assert body["summary"]["net_cashflow"] == 6500000.0
        assert body["summary"]["anomaly_count"] == 1
        assert len(body["items"]) == 1
        assert body["items"][0]["balance_after"] == 488671.0

        # Xác minh tham số SQL bind đúng uid = 9 trên mọi truy vấn
        for call in fake_db.execute.call_args_list:
            bound_params = call.args[1]
            assert bound_params["uid"] == 9
        assert fake_db.execute.call_args_list[0].args[1]["source_type"] == "CSV"
        assert fake_db.execute.call_args_list[0].args[1]["kw"] == "%HA%"
    finally:
        app.dependency_overrides.clear()


def test_patch_category_blocks_cross_user_update():
    fake_db = MagicMock()
    cat_res = MagicMock()
    cat_res.mappings.return_value.first.return_value = {
        "category_id": 2,
        "category_name": "Di chuyển",
        "parent_category": "Thiết yếu",
    }
    upd_res = MagicMock()
    upd_res.first.return_value = None  # Không khớp user_id hiện tại
    upd_res.mappings.return_value.first.return_value = None
    fake_db.execute.side_effect = [cat_res, upd_res]

    app.dependency_overrides[get_current_user] = lambda: {"user_id": 4, "email": "s1@gmail.com"}
    app.dependency_overrides[get_db] = lambda: fake_db
    try:
        client = TestClient(app)
        resp = client.patch("/api/v1/transactions/999/category", json={"category_id": 2})
        assert resp.status_code == 404
        fake_db.commit.assert_not_called()
    finally:
        app.dependency_overrides.clear()


def test_export_csv_returns_utf8_bom_and_headers():
    fake_db = MagicMock()
    rows_res = MagicMock()
    rows_res.mappings.return_value.all.return_value = [
        {
            "transaction_id": 101,
            "full_date": "2026-10-21",
            "hour": 14,
            "direction": "EXPENSE",
            "amount": -6053200.0,
            "balance_after": 488671.0,
            "category_name": "Chuyển khoản",
            "counterparty_name": "HA KIEU LIEN",
            "counterparty_account_mask": "****6868",
            "counterparty_bank": "MB",
            "account_name": "MB Bank",
            "clean_description": "CK HA KIEU LIEN",
            "reference_code": "FT26294",
            "source_type": "CSV",
            "is_internal_transfer": False,
            "is_anomaly": True,
        }
    ]
    fake_db.execute.return_value = rows_res

    app.dependency_overrides[get_current_user] = lambda: {"user_id": 1, "email": "demo@finance.local"}
    app.dependency_overrides[get_db] = lambda: fake_db
    try:
        client = TestClient(app)
        resp = client.get("/api/v1/transactions/export?source_type=CSV")
        assert resp.status_code == 200
        assert "text/csv" in resp.headers["content-type"]
        assert resp.text.startswith("\ufeff")
        assert "Mã GD,Ngày,Giờ,Chiều,Số tiền (VND),Số dư sau GD (VND)" in resp.text
        assert "488671" in resp.text
        assert "HA KIEU LIEN" in resp.text
        assert "****6868" in resp.text
    finally:
        app.dependency_overrides.clear()


def test_csv_parser_detects_multiple_vietnamese_banks_and_account_masks():
    import pandas as pd
    from ingestion.statement_parser.csv_parser import StatementTabularParser

    df_bidv = pd.DataFrame([
        ["NGÂN HÀNG TMCP ĐẦU TƯ VÀ PHÁT TRIỂN VIỆT NAM (BIDV)", "", ""],
        ["Số tài khoản: 2151000998877", "", ""],
        ["Ngày giao dịch", "Phát sinh nợ", "Số dư"],
    ])
    bank, mask, h_idx = StatementTabularParser._detect_bank_and_header(df_bidv)
    assert bank == "BIDV"
    assert mask == "****8877"
    assert h_idx == 2

    df_acb = pd.DataFrame([
        ["SAO KÊ TÀI KHOẢN NGÂN HÀNG Á CHÂU", "", ""],
        ["Account No: 1882994455", "", ""],
        ["Transaction Date", "Amount", "Balance"],
    ])
    bank2, mask2, h_idx2 = StatementTabularParser._detect_bank_and_header(df_acb)
    assert bank2 == "ACB"
    assert mask2 == "****4455"
    assert h_idx2 == 2
