import json
import logging
from typing import Any

import redis

from config import settings

logger = logging.getLogger(__name__)

_client: redis.Redis | None = None


def _build_client() -> redis.Redis:
    # One pool shared by all requests. Timeouts stop a dead Redis from hanging the API.
    return redis.Redis.from_url(
        settings.REDIS_URL,
        decode_responses=True,
        socket_timeout=settings.REDIS_SOCKET_TIMEOUT_SECONDS,
        socket_connect_timeout=settings.REDIS_CONNECT_TIMEOUT_SECONDS,
        health_check_interval=30,
        max_connections=20,
    )


def get_client() -> redis.Redis | None:
    global _client
    if _client is None:
        try:
            _client = _build_client()
        except Exception:
            logger.exception("Redis client could not be created")
            return None
    return _client


def close_client() -> None:
    global _client
    if _client is not None:
        try:
            _client.close()
        except Exception:
            logger.exception("Redis client close failed")
        _client = None


def ping() -> bool:
    client = get_client()
    if client is None:
        return False
    try:
        return bool(client.ping())
    except Exception:
        logger.warning("Redis ping failed")
        return False


def cache_get(key: str) -> str | None:
    client = get_client()
    if client is None:
        return None
    try:
        return client.get(key)
    except Exception:
        logger.warning("Redis get failed key=%s", key)
        return None


def cache_set(key: str, value: str, ttl_seconds: int) -> bool:
    client = get_client()
    if client is None:
        return False
    try:
        client.set(key, value, ex=ttl_seconds)
        return True
    except Exception:
        logger.warning("Redis set failed key=%s", key)
        return False


def cache_delete(key: str) -> bool:
    client = get_client()
    if client is None:
        return False
    try:
        client.delete(key)
        return True
    except Exception:
        logger.warning("Redis delete failed key=%s", key)
        return False


def cache_get_json(key: str) -> Any | None:
    raw = cache_get(key)
    if raw is None:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        logger.warning("Redis value was not valid JSON key=%s", key)
        cache_delete(key)
        return None


def cache_set_json(key: str, value: Any, ttl_seconds: int) -> bool:
    return cache_set(key, json.dumps(value), ttl_seconds)


def cache_delete_prefix(prefix: str) -> None:
    """Delete keys that start with prefix. A failure is logged and ignored."""
    client = get_client()
    if client is None:
        return
    try:
        keys = list(client.scan_iter(match=f"{prefix}*", count=100))
        if keys:
            client.delete(*keys)
    except Exception:
        logger.warning("Redis prefix delete failed prefix=%s", prefix)


def read_through(key: str, ttl_seconds: int, load, valid) -> Any:
    """Return a cached JSON value, or load it and store a copy.

    A missing key, a broken value, or a Redis outage all fall through to load().
    """
    cached = cache_get_json(key)
    if valid(cached):
        return cached
    if cached is not None:
        cache_delete(key)
    value = load()
    cache_set_json(key, value, ttl_seconds)
    return value


def invalidate_public_hospitals() -> None:
    cache_delete(hospitals_key())


def invalidate_department_lists(tenant_id: int | None) -> None:
    if not tenant_id:
        return
    for variant in ("admin:active", "admin:inactive", "admin:all", "patient-booking"):
        cache_delete(departments_key(tenant_id, variant))


def invalidate_doctor_directory(tenant_id: int | None, *department_ids: int | None) -> None:
    if not tenant_id:
        return
    for department_id in department_ids:
        if department_id is not None:
            cache_delete(doctors_key(tenant_id, int(department_id)))


def invalidate_doctor_directories(tenant_id: int | None) -> None:
    if not tenant_id:
        return
    cache_delete_prefix(f"doctors:tenant:{int(tenant_id)}:")


def hospitals_key() -> str:
    return "hospitals:public"


def plans_key() -> str:
    return "plans:catalog"


def departments_key(tenant_id: int, variant: str) -> str:
    if variant not in {"admin:active", "admin:inactive", "admin:all", "patient-booking"}:
        raise ValueError("Unknown department cache variant")
    return f"departments:tenant:{int(tenant_id)}:{variant}"


def doctors_key(tenant_id: int, department_id: int) -> str:
    return f"doctors:tenant:{int(tenant_id)}:department:{int(department_id)}"
