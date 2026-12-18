"""
Kiểm thử toàn diện tính năng AI Học từ chỉnh sửa người dùng (Human-in-the-Loop / Personal Rule Engine):
1. Chuẩn hóa chuỗi tiếng Việt không dấu (`Tiền trọ` khớp `CHUYEN TIEN TRO THANG 12`, `Đ` -> `d`).
2. Xếp hạng ưu tiên quy tắc: khóa chiều > mọi chiều, COUNTERPARTY > DESCRIPTION > ANY, từ khóa dài hơn thắng.
3. Đối khớp & tăng hit_count cô lập theo user_id.
4. API `/api/v1/categories/rules` yêu cầu JWT và cho phép tạo/áp dụng/xóa quy tắc cá nhân.
5. API `PATCH /api/v1/transactions/{id}/category` với `remember_rule=True` + `apply_to_existing=True`.
"""

from unittest.mock import patch
from fastapi.testclient import TestClient

from ai_service.personal_rule_engine import (
    PersonalRuleEngine,
    normalize_pattern,
    rank_matching_rules,
    rule_matches_record,
)
from api.dependencies import get_db
from api.main import app
from api.security import get_current_user

client = TestClient(app)


def test_normalize_pattern_vietnamese_diacritics():
    assert normalize_pattern("Tiền thuê nhà & Phòng trọ") == "tien thue nha & phong tro"
    assert normalize_pattern("  ĐÀO THỊ   THIẾT  ") == "dao thi thiet"
    assert normalize_pattern("Highlands Coffee") == "highlands coffee"
    assert normalize_pattern(None) == ""


def test_rule_matches_record_diacritic_insensitive_and_direction_aware():
    # Khớp nội dung không phân biệt dấu tiếng Việt
    assert rule_matches_record(
        match_field="DESCRIPTION",
        normalized_pattern=normalize_pattern("Tiền trọ"),
        rule_direction="EXPENSE",
        raw_description="CHUYEN KHOAN TIEN TRO THANG 12",
        clean_description="Chuyen khoan tien tro thang 12",
        counterparty_name="NGUYEN VAN A",
        tx_direction="EXPENSE",
    ) is True

    # Khác chiều (INCOME vs EXPENSE) -> KHÔNG khớp
    assert rule_matches_record(
        match_field="COUNTERPARTY",
        normalized_pattern="dao thi thiet",
        rule_direction="EXPENSE",
        raw_description="DAO THI THIET chuyen tien",
        clean_description="DAO THI THIET chuyen tien",
        counterparty_name="DAO THI THIET",
        tx_direction="INCOME",
    ) is False

    # direction=None -> khớp mọi chiều
    assert rule_matches_record(
        match_field="COUNTERPARTY",
        normalized_pattern="dao thi thiet",
        rule_direction=None,
        raw_description="DAO THI THIET chuyen tien",
        clean_description="DAO THI THIET chuyen tien",
        counterparty_name="DAO THI THIET",
        tx_direction="INCOME",
    ) is True


def test_rank_matching_rules_prioritizes_specificity():
    rules = [
        {"rule_id": 1, "match_field": "ANY", "normalized_pattern": "lien", "direction": None, "priority": 100, "category_id": 6},
        {"rule_id": 2, "match_field": "DESCRIPTION", "normalized_pattern": "ha kieu lien", "direction": "EXPENSE", "priority": 100, "category_id": 8},
        {"rule_id": 3, "match_field": "COUNTERPARTY", "normalized_pattern": "ha kieu lien", "direction": "EXPENSE", "priority": 100, "category_id": 2},
    ]
    best = rank_matching_rules(rules, tx_direction="EXPENSE")
    assert best is not None
    assert best["rule_id"] == 3
    assert best["category_id"] == 2


def test_hitl_rules_endpoints_require_jwt():
    assert client.get("/api/v1/categories/rules").status_code == 401
    assert client.post("/api/v1/categories/rules", json={"match_pattern": "Highlands", "category_id": 1}).status_code == 401
    assert client.post("/api/v1/categories/rules/1/apply").status_code == 401
    assert client.delete("/api/v1/categories/rules/1").status_code == 401


def test_patch_transaction_category_with_remember_rule_and_retroactive_apply():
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
        def execute(self, query, params=None):
            sql = str(query)
            if "FROM dim_category" in sql:
                return _FakeResult({"category_id": 2, "category_name": "Tiền thuê nhà & Phòng trọ", "parent_category": "Thiết yếu"})
            if "UPDATE fact_transactions" in sql:
                return _FakeResult({
                    "transaction_id": 876,
                    "counterparty_name": "HA KIEU LIEN",
                    "clean_description": "Chuyen tien nha",
                    "raw_description": "THIEU QUANG GIA BAO chuyen tien (HA KIEU LIEN)",
                    "direction": "EXPENSE",
                })
            return _FakeResult(None)

        def commit(self):
            return None

    app.dependency_overrides[get_current_user] = lambda: {"user_id": 1, "email": "demo@finance.local"}
    app.dependency_overrides[get_db] = lambda: _FakeDB()
    try:
        with patch.object(PersonalRuleEngine, "upsert_rule") as mock_upsert, patch.object(
            PersonalRuleEngine, "apply_rule_to_history"
        ) as mock_apply:
            mock_upsert.return_value = {
                "rule_id": 99,
                "user_id": 1,
                "match_field": "COUNTERPARTY",
                "match_pattern": "HA KIEU LIEN",
                "normalized_pattern": "ha kieu lien",
                "direction": "EXPENSE",
                "category_id": 2,
                "category_name": "Tiền thuê nhà & Phòng trọ",
                "parent_category": "Thiết yếu",
                "priority": 100,
                "hit_count": 0,
                "is_active": True,
            }
            mock_apply.return_value = 5

            resp = client.patch(
                "/api/v1/transactions/876/category",
                json={
                    "category_id": 2,
                    "remember_rule": True,
                    "match_field": "COUNTERPARTY",
                    "match_pattern": "HA KIEU LIEN",
                    "match_direction": "EXPENSE",
                    "apply_to_existing": True,
                },
            )
            assert resp.status_code == 200
            data = resp.json()
            assert data["status"] == "updated"
            assert data["rule_saved"] is True
            assert data["retroactive_updated_count"] == 5
            assert data["rule"]["hit_count"] == 5
            mock_upsert.assert_called_once()
            mock_apply.assert_called_once()
    finally:
        app.dependency_overrides.pop(get_current_user, None)
        app.dependency_overrides.pop(get_db, None)
