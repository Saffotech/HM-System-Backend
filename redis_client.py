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
