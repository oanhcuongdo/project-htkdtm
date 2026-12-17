from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from httpx import ASGITransport, AsyncClient

from app.dependencies.auth import (
    ensure_owner_or_admin,
    get_current_user,
    normalize_role,
    require_admin,
    require_lecturer,
    require_roles,
)
from app.main import app
from app.services.audit_service import log_audit_event, sanitize_audit_payload


def _fake_user(role: str, user_id=None):
    return SimpleNamespace(
        id=user_id or uuid4(),
        email=f"{role}@smartedu.local",
        role=role,
        is_active=True,
        token_version=0,
    )


def test_normalize_role_supports_three_canonical_roles_and_instructor_alias():
    assert normalize_role("STUDENT") == "student"
    assert normalize_role("lecturer") == "lecturer"
    assert normalize_role("INSTRUCTOR") == "lecturer"
    assert normalize_role("Admin") == "admin"


def test_require_roles_enforces_allowed_roles():
    dep = require_roles("lecturer", "admin")
    assert dep(_fake_user("lecturer")).role == "lecturer"
    assert dep(_fake_user("INSTRUCTOR")).role == "INSTRUCTOR"
    assert dep(_fake_user("admin")).role == "admin"

    with pytest.raises(HTTPException) as exc:
        dep(_fake_user("student"))
    assert exc.value.status_code == 403


def test_require_admin_and_require_lecturer_respect_normalized_roles():
    assert require_admin(_fake_user("ADMIN")).role == "ADMIN"
    assert require_lecturer(_fake_user("instructor")).role == "instructor"

    with pytest.raises(HTTPException) as exc_admin:
        require_admin(_fake_user("lecturer"))
    assert exc_admin.value.status_code == 403

    with pytest.raises(HTTPException) as exc_lec:
        require_lecturer(_fake_user("student"))
    assert exc_lec.value.status_code == 403


def test_ensure_owner_or_admin_blocks_non_owner():
    owner_id = uuid4()
    other_id = uuid4()

    ensure_owner_or_admin(_fake_user("lecturer", owner_id), owner_id)
    ensure_owner_or_admin(_fake_user("admin", other_id), owner_id)

    with pytest.raises(HTTPException) as exc:
        ensure_owner_or_admin(_fake_user("lecturer", other_id), owner_id)
    assert exc.value.status_code == 403


def test_sanitize_audit_payload_strips_nested_sensitive_keys():
    raw = {
        "role": "lecturer",
        "password": "plain-password",
        "password_hash": "bcrypt-hash",
        "nested": {
            "status": "approved",
            "access_token": "jwt-123",
            "api_key": "sk-secret",
            "client_secret": "shh",
        },
        "items": [{"name": "ok", "refresh_token": "tok-456"}],
    }
    cleaned = sanitize_audit_payload(raw)
    assert cleaned == {
        "role": "lecturer",
        "nested": {"status": "approved"},
        "items": [{"name": "ok"}],
    }


def test_log_audit_event_stages_sanitized_record():
    mock_db = MagicMock()
    actor_id = uuid4()
    target_id = uuid4()
    entry = log_audit_event(
        mock_db,
        actor_id=actor_id,
        actor_role="admin",
        action="user.update",
        target_type="user",
        target_id=target_id,
        before_state={"role": "student", "password_hash": "secret-hash"},
        after_state={"role": "lecturer", "token": "should-be-stripped"},
        reason="Promoted instructor",
        ip_address="127.0.0.1",
    )
    mock_db.add.assert_called_once_with(entry)
    assert entry.before_state == {"role": "student"}
    assert entry.after_state == {"role": "lecturer"}
    assert entry.target_id == str(target_id)
    assert entry.reason == "Promoted instructor"


@pytest.mark.asyncio
async def test_audit_logs_and_governance_routes_enforce_401_and_403():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Unauthenticated -> 401
        res_unauth = await client.get("/api/v1/admin/audit-logs")
        assert res_unauth.status_code == 401

        res_submit = await client.post(f"/api/v1/courses/{uuid4()}/submit-review")
        assert res_submit.status_code == 401

        # Authenticated student -> 403 on admin audit logs and lecturer submit-review
        app.dependency_overrides[get_current_user] = lambda: _fake_user("student")
        try:
            res_student_audit = await client.get("/api/v1/admin/audit-logs")
            assert res_student_audit.status_code == 403

            res_student_submit = await client.post(f"/api/v1/courses/{uuid4()}/submit-review")
            assert res_student_submit.status_code == 403
        finally:
            app.dependency_overrides.pop(get_current_user, None)

        # Authenticated lecturer -> 403 on admin audit logs
        app.dependency_overrides[get_current_user] = lambda: _fake_user("lecturer")
        try:
            res_lec_audit = await client.get("/api/v1/admin/audit-logs")
            assert res_lec_audit.status_code == 403
        finally:
            app.dependency_overrides.pop(get_current_user, None)
