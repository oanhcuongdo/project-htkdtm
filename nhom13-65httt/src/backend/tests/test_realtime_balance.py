"""
Kiểm thử động cơ tính Số dư Lũy kế theo Thời gian thực (`BalanceEngine`)
và API chốt mốc số dư (`POST /api/v1/transactions/accounts/{account_id}/calibrate-balance`).
"""

from fastapi.testclient import TestClient

from api.main import app
from api.security import get_current_user
from etl_pipeline.balance_engine import BalanceEngine

client = TestClient(app)


class _FakeMappings:
    def __init__(self, rows):
        self._rows = rows

    def all(self):
        return self._rows

    def first(self):
        return self._rows[0] if self._rows else None


class _FakeResult:
    def __init__(self, rows):
        self._rows = rows

    def mappings(self):
        return _FakeMappings(self._rows)


class _InMemoryBalanceDB:
    """Giả lập bảng fact_transactions trong bộ nhớ để kiểm chứng chính xác phép cộng/trừ số dư."""

    def __init__(self, rows):
        # rows đã sắp theo trình tự thời gian (full_date ASC, created_at ASC, transaction_id ASC)
        self.rows = [dict(r) for r in rows]
        self.updates = []

    def execute(self, query, params=None):
        sql = str(query)
        params = params or {}
        if "SELECT" in sql and "ORDER BY d.full_date ASC" in sql:
            return _FakeResult(self.rows)
        if "SELECT f.transaction_id, d.full_date::TEXT" in sql:
            return _FakeResult([{"transaction_id": self.rows[-1]["transaction_id"], "full_date": "2026-12-17"}] if self.rows else [])
        if "UPDATE fact_transactions" in sql:
            tid = int(params["tid"])
            for r in self.rows:
                if int(r["transaction_id"]) == tid:
                    r["balance_after"] = float(params["bal"])
                    r["balance_is_estimated"] = bool(params["est"]) if "est" in params else False
            self.updates.append((tid, float(params["bal"]), bool(params.get("est", False))))
            return _FakeResult([])
        return _FakeResult([])


def test_recalculate_forward_from_anchor_with_sepay_rows():
    """
    Mô phỏng đúng chuỗi giao dịch MB Bank thật:
    - Mốc CSV 15/12: 1,115,522 đ (anchor)
    - SePay 16/12 04:54: +50,000 đ -> 1,165,522 đ (estimated)
    - SePay 16/12 04:58: -50,000 đ -> 1,115,522 đ (estimated)
    - SePay 17/12 09:00: +10,000 đ -> 1,125,522 đ (estimated)
    """
    db = _InMemoryBalanceDB([
        {"transaction_id": 875, "amount": -6500000.0, "balance_after": 1115522.0, "balance_is_estimated": False},
        {"transaction_id": 877, "amount": 50000.0, "balance_after": None, "balance_is_estimated": False},
        {"transaction_id": 876, "amount": -50000.0, "balance_after": None, "balance_is_estimated": False},
        {"transaction_id": 879, "amount": 10000.0, "balance_after": None, "balance_is_estimated": False},
    ])

    res = BalanceEngine.recalculate_account_balances(db, user_id=1, account_id=2)
    assert res["updated_rows"] == 3
    assert res["latest_balance"] == 1125522.0
    assert res["latest_is_estimated"] is True

    by_id = {r["transaction_id"]: r for r in db.rows}
    assert by_id[875]["balance_after"] == 1115522.0
    assert by_id[875]["balance_is_estimated"] is False
    assert by_id[877]["balance_after"] == 1165522.0
    assert by_id[877]["balance_is_estimated"] is True
    assert by_id[876]["balance_after"] == 1115522.0
    assert by_id[876]["balance_is_estimated"] is True
    assert by_id[879]["balance_after"] == 1125522.0
    assert by_id[879]["balance_is_estimated"] is True


def test_recalculate_reanchors_on_new_bank_statement_and_backfills_before_first_anchor():
    """
    - Chốt số dư ở giao dịch mới nhất (VD Sacombank chỉ dùng SePay): tự suy ngược các dòng trước.
    - Khi có mốc sao kê mới hơn ở giữa: tái neo chính xác theo mốc ngân hàng.
    """
    db = _InMemoryBalanceDB([
        {"transaction_id": 10, "amount": 10000.0, "balance_after": None, "balance_is_estimated": False},
        {"transaction_id": 11, "amount": -5000.0, "balance_after": None, "balance_is_estimated": False},
        {"transaction_id": 12, "amount": 20000.0, "balance_after": None, "balance_is_estimated": False},
    ])

    cal = BalanceEngine.calibrate_account_balance(db, user_id=1, account_id=6, current_balance=500000.0)
    assert cal["anchor_transaction_id"] == 12
    assert cal["calibrated_balance"] == 500000.0

    by_id = {r["transaction_id"]: r for r in db.rows}
    assert by_id[12]["balance_after"] == 500000.0
    assert by_id[12]["balance_is_estimated"] is False
    assert by_id[11]["balance_after"] == 480000.0  # 500,000 - 20,000
    assert by_id[11]["balance_is_estimated"] is True
    assert by_id[10]["balance_after"] == 485000.0  # 480,000 - (-5,000)
    assert by_id[10]["balance_is_estimated"] is True


def test_calibrate_balance_endpoint_requires_jwt_and_blocks_other_users():
    from api.dependencies import get_db

    # 1. Thiếu JWT -> 401
    r_unauth = client.post("/api/v1/transactions/accounts/6/calibrate-balance", json={"current_balance": 500000})
    assert r_unauth.status_code == 401

    # 2. Có JWT nhưng account không thuộc user -> 404
    class _EmptyDB:
        def execute(self, *args, **kwargs):
            return _FakeResult([])

        def commit(self):
            return None

    app.dependency_overrides[get_current_user] = lambda: {"user_id": 99, "email": "other@test.local"}
    app.dependency_overrides[get_db] = lambda: _EmptyDB()
    try:
        r_other = client.post("/api/v1/transactions/accounts/6/calibrate-balance", json={"current_balance": 500000})
        assert r_other.status_code == 404
    finally:
        app.dependency_overrides.pop(get_current_user, None)
        app.dependency_overrides.pop(get_db, None)
