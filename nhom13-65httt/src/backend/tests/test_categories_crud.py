"""
Kiểm thử toàn diện API Quản lý Danh mục & Ngân sách (`/api/v1/categories`):
1. Yêu cầu JWT cho toàn bộ endpoint (GET, POST, PUT, DELETE, POST /restore).
2. Chặn tạo danh mục trùng tên (409) hoặc loại không hợp lệ (400).
3. Chặn xóa danh mục chuyển tiền nội bộ hệ thống (category_id=15 -> 400).
4. Chặn xóa khi còn giao dịch nhưng chưa truyền replacement_category_id (409), và chuyển giao dịch + xóa an toàn khi có replacement.
5. Xác nhận danh mục tự tạo gắn đúng `user_id` của người dùng đang đăng nhập.
"""

from fastapi.testclient import TestClient

from api.dependencies import get_db
from api.main import app
from api.security import get_current_user

client = TestClient(app)


class _FakeMappings:
    def __init__(self, rows):
        self._rows = rows

    def all(self):
        return self._rows

    def first(self):
        return self._rows[0] if self._rows else None


class _FakeResult:
    def __init__(self, rows=None, scalar_val=None, rowcount=0):
        self._rows = rows or []
        self._scalar = scalar_val
        self.rowcount = rowcount

    def mappings(self):
        return _FakeMappings(self._rows)

    def first(self):
        return self._rows[0] if self._rows else None

    def scalar(self):
        return self._scalar


def test_categories_endpoints_require_jwt():
    assert client.get("/api/v1/categories").status_code == 401
    assert client.post("/api/v1/categories", json={"category_name": "Thú cưng"}).status_code == 401
    assert client.put("/api/v1/categories/1", json={"category_name": "Ăn uống"}).status_code == 401
    assert client.delete("/api/v1/categories/1").status_code == 401
    assert client.post("/api/v1/categories/1/restore").status_code == 401


def test_create_category_binds_user_id_and_rejects_duplicate():
    class _CreateDB:
        def __init__(self, dup_exists=False):
            self.dup_exists = dup_exists
            self.inserted_params = None

        def execute(self, query, params=None):
            sql = str(query)
            if "SELECT category_id FROM dim_category" in sql:
                return _FakeResult([(99,)] if self.dup_exists else [])
            if "INSERT INTO dim_category" in sql:
                self.inserted_params = params
                return _FakeResult(
                    [
                        {
                            "category_id": 20,
                            "category_name": params["name"],
                            "parent_category": params["parent"],
                            "category_type": params["ctype"],
                            "monthly_budget": params["budget"],
                            "icon": params["icon"],
                            "is_active": True,
                        }
                    ]
                )
            return _FakeResult([])

        def commit(self):
            return None

    app.dependency_overrides[get_current_user] = lambda: {"user_id": 7, "email": "u7@test.local"}
    try:
        # 1. Tạo thành công -> lưu user_id = 7
        db_ok = _CreateDB(dup_exists=False)
        app.dependency_overrides[get_db] = lambda: db_ok
        r = client.post(
            "/api/v1/categories",
            json={
                "category_name": "Chăm sóc thú cưng",
                "parent_category": "Linh hoạt",
                "category_type": "EXPENSE",
                "monthly_budget": 1200000,
            },
        )
        assert r.status_code == 201
        body = r.json()
        assert body["item"]["category_id"] == 20
        assert body["item"]["is_system"] is False
        assert db_ok.inserted_params["uid"] == 7
        assert db_ok.inserted_params["budget"] == 1200000.0

        # 2. Trùng tên -> 409
        db_dup = _CreateDB(dup_exists=True)
        app.dependency_overrides[get_db] = lambda: db_dup
        r_dup = client.post("/api/v1/categories", json={"category_name": "Chăm sóc thú cưng"})
        assert r_dup.status_code == 409

        # 3. Loại không hợp lệ -> 400
        r_bad = client.post("/api/v1/categories", json={"category_name": "Khác 2", "category_type": "INVALID"})
        assert r_bad.status_code == 400
    finally:
        app.dependency_overrides.pop(get_current_user, None)
        app.dependency_overrides.pop(get_db, None)


def test_delete_category_protects_internal_transfer_and_requires_replacement_when_in_use():
    class _DeleteDB:
        def __init__(self, tx_count=0, is_custom=True):
            self.tx_count = tx_count
            self.is_custom = is_custom
            self.reassigned = False
            self.hard_deleted = False

        def execute(self, query, params=None):
            sql = str(query)
            if "SELECT category_id, user_id, category_name" in sql:
                return _FakeResult([{"category_id": 20, "user_id": 1 if self.is_custom else None, "category_name": "Thú cưng"}])
            if "SELECT COUNT(*) FROM fact_transactions WHERE user_id = :uid AND category_id = :cid" in sql:
                return _FakeResult(scalar_val=self.tx_count)
            if "SELECT category_id, category_name FROM dim_category" in sql:
                return _FakeResult([{"category_id": 6, "category_name": "Mua sắm & Đồ dùng"}])
            if "UPDATE fact_transactions" in sql:
                self.reassigned = True
                return _FakeResult(rowcount=self.tx_count)
            if "SELECT COUNT(*) FROM dim_merchant" in sql:
                return _FakeResult(scalar_val=0)
            if "DELETE FROM dim_category" in sql:
                self.hard_deleted = True
                return _FakeResult(rowcount=1)
            return _FakeResult([])

        def commit(self):
            return None

    app.dependency_overrides[get_current_user] = lambda: {"user_id": 1, "email": "demo@finance.local"}
    try:
        # 1. Không cho xóa danh mục chuyển tiền nội bộ (category_id = 15)
        app.dependency_overrides[get_db] = lambda: _DeleteDB()
        r15 = client.delete("/api/v1/categories/15")
        assert r15.status_code == 400

        # 2. Đang có 3 giao dịch nhưng không chọn danh mục thay thế -> 409
        app.dependency_overrides[get_db] = lambda: _DeleteDB(tx_count=3, is_custom=True)
        r_conflict = client.delete("/api/v1/categories/20")
        assert r_conflict.status_code == 409

        # 3. Truyền replacement_category_id=6 -> chuyển 3 giao dịch & xóa vĩnh viễn danh mục tự tạo
        db_ok = _DeleteDB(tx_count=3, is_custom=True)
        app.dependency_overrides[get_db] = lambda: db_ok
        r_ok = client.delete("/api/v1/categories/20?replacement_category_id=6")
        assert r_ok.status_code == 200
        assert r_ok.json()["status"] == "deleted"
        assert r_ok.json()["reassigned_transactions"] == 3
        assert db_ok.reassigned is True
        assert db_ok.hard_deleted is True
    finally:
        app.dependency_overrides.pop(get_current_user, None)
        app.dependency_overrides.pop(get_db, None)
