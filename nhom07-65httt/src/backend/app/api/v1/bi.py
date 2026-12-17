"""Admin-only Superset embedding: issues short-lived guest tokens with UUID caching."""

import time

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request

from app.core.config import settings
from app.core.limiter import limiter
from app.core.logging import get_logger
from app.dependencies.auth import require_admin
from app.models.user import User

logger = get_logger("app.api.bi")
router = APIRouter()

DASHBOARD_KEYS = {"d1", "d2", "d3"}

# Cache dashboard embedded UUIDs (1 hour) so switching d1/d2/d3 skips redundant
# Superset search + embedded-lookup calls and avoids Vercel proxy 503 timeouts.
_EMBEDDED_UUID_CACHE: dict[str, tuple[float, str]] = {}
_EMBEDDED_UUID_TTL_SECONDS = 3600.0


async def _superset_login(client: httpx.AsyncClient) -> str:
    resp = await client.post(
        "/api/v1/security/login",
        json={
            "username": settings.SUPERSET_ADMIN_USER,
            "password": settings.SUPERSET_ADMIN_PASSWORD,
            "provider": "db",
            "refresh": False,
        },
    )
    resp.raise_for_status()
    return resp.json()["access_token"]


async def _resolve_embedded_uuid(
    client: httpx.AsyncClient,
    key: str,
    auth: dict[str, str],
    write_headers: dict[str, str],
) -> str:
    allowed_domains = [
        domain.strip().rstrip("/")
        for domain in settings.SUPERSET_EMBED_ALLOWED_DOMAINS.split(",")
        if domain.strip()
    ]
    if not allowed_domains:
        raise HTTPException(
            status_code=503,
            detail="Chưa cấu hình domain được phép nhúng dashboard Superset.",
        )
    cached = _EMBEDDED_UUID_CACHE.get(key)
    if cached and cached[0] > time.monotonic():
        return cached[1]

    listed = await client.get(
        "/api/v1/dashboard/",
        params={"q": f"(filters:!((col:dashboard_title,opr:ct,value:'{key.upper()} -')),page_size:20)"},
        headers=auth,
    )
    listed.raise_for_status()
    results = listed.json().get("result", [])
    if not results:
        raise HTTPException(status_code=404, detail="Dashboard not found")
    dash_id = results[0]["id"]

    embedded = await client.get(f"/api/v1/dashboard/{dash_id}/embedded", headers=auth)
    if embedded.status_code == 200:
        embedded_config = embedded.json()["result"]
        embedded_uuid = embedded_config["uuid"]
        if set(embedded_config.get("allowed_domains", [])) != set(allowed_domains):
            updated = await client.post(
                f"/api/v1/dashboard/{dash_id}/embedded",
                json={"allowed_domains": allowed_domains},
                headers=write_headers,
            )
            updated.raise_for_status()
            embedded_uuid = updated.json()["result"]["uuid"]
    else:
        created = await client.post(
            f"/api/v1/dashboard/{dash_id}/embedded",
            json={"allowed_domains": allowed_domains},
            headers=write_headers,
        )
        created.raise_for_status()
        embedded_uuid = created.json()["result"]["uuid"]

    _EMBEDDED_UUID_CACHE[key] = (time.monotonic() + _EMBEDDED_UUID_TTL_SECONDS, embedded_uuid)
    return embedded_uuid


@router.get("/embed")
@limiter.limit(settings.RATE_LIMIT_ADMIN)
async def bi_embed(
    request: Request,
    dashboard: str = Query("d1"),
    current_user: User = Depends(require_admin),
):
    """Return what the frontend needs to embed a Superset dashboard."""
    key = dashboard.lower()
    if key not in DASHBOARD_KEYS:
        raise HTTPException(status_code=400, detail="Unknown dashboard")
    if not settings.SUPERSET_ADMIN_PASSWORD:
        raise HTTPException(status_code=503, detail="Superset chưa được cấu hình trên máy chủ.")

    try:
        async with httpx.AsyncClient(
            base_url=settings.SUPERSET_URL,
            timeout=httpx.Timeout(10.0, connect=3.0),
        ) as client:
            token = await _superset_login(client)
            auth = {"Authorization": f"Bearer {token}"}

            csrf_resp = await client.get("/api/v1/security/csrf_token/", headers=auth)
            csrf_resp.raise_for_status()
            csrf_token = csrf_resp.json()["result"]
            write_headers = {
                **auth,
                "X-CSRFToken": csrf_token,
                "Referer": settings.SUPERSET_URL.rstrip("/"),
            }

            embedded_uuid = await _resolve_embedded_uuid(client, key, auth, write_headers)

            guest = await client.post(
                "/api/v1/security/guest_token/",
                json={
                    "user": {
                        "username": f"bi-{current_user.id}",
                        "first_name": "BI",
                        "last_name": "Viewer",
                    },
                    "resources": [{"type": "dashboard", "id": embedded_uuid}],
                    "rls": [],
                },
                headers=write_headers,
            )
            guest.raise_for_status()
            guest_token = guest.json()["token"]
    except HTTPException:
        raise
    except httpx.HTTPError as exc:
        logger.error("Superset embed failed: %s", exc)
        raise HTTPException(status_code=502, detail="Không thể kết nối đến Superset.") from exc

    return {
        "superset_url": settings.SUPERSET_PUBLIC_URL.rstrip("/"),
        "dashboard_id": embedded_uuid,
        "guest_token": guest_token,
    }
