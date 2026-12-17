"""Business audit logging service with automatic sensitive-field redaction."""

from typing import Any
from uuid import UUID

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.governance import AuditLog

_SENSITIVE_KEY_TOKENS = (
    "password",
    "passwd",
    "secret",
    "token",
    "api_key",
    "apikey",
    "authorization",
    "cookie",
    "private_key",
    "credential",
    "fernet",
)


def _is_sensitive_key(key: str) -> bool:
    lowered = key.strip().lower()
    return any(tok in lowered for tok in _SENSITIVE_KEY_TOKENS)


def sanitize_audit_payload(value: Any) -> Any:
    """Recursively strip sensitive keys before persisting state snapshots to audit_logs."""
    if value is None:
        return None
    if isinstance(value, dict):
        sanitized: dict[str, Any] = {}
        for k, v in value.items():
            key_str = str(k)
            if _is_sensitive_key(key_str):
                continue
            sanitized[key_str] = sanitize_audit_payload(v)
        return sanitized
    if isinstance(value, list):
        return [sanitize_audit_payload(item) for item in value]
    if isinstance(value, tuple):
        return [sanitize_audit_payload(item) for item in value]
    if isinstance(value, UUID):
        return str(value)
    return value


def extract_client_ip(request: Request | None) -> str | None:
    if request is None:
        return None
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    if request.client and request.client.host:
        return str(request.client.host)[:64]
    return None


def log_audit_event(
    db: AsyncSession,
    *,
    actor_id: UUID | None,
    actor_role: str | None,
    action: str,
    target_type: str,
    target_id: str | UUID,
    before_state: dict[str, Any] | None = None,
    after_state: dict[str, Any] | None = None,
    reason: str | None = None,
    ip_address: str | None = None,
) -> AuditLog:
    """Stage a sanitized AuditLog record in the active DB session (atomic with caller commit)."""
    entry = AuditLog(
        actor_id=actor_id,
        actor_role=actor_role,
        action=action.strip(),
        target_type=target_type.strip(),
        target_id=str(target_id),
        before_state=sanitize_audit_payload(before_state),
        after_state=sanitize_audit_payload(after_state),
        reason=reason.strip() if reason else None,
        ip_address=ip_address,
    )
    db.add(entry)
    return entry
