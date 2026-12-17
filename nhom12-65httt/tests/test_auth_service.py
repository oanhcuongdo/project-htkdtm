import sys
from types import ModuleType, SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

if "supabase" not in sys.modules:
    _supabase_stub = ModuleType("supabase")
    _supabase_stub.Client = object
    _supabase_stub.create_client = MagicMock()
    sys.modules["supabase"] = _supabase_stub

from src.backend.api.dependencies import create_access_token, decode_access_token, require_admin
from src.backend.api.main import app
from src.backend.api.schemas.auth import UserLogin, UserRegister
from src.backend.api.services import auth_service
from src.backend.api.services.auth_service import (
    get_profile_by_id,
    hash_password,
    login_user,
    register_user,
    verify_password,
)


class _FakeUsersTable:
    def __init__(self, rows):
        self._rows = rows
        self._filters = []
        self._insert_row = None

    def select(self, *_args, **_kwargs):
        return self

    def eq(self, key, value):
        self._filters.append((key, value))
        return self

    def limit(self, _n):
        return self

    def insert(self, data):
        self._insert_row = data
        return self

    def execute(self):
        if self._insert_row is not None:
            new_row = {
                "user_id": "11111111-1111-1111-1111-111111111111",
                "created_at": "2026-12-14T10:00:00+00:00",
                **self._insert_row,
            }
            self._rows.append(new_row)
            return SimpleNamespace(data=[new_row])
        matched = [
            r for r in self._rows
            if all(r.get(k) == v for k, v in self._filters)
        ]
        return SimpleNamespace(data=matched)


class _FakeAuthDB:
    def __init__(self, users=None):
        self.users = list(users or [])

    def table(self, name):
        assert name == "user_profiles"
        return _FakeUsersTable(self.users)


def _make_mock_db(select_data=None, insert_data=None):
    db = MagicMock()
    tbl = MagicMock()
    tbl.select.return_value.eq.return_value.limit.return_value.execute.return_value = SimpleNamespace(
        data=select_data if select_data is not None else []
    )
    tbl.insert.return_value.execute.return_value = SimpleNamespace(
        data=insert_data if insert_data is not None else []
    )
    db.table.return_value = tbl
    return db


def test_password_hashing_and_token_roundtrip():
    hashed_1 = hash_password("Secret@123")
    hashed_2 = hash_password("Secret@123")

    assert "$" in hashed_1
    assert hashed_1 != hashed_2
    assert verify_password("Secret@123", hashed_1) is True
    assert verify_password("WrongPassword", hashed_1) is False
    assert verify_password("Secret@123", "invalid_hash_format") is False

    token = create_access_token("uid-1", "user@tlu.edu.vn", "admin")
    payload = decode_access_token(token)
    assert payload is not None
    assert payload["sub"] == "uid-1"
    assert payload["role"] == "admin"
    assert decode_access_token(token + "tamper") is None


def test_register_login_and_rbac():
    db = _FakeAuthDB()
    created = auth_service.register_user(
        db,
        UserRegister(email="Tai@TLU.edu.vn", full_name="Phạm Văn Tài", password="password123"),
    )
    assert created.user.email == "tai@tlu.edu.vn"
    assert created.user.role == "user"

    with pytest.raises(HTTPException) as dup_exc:
        auth_service.register_user(
            db,
            UserRegister(email="tai@tlu.edu.vn", full_name="Dup", password="password123"),
        )
    assert dup_exc.value.status_code == 409

    logged = auth_service.login_user(db, UserLogin(email="tai@tlu.edu.vn", password="password123"))
    assert logged.access_token

    with pytest.raises(HTTPException) as bad_exc:
        auth_service.login_user(db, UserLogin(email="tai@tlu.edu.vn", password="wrongpassword"))
    assert bad_exc.value.status_code == 401

    with pytest.raises(HTTPException) as rbac_exc:
        require_admin({"sub": "1", "role": "user"})
    assert rbac_exc.value.status_code == 403
    assert require_admin({"sub": "2", "role": "admin"})["role"] == "admin"


def test_register_user_success_and_normalization():
    created_row = {
        "user_id": "11111111-1111-1111-1111-111111111111",
        "email": "student@tlu.edu.vn",
        "full_name": "Sinh viên TLU",
        "role": "user",
        "created_at": "2026-11-29T00:00:00+00:00",
    }
    db = _make_mock_db(select_data=[], insert_data=[created_row])

    res = register_user(
        db=db,
        payload=UserRegister(
            email="  STUDENT@TLU.EDU.VN ",
            full_name=" Sinh viên TLU ",
            password="Password123",
        ),
    )

    assert res.token_type == "bearer"
    assert len(res.access_token) > 20
    assert res.user.email == "student@tlu.edu.vn"
    assert res.user.role == "user"


def test_login_user_invalid_credentials_and_admin_role():
    stored_hash = hash_password("Admin@123")
    user_row = {
        "user_id": "22222222-2222-2222-2222-222222222222",
        "email": "admin@smartrent.vn",
        "full_name": "Admin SmartRent",
        "password_hash": stored_hash,
        "role": "admin",
        "created_at": "2026-11-29T00:00:00+00:00",
    }
    db = _make_mock_db(select_data=[user_row])

    res = login_user(db=db, payload=UserLogin(email="ADMIN@SMARTRENT.VN", password="Admin@123"))
    assert res.user.role == "admin"
    assert res.user.email == "admin@smartrent.vn"

    empty_db = _make_mock_db(select_data=[])
    with pytest.raises(HTTPException) as not_found:
        login_user(db=empty_db, payload=UserLogin(email="ghost@smartrent.vn", password="Admin@123"))
    assert not_found.value.status_code == 401


def test_get_profile_by_id_found_and_not_found():
    row = {
        "user_id": "33333333-3333-3333-3333-333333333333",
        "email": "user@smartrent.vn",
        "full_name": "Người thuê nhà",
        "role": "user",
        "created_at": "2026-11-29T00:00:00+00:00",
    }
    db = _make_mock_db(select_data=[row])
    profile = get_profile_by_id(db=db, user_id=row["user_id"])
    assert profile.email == "user@smartrent.vn"
    assert profile.role == "user"

    empty_db = _make_mock_db(select_data=[])
    with pytest.raises(HTTPException) as exc_info:
        get_profile_by_id(db=empty_db, user_id="non-existent")
    assert exc_info.value.status_code == 404


def test_auth_routes_registered():
    paths = set(app.openapi()["paths"].keys())
    assert "/api/auth/register" in paths
    assert "/api/auth/login" in paths
    assert "/api/auth/me" in paths
