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
from src.backend.api.schemas.auth import UserLogin, UserRegister
from src.backend.api.services import auth_service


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


def test_password_hashing_and_token_roundtrip():
    hashed = auth_service.hash_password("secret123")
    assert auth_service.verify_password("secret123", hashed) is True
    assert auth_service.verify_password("wrong", hashed) is False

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
