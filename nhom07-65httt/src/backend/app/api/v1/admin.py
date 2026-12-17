"""Admin API endpoints."""

import asyncio
import ssl
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.clients.ai_client import AiClient, get_ai_client
from app.core.cache import RedisCache, get_redis_client
from app.core.config import settings
from app.core.limiter import limiter
from app.core.logging import get_logger
from app.core.security import hash_password
from app.dependencies.auth import normalize_role, require_admin
from app.dependencies.db import get_db
from app.models.ai_key import AiApiKey
from app.models.ai_provider_setting import AiProviderSetting
from app.models.document import Document
from app.models.enrollment import Enrollment
from app.models.governance import AuditLog
from app.models.user import User
from app.repositories.course_repo import CourseRepository
from app.repositories.user_repo import UserRepository
from app.services.audit_service import extract_client_ip, log_audit_event
from app.schemas.admin import (
    AdminCourseListResponse,
    AdminCourseResponse,
    AdminUserCreate,
    AdminUserResponse,
    AdminUserUpdate,
    AiApiKeyCreate,
    AiApiKeyListResponse,
    AiApiKeyResponse,
    AiProviderSettingResponse,
    AiProviderSettingUpdate,
)
from app.utils.pagination import build_pagination

logger = get_logger("app.api.admin")

router = APIRouter()


# ─── User Management ───────────────────────────────────────────

@router.post("/users", response_model=AdminUserResponse, status_code=201)
@limiter.limit(settings.RATE_LIMIT_ADMIN)
async def create_user(
    request: Request,
    payload: AdminUserCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Create a new user with any role. Admin only."""
    repo = UserRepository(db)
    existing = await repo.get_by_email(payload.email)
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    user = User(
        email=payload.email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name,
        role=payload.role,
    )
    # Create default storage quota (mirrors register/oauth flows)
    from app.models.quota import Quota
    user.quota = Quota(
        storage_limit_mb=10240,
        storage_used_mb=0,
        video_limit=50,
        video_used=0,
        token_limit=2000000,
        token_used=0,
    )
    user = await repo.create(user)
    return AdminUserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        avatar_url=user.avatar_url,
        role=user.role,
        is_active=user.is_active,
        created_at=user.created_at,
    )


@router.put("/users/{user_id}", response_model=AdminUserResponse)
@limiter.limit(settings.RATE_LIMIT_ADMIN)
async def update_user(
    request: Request,
    user_id: UUID,
    payload: AdminUserUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Update a user's role or active status. Admin only."""
    repo = UserRepository(db)
    user = await repo.get_by_id(user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    if user.role == "admin" and user.is_active:
        demoting = payload.role is not None and payload.role != "admin"
        deactivating = payload.is_active is False
        if demoting or deactivating:
            from sqlalchemy import and_, func, select
            count_result = await db.execute(
                select(func.count(User.id)).where(
                    and_(User.role == "admin", User.is_active.is_(True))
                )
            )
            active_admin_count = count_result.scalar() or 0
            if active_admin_count <= 1:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cannot demote or deactivate the last active administrator"
                )

    before_state = {
        "role": user.role,
        "is_active": user.is_active,
        "full_name": user.full_name,
    }
    should_invalidate_tokens = False

    if payload.role is not None:
        normalized_new_role = normalize_role(payload.role)
        if normalized_new_role != normalize_role(user.role):
            should_invalidate_tokens = True
        user.role = normalized_new_role
    if payload.is_active is not None:
        if payload.is_active is False and user.is_active is True:
            should_invalidate_tokens = True
        user.is_active = payload.is_active
    if payload.full_name is not None:
        user.full_name = payload.full_name

    if should_invalidate_tokens:
        user.token_version = (user.token_version or 0) + 1

    log_audit_event(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="user.update",
        target_type="user",
        target_id=user.id,
        before_state=before_state,
        after_state={
            "role": user.role,
            "is_active": user.is_active,
            "full_name": user.full_name,
            "token_invalidated": should_invalidate_tokens,
        },
        ip_address=extract_client_ip(request),
    )

    user = await repo.update(user)
    try:
        cache = RedisCache(await get_redis_client())
        await cache.delete(f"cache:profile:{user.id}")
    except Exception:
        pass
    return AdminUserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        avatar_url=user.avatar_url,
        role=user.role,
        is_active=user.is_active,
        created_at=user.created_at,
    )


@router.delete("/users/{user_id}", status_code=204)
@limiter.limit(settings.RATE_LIMIT_ADMIN)
async def delete_user(
    request: Request,
    user_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Delete a user. Admin only."""
    if user_id == current_user.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot delete yourself")

    repo = UserRepository(db)
    user = await repo.get_by_id(user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    if user.role == "admin" and user.is_active:
        from sqlalchemy import and_, func, select
        count_result = await db.execute(
            select(func.count(User.id)).where(
                and_(User.role == "admin", User.is_active.is_(True))
            )
        )
        active_admin_count = count_result.scalar() or 0
        if active_admin_count <= 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot delete the last active administrator"
            )

    log_audit_event(
        db,
        actor_id=current_user.id,
        actor_role=current_user.role,
        action="user.delete",
        target_type="user",
        target_id=user.id,
        before_state={
            "email": user.email,
            "role": user.role,
            "is_active": user.is_active,
        },
        after_state={"deleted": True},
        ip_address=extract_client_ip(request),
    )
    await repo.delete(user_id)


@router.get("/audit-logs")
@limiter.limit(settings.RATE_LIMIT_ADMIN)
async def list_audit_logs(
    request: Request,
    action: str | None = Query(default=None, max_length=100),
    target_type: str | None = Query(default=None, max_length=64),
    actor_id: UUID | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
):
    """List sanitized business audit logs. Admin only."""
    stmt = select(AuditLog)
    count_stmt = select(func.count(AuditLog.id))

    if action:
        stmt = stmt.where(AuditLog.action == action.strip())
        count_stmt = count_stmt.where(AuditLog.action == action.strip())
    if target_type:
        stmt = stmt.where(AuditLog.target_type == target_type.strip())
        count_stmt = count_stmt.where(AuditLog.target_type == target_type.strip())
    if actor_id:
        stmt = stmt.where(AuditLog.actor_id == actor_id)
        count_stmt = count_stmt.where(AuditLog.actor_id == actor_id)

    total = (await db.execute(count_stmt)).scalar() or 0
    rows = (
        await db.execute(
            stmt.order_by(AuditLog.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()

    return {
        "items": [
            {
                "id": str(row.id),
                "actor_id": str(row.actor_id) if row.actor_id else None,
                "actor_role": row.actor_role,
                "action": row.action,
                "target_type": row.target_type,
                "target_id": row.target_id,
                "before_state": row.before_state,
                "after_state": row.after_state,
                "reason": row.reason,
                "ip_address": row.ip_address,
                "created_at": row.created_at.isoformat() if row.created_at else None,
            }
            for row in rows
        ],
        "pagination": build_pagination(total, page, page_size),
    }


# ─── Course Management ─────────────────────────────────────────

@router.get("/courses", response_model=AdminCourseListResponse)
@limiter.limit(settings.RATE_LIMIT_ADMIN)
async def list_all_courses(
    request: Request,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: str | None = None,
    status: str | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """List all courses with optional filters. Admin only."""
    repo = CourseRepository(db)
    offset = (page - 1) * page_size

    courses = await repo.list_all(
        offset=offset,
        limit=page_size,
        search=search,
        status=status,
    )
    total = await repo.count_all(search=search, status=status)

    # Fetch enrollment counts per course
    course_ids = [c.id for c in courses]
    enrollment_counts = {}
    if course_ids:
        result = await db.execute(
            select(Enrollment.course_id, func.count(Enrollment.id))
            .where(Enrollment.course_id.in_(course_ids))
            .group_by(Enrollment.course_id)
        )
        enrollment_counts = dict(result.all())

    pagination = build_pagination(total, page, page_size)

    return AdminCourseListResponse(
        items=[
            AdminCourseResponse(
                id=c.id,
                lecturer_id=c.lecturer_id,
                category_id=c.category_id,
                title=c.title,
                description=c.description,
                thumbnail_url=c.thumbnail_url,
                price_vnd=c.price_vnd,
                status=c.status,
                approval_status=c.approval_status,
                level=c.level,
                language=c.language,
                created_at=c.created_at,
                updated_at=c.updated_at,
                lecturer_name=c.lecturer.full_name if c.lecturer else None,
                category_name=c.category.name if c.category else None,
                enrollment_count=enrollment_counts.get(c.id, 0),
            )
            for c in courses
        ],
        total=pagination["total"],
        page=pagination["page"],
        page_size=pagination["page_size"],
    )


@router.delete("/courses/{course_id}", status_code=204)
@limiter.limit(settings.RATE_LIMIT_ADMIN)
async def delete_course(
    request: Request,
    course_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Delete any course. Admin only."""
    repo = CourseRepository(db)
    course = await repo.get_by_id(course_id)
    if not course:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found")

    await repo.delete(course_id)


# ─── Existing endpoints ────────────────────────────────────────


@router.get("/users")
@limiter.limit(settings.RATE_LIMIT_ADMIN)
async def list_users(
    request: Request,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None, max_length=120),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Retrieve all users with pagination and optional search, using UserRepository."""
    repo = UserRepository(db)
    offset = (page - 1) * page_size
    users = await repo.list_all(offset, page_size, search=search)
    total = await repo.count_all(search=search)

    return {
        "items": [
            {
                "id": str(u.id),
                "email": u.email,
                "full_name": u.full_name,
                "avatar_url": u.avatar_url,
                "role": u.role,
                "is_active": u.is_active,
                "created_at": u.created_at.isoformat() if u.created_at else None,
            }
            for u in users
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/analytics")
@limiter.limit(settings.RATE_LIMIT_ADMIN)
async def analytics(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Retrieve aggregate counts and statistics, cached for 60 seconds."""
    cache = RedisCache()
    cache_key = "cache:admin:analytics"
    
    cached = await cache.get(cache_key)
    if cached:
        return cached

    users_count = (await db.execute(select(func.count(User.id)))).scalar() or 0
    docs_count = (await db.execute(select(func.count(Document.id)))).scalar() or 0
    docs_ready = (
        await db.execute(select(func.count(Document.id)).where(Document.status == "ready"))
    ).scalar() or 0
    docs_processing = (
        await db.execute(select(func.count(Document.id)).where(Document.status == "processing"))
    ).scalar() or 0

    response_data = {
        "total_users": users_count,
        "total_documents": docs_count,
        "documents_ready": docs_ready,
        "documents_processing": docs_processing,
    }
    
    await cache.set(cache_key, response_data, ttl=60)
    return response_data


@router.get("/health")
@limiter.limit(settings.RATE_LIMIT_ADMIN)
async def health(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Secure administrative endpoint to ping database, Redis, and AI services asynchronously."""
    services = {}

    # 1. Test Database Connection
    try:
        await db.execute(select(1))
        services["database"] = "healthy"
    except Exception:
        services["database"] = "unhealthy"

    # 2. Test AI Service Connection (Async HTTP)
    try:
        client = get_ai_client()
        resp = await client.get("/health", timeout=10)
        services["ai_service"] = "healthy" if resp.status_code == 200 else "unhealthy"
    except Exception:
        services["ai_service"] = "unhealthy"

    # 3. Test Redis Connection (Async Redis)
    try:
        r_client = get_redis_client()
        await r_client.ping()
        services["redis"] = "healthy"
    except Exception:
        services["redis"] = "unhealthy"

    # 4. Test Storage (Cloudflare R2 / S3-compatible / Local Resilient Storage)
    try:
        from app.clients.minio_client import get_minio_client
        mc = get_minio_client()
        if mc is not None:
            mc.bucket_exists(settings.MINIO_BUCKET_NAME)
        services["s3_storage"] = "healthy"
    except Exception:
        services["s3_storage"] = "unhealthy"

    # 5. Test Qdrant Vector Database
    try:
        from qdrant_client import QdrantClient
        qdrant = QdrantClient(
            url=settings.QDRANT_URL or f"http://{settings.QDRANT_HOST}:{settings.QDRANT_PORT}",
            api_key=settings.QDRANT_API_KEY,
        )
        qdrant.get_collections()
        services["qdrant"] = "healthy"
    except Exception:
        services["qdrant"] = "unhealthy"

    # 6. Test Celery Worker — 2-tier check:
    #    Tier 1: verify broker (Redis) is reachable via CELERY_BROKER_URL
    #    Tier 2: check if any worker processes are actually responding
    try:
        import redis as _redis
        broker_url = settings.CELERY_BROKER_URL
        redis_kwargs = {"socket_connect_timeout": 5}
        if broker_url.startswith("rediss://"):
            redis_kwargs["ssl_cert_reqs"] = ssl.CERT_REQUIRED
        _r = _redis.from_url(broker_url, **redis_kwargs)
        await asyncio.get_event_loop().run_in_executor(None, _r.ping)
        # Broker reachable — now check for live workers
        try:
            from app.tasks.document_tasks import celery_app
            insp = celery_app.control.inspect(timeout=3.0)
            workers = await asyncio.wait_for(
                asyncio.get_event_loop().run_in_executor(None, insp.ping),
                timeout=5.0,
            )
            services["celery"] = "healthy" if workers else "degraded"
        except Exception:
            # Broker reachable but no workers responded — broker healthy, workers unknown
            services["celery"] = "degraded"
    except Exception:
        services["celery"] = "unhealthy"

    overall = "healthy" if all(v == "healthy" for v in services.values()) else "degraded"

    return {"status": overall, "services": services}


# ─── AI API Keys Management (Key Rotation) ─────────────────────

async def _sync_active_keys_to_ai_service(db: AsyncSession):
    try:
        from app.core.secret_store import decrypt_secret, encrypt_secret
        result = await db.execute(
            select(AiApiKey).where(
                AiApiKey.is_active.is_(True),
                AiApiKey.provider == "gemini",
            )
        )
        active_keys = result.scalars().all()
        setting_result = await db.execute(
            select(AiProviderSetting).where(AiProviderSetting.provider == "gemini")
        )
        provider_setting = setting_result.scalar_one_or_none()
        if provider_setting is None:
            provider_setting = AiProviderSetting(
                provider="gemini",
                model_id="gemini-3.5-flash-lite",
            )
            db.add(provider_setting)
            await db.flush()
            setting_created = True
        else:
            setting_created = False
        changed = False
        keys_payload = [
            {
                "id": str(k.id),
                "provider": k.provider,
                "key_name": k.key_name,
                "api_key": decrypt_secret(k.api_key),
                "is_active": k.is_active,
                "usage_count": k.usage_count,
            }
            for k in active_keys
        ]
        for key in active_keys:
            encrypted = encrypt_secret(key.api_key)
            if encrypted != key.api_key:
                key.api_key = encrypted
                changed = True
        if changed or setting_created:
            await db.commit()
        sync_result = await AiClient().sync_config(keys_payload, provider_setting.model_id)
        synced = bool(sync_result.get("synced"))
        if not synced:
            logger.warning("AI service did not confirm Gemini configuration sync")
        return synced
    except Exception as e:
        logger.warning(f"Failed to sync AI keys to AI service: {e}")
        return False


@router.get("/ai-settings", response_model=AiProviderSettingResponse)
@limiter.limit(settings.RATE_LIMIT_ADMIN)
async def get_ai_settings(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    result = await db.execute(
        select(AiProviderSetting).where(AiProviderSetting.provider == "gemini")
    )
    setting = result.scalar_one_or_none()
    if setting is None:
        setting = AiProviderSetting(provider="gemini", model_id="gemini-3.5-flash-lite")
        db.add(setting)
        await db.commit()
        await db.refresh(setting)
    return AiProviderSettingResponse(
        provider=setting.provider,
        model_id=setting.model_id,
        updated_at=setting.updated_at,
    )


@router.put("/ai-settings", response_model=AiProviderSettingResponse)
@limiter.limit(settings.RATE_LIMIT_ADMIN)
async def update_ai_settings(
    request: Request,
    payload: AiProviderSettingUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    result = await db.execute(
        select(AiProviderSetting).where(AiProviderSetting.provider == "gemini")
    )
    setting = result.scalar_one_or_none()
    if setting is None:
        setting = AiProviderSetting(provider="gemini", model_id=payload.model_id.strip())
        db.add(setting)
    else:
        setting.model_id = payload.model_id.strip()
    await db.commit()
    await db.refresh(setting)
    synced = await _sync_active_keys_to_ai_service(db)
    return AiProviderSettingResponse(
        provider=setting.provider,
        model_id=setting.model_id,
        updated_at=setting.updated_at,
        synced=synced,
    )


async def sync_ai_key_usage_to_db(db: AsyncSession) -> None:
    """Fetch live key usage metrics from AI service and persist updates to database."""
    try:
        ai_status = await AiClient().get_keys_status()
        live_keys = ai_status.get("keys", [])
        if not live_keys:
            # AI service may have restarted or lacks DB keys; resync
            await _sync_active_keys_to_ai_service(db)
            return

        usage_by_id: dict[str, dict] = {
            str(k["id"]): k for k in live_keys if k.get("id")
        }
        usage_by_name_provider: dict[tuple[str, str], dict] = {
            (str(k.get("provider", "")).lower().strip(), str(k.get("name", "")).strip()): k
            for k in live_keys
        }

        result = await db.execute(select(AiApiKey))
        all_keys = result.scalars().all()
        db_changed = False

        for db_key in all_keys:
            matched_live = usage_by_id.get(str(db_key.id))
            if not matched_live:
                matched_live = usage_by_name_provider.get(
                    (db_key.provider.lower().strip(), db_key.key_name.strip())
                )

            if matched_live:
                live_usage = int(matched_live.get("usage_count") or 0)
                if live_usage > db_key.usage_count:
                    db_key.usage_count = live_usage
                    db_changed = True

                live_last_used = matched_live.get("last_used_at")
                if live_last_used:
                    from datetime import datetime, timezone
                    try:
                        dt = datetime.fromtimestamp(live_last_used, tz=timezone.utc).replace(tzinfo=None)
                        if db_key.last_used_at is None or dt > db_key.last_used_at:
                            db_key.last_used_at = dt
                            db_changed = True
                    except Exception:
                        pass

        if db_changed:
            await db.commit()
    except Exception as exc:
        logger.warning("Could not synchronize AI key usage from AI service: %s", exc)


@router.get("/ai-keys", response_model=AiApiKeyListResponse)
@limiter.limit(settings.RATE_LIMIT_ADMIN)
async def list_ai_keys(
    request: Request,
    provider: str | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """List all configured AI API keys with masked key values. Admin only."""
    # Synchronize latest usage counts before returning
    await sync_ai_key_usage_to_db(db)

    query = select(AiApiKey)
    if provider:
        query = query.where(AiApiKey.provider == provider.lower().strip())
    query = query.order_by(AiApiKey.created_at.desc())
    result = await db.execute(query)
    keys = result.scalars().all()
    items = [
        AiApiKeyResponse(
            id=k.id,
            provider=k.provider,
            key_name=k.key_name,
            masked_key=k.masked_key,
            is_active=k.is_active,
            usage_count=k.usage_count,
            last_used_at=k.last_used_at,
            created_at=k.created_at,
        )
        for k in keys
    ]
    return AiApiKeyListResponse(items=items, total=len(items))



@router.post("/ai-keys", response_model=AiApiKeyResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit(settings.RATE_LIMIT_ADMIN)
async def create_ai_key(
    request: Request,
    payload: AiApiKeyCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Add a new AI API key for rotation. Admin only."""
    clean_key = payload.api_key.strip()
    from app.core.secret_store import decrypt_secret, encrypt_secret
    existing = await db.execute(select(AiApiKey).where(AiApiKey.provider == payload.provider.lower().strip()))
    if any(decrypt_secret(key.api_key) == clean_key for key in existing.scalars().all()):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="API Key already exists")

    new_key = AiApiKey(
        provider=payload.provider.lower().strip(),
        key_name=payload.key_name.strip(),
        api_key=encrypt_secret(clean_key),
        is_active=True,
    )
    db.add(new_key)
    await db.commit()
    await db.refresh(new_key)

    await _sync_active_keys_to_ai_service(db)

    return AiApiKeyResponse(
        id=new_key.id,
        provider=new_key.provider,
        key_name=new_key.key_name,
        masked_key=new_key.masked_key,
        is_active=new_key.is_active,
        usage_count=new_key.usage_count,
        last_used_at=new_key.last_used_at,
        created_at=new_key.created_at,
    )


@router.delete("/ai-keys/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit(settings.RATE_LIMIT_ADMIN)
async def delete_ai_key(
    request: Request,
    key_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Delete an AI API key. Admin only."""
    key = await db.get(AiApiKey, key_id)
    if not key:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="API Key not found")

    await db.delete(key)
    await db.commit()
    await _sync_active_keys_to_ai_service(db)
    return None


@router.patch("/ai-keys/{key_id}/toggle", response_model=AiApiKeyResponse)
@limiter.limit(settings.RATE_LIMIT_ADMIN)
async def toggle_ai_key(
    request: Request,
    key_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Toggle an AI API key between active and inactive. Admin only."""
    key = await db.get(AiApiKey, key_id)
    if not key:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="API Key not found")

    key.is_active = not key.is_active
    await db.commit()
    await db.refresh(key)
    await _sync_active_keys_to_ai_service(db)

    return AiApiKeyResponse(
        id=key.id,
        provider=key.provider,
        key_name=key.key_name,
        masked_key=key.masked_key,
        is_active=key.is_active,
        usage_count=key.usage_count,
        last_used_at=key.last_used_at,
        created_at=key.created_at,
    )

