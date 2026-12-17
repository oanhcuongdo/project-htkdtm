"""Redis cache helper module with fast in-memory TTL fallback & circuit breaker."""

import json
import time
from typing import Any, Optional

import redis.asyncio as aioredis

from app.core.config import settings

# Global Redis connection pool
_redis_client: Optional[aioredis.Redis] = None

# In-process TTL fallback cache + circuit breaker so a slow/unreachable Redis
# never stalls API requests for 5+ seconds.
_memory_cache: dict[str, tuple[float, Any]] = {}
_MEMORY_CACHE_MAX_ENTRIES = 1000
_redis_disabled_until: float = 0.0
_REDIS_COOLDOWN_SECONDS = 60.0


def _mem_get(key: str) -> Optional[Any]:
    entry = _memory_cache.get(key)
    if entry is None:
        return None
    expires_at, value = entry
    if expires_at <= time.monotonic():
        _memory_cache.pop(key, None)
        return None
    return value


def _mem_set(key: str, value: Any, ttl: int) -> None:
    if len(_memory_cache) >= _MEMORY_CACHE_MAX_ENTRIES:
        now = time.monotonic()
        expired = [k for k, (exp, _) in _memory_cache.items() if exp <= now]
        for k in expired:
            _memory_cache.pop(k, None)
        if len(_memory_cache) >= _MEMORY_CACHE_MAX_ENTRIES:
            _memory_cache.clear()
    _memory_cache[key] = (time.monotonic() + max(1, ttl), value)


def _mem_delete(key: str) -> None:
    _memory_cache.pop(key, None)


def _mem_delete_prefix(pattern: str) -> None:
    prefix = pattern.rstrip("*")
    for k in list(_memory_cache.keys()):
        if k.startswith(prefix):
            _memory_cache.pop(k, None)


def get_redis_client() -> aioredis.Redis:
    """Get or initialize the shared async Redis client with short timeouts."""
    global _redis_client
    if _redis_client is None:
        kwargs: dict[str, Any] = {
            "decode_responses": True,
            "max_connections": 50,
            "socket_connect_timeout": 0.8,
            "socket_timeout": 0.8,
        }
        if settings.REDIS_URL.startswith("rediss://") and "ssl_cert_reqs" not in settings.REDIS_URL:
            kwargs["ssl_cert_reqs"] = None
        _redis_client = aioredis.from_url(
            settings.REDIS_URL,
            **kwargs,
        )
    return _redis_client


async def close_redis() -> None:
    """Close the shared Redis client connection pool."""
    global _redis_client
    if _redis_client is not None:
        try:
            if hasattr(_redis_client, "aclose"):
                await _redis_client.aclose()
            else:
                res = _redis_client.close()
                if hasattr(res, "__await__"):
                    await res
        except Exception:
            pass
        _redis_client = None


class RedisCache:
    """Singleton cache service to store/retrieve JSON serializable data in Redis with L1 RAM fallback."""

    def __init__(self) -> None:
        self.redis = get_redis_client()

    async def get(self, key: str) -> Optional[Any]:
        """Get cached item from L1 memory first, then Redis (skipped during circuit-breaker cooldown)."""
        mem_val = _mem_get(key)
        if mem_val is not None:
            return mem_val

        global _redis_disabled_until
        if time.monotonic() < _redis_disabled_until:
            return None

        try:
            val = await self.redis.get(key)
            if val:
                parsed = json.loads(val)
                _mem_set(key, parsed, ttl=30)
                return parsed
        except Exception:
            _redis_disabled_until = time.monotonic() + _REDIS_COOLDOWN_SECONDS
        return None

    async def set(self, key: str, value: Any, ttl: int = 60) -> bool:
        """Store item in L1 memory immediately and mirror to Redis when healthy."""
        _mem_set(key, value, ttl=min(ttl, 60))

        global _redis_disabled_until
        if time.monotonic() < _redis_disabled_until:
            return True

        try:
            val = json.dumps(value)
            await self.redis.set(key, val, ex=ttl)
            return True
        except Exception:
            _redis_disabled_until = time.monotonic() + _REDIS_COOLDOWN_SECONDS
            return False

    async def delete(self, key: str) -> bool:
        """Delete specific key from both L1 memory and Redis."""
        _mem_delete(key)

        global _redis_disabled_until
        if time.monotonic() < _redis_disabled_until:
            return True

        try:
            await self.redis.delete(key)
            return True
        except Exception:
            _redis_disabled_until = time.monotonic() + _REDIS_COOLDOWN_SECONDS
            return False

    async def delete_pattern(self, pattern: str) -> bool:
        """Delete keys matching pattern from both L1 memory and Redis."""
        _mem_delete_prefix(pattern)

        global _redis_disabled_until
        if time.monotonic() < _redis_disabled_until:
            return True

        try:
            keys = []
            async for key in self.redis.scan_iter(match=pattern):
                keys.append(key)
                if len(keys) >= 500:
                    await self.redis.delete(*keys)
                    keys = []
            if keys:
                await self.redis.delete(*keys)
            return True
        except Exception:
            _redis_disabled_until = time.monotonic() + _REDIS_COOLDOWN_SECONDS
            return False

    # Cache key builders
    @staticmethod
    def cache_key_docs(user_id: Any) -> str:
        return f"cache:docs:{user_id}"

    @staticmethod
    def cache_key_sessions(user_id: Any) -> str:
        return f"cache:sessions:{user_id}"

    @staticmethod
    def cache_key_profile(user_id: Any) -> str:
        return f"cache:profile:{user_id}"

    @staticmethod
    def cache_key_quiz_job(job_id: Any) -> str:
        return f"cache:quiz_job:{job_id}"

    @staticmethod
    def cache_key_courses_list(page: int, page_size: int, search: str | None, category_id: Any, min_price: int | None, max_price: int | None, sort_by: str, sort_order: str) -> str:
        return f"cache:courses:l:{page}:{page_size}:s:{search or ''}:c:{category_id or ''}:min:{min_price or ''}:max:{max_price or ''}:sb:{sort_by}:so:{sort_order}"

    @staticmethod
    def cache_key_course_detail(course_id: Any) -> str:
        return f"cache:courses:d:{course_id}"

    @staticmethod
    def cache_key_categories_tree() -> str:
        # Version serialized category fields/tree after fixing legacy URL slugs.
        return "cache:categories:tree:v3"

    @staticmethod
    def cache_key_enrollments(user_id: Any) -> str:
        return f"cache:enrollments:{user_id}"

    @staticmethod
    def cache_key_announcements(course_id: Any) -> str:
        return f"cache:announcements:{course_id}"

    @staticmethod
    def cache_key_lesson(lesson_id: Any) -> str:
        return f"cache:lessons:{lesson_id}"
