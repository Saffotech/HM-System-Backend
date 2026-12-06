"""Resolve which hospital desks one account may open.

The primary role stays the job title. Extra desks are rows in user_module_grants.
A hospital can turn a desk off for everyone. Redis caches the result and is
never required; a cache miss or a dead Redis reads Postgres.
"""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy.orm import Session

from Models.module_access import TenantModuleSetting, UserModuleGrant
from Models.role import Role
from Models.user import User
from Services.role_policy import caller_role_name
from Services.tenant_permission_service import permission_names_for_role, permission_names_for_user

# module key -> the existing role whose screens and permissions that desk uses
MODULE_ROLES = {
    "opd": "opd_billing",
    "ipd": "ipd",
    "doctor": "doctor",
    "nurse": "nurse",
    "pharmacy": "pharmacist",
    "lab": "lab_technician",
    "reception": "receptionist",
}
ROLE_MODULES = {role: key for key, role in MODULE_ROLES.items()}
MODULE_LABELS = {
    "opd": "OPD",
    "ipd": "IPD",
    "doctor": "Doctor",
    "nurse": "Nurse",
    "pharmacy": "Pharmacy",
    "lab": "Lab Technician",
    "reception": "Receptionist",
}
GRANT_MANAGERS = frozenset({"admin", "manager"})
CACHE_TTL_SECONDS = 60


def _cache_key(tenant_id: int, user_id: int) -> str:
    return f"module-access:{tenant_id}:{user_id}"


def _drop_cache(tenant_id: int | None, user_id: int | None = None) -> None:
    if tenant_id is None:
        return
    from redis_client import cache_delete, cache_delete_prefix

    if user_id is None:
        cache_delete_prefix(f"module-access:{tenant_id}:")
    else:
        cache_delete(_cache_key(tenant_id, user_id))


def module_for_role(role_name: str | None) -> str | None:
    return ROLE_MODULES.get(role_name or "")


def assert_can_manage_grants(actor: User) -> None:
    if actor.tenant_id is None or caller_role_name(actor) not in GRANT_MANAGERS:
        raise HTTPException(status_code=403, detail="Not allowed to manage module access")


def assert_can_manage_hospital_modules(actor: User) -> None:
    if actor.tenant_id is None or caller_role_name(actor) != "admin":
        raise HTTPException(status_code=403, detail="Only a hospital admin can change hospital modules")


def enabled_module_keys(db: Session, tenant_id: int) -> set[str]:
    rows = (
        db.query(TenantModuleSetting)
        .filter(TenantModuleSetting.tenant_id == tenant_id)
        .all()
    )
    disabled = {row.module_key for row in rows if not row.is_enabled}
    return set(MODULE_ROLES) - disabled


def _role_by_name(db: Session, name: str) -> Role | None:
    return db.query(Role).filter(Role.name == name).first()


def _validate_grant_keys(db: Session, tenant_id: int, primary_role: str, keys: list[str]) -> list[str]:
    enabled = enabled_module_keys(db, tenant_id)
    primary_module = module_for_role(primary_role)
    cleaned: list[str] = []
    seen: set[str] = set()
    for raw in keys:
        key = (raw or "").strip().lower()
        if key not in MODULE_ROLES:
            raise HTTPException(status_code=422, detail=f"Unknown module '{raw}'")
        if key == primary_module or key in seen:
            continue
        if key not in enabled:
            raise HTTPException(status_code=400, detail=f"Module '{key}' is turned off for this hospital")
        seen.add(key)
        cleaned.append(key)
    return cleaned


def replace_user_grants(db: Session, user: User, keys: list[str]) -> list[str]:
    if user.tenant_id is None:
        raise HTTPException(status_code=400, detail="This account is not linked to a hospital")
    role_name = caller_role_name(user)
    if role_name not in set(MODULE_ROLES.values()):
        raise HTTPException(status_code=400, detail="Extra modules can be given only to hospital staff desks")
    cleaned = _validate_grant_keys(db, user.tenant_id, role_name, keys)
    db.query(UserModuleGrant).filter(UserModuleGrant.user_id == user.id).delete(synchronize_session=False)
    now = datetime.now(timezone.utc)
    for key in cleaned:
        db.add(UserModuleGrant(user_id=user.id, tenant_id=user.tenant_id, module_key=key, created_at=now))
    db.flush()
    _drop_cache(user.tenant_id, user.id)
    return cleaned


def set_hospital_modules(db: Session, tenant_id: int, modules: list[dict]) -> list[dict]:
    now = datetime.now(timezone.utc)
    for item in modules:
        key = (item.get("key") or "").strip().lower()
        if key not in MODULE_ROLES:
            raise HTTPException(status_code=422, detail=f"Unknown module '{item.get('key')}'")
        enabled = bool(item.get("enabled"))
        row = (
            db.query(TenantModuleSetting)
            .filter(TenantModuleSetting.tenant_id == tenant_id, TenantModuleSetting.module_key == key)
            .first()
        )
        if row is None:
            db.add(TenantModuleSetting(tenant_id=tenant_id, module_key=key, is_enabled=enabled, updated_at=now))
        else:
            row.is_enabled = enabled
            row.updated_at = now
        if not enabled:
            db.query(UserModuleGrant).filter(
                UserModuleGrant.tenant_id == tenant_id,
                UserModuleGrant.module_key == key,
            ).delete(synchronize_session=False)
    db.flush()
    _drop_cache(tenant_id)
    return hospital_catalog(db, tenant_id)


def hospital_catalog(db: Session, tenant_id: int) -> list[dict]:
    enabled = enabled_module_keys(db, tenant_id)
    return [
        {"key": key, "label": MODULE_LABELS[key], "role_name": role, "enabled": key in enabled}
        for key, role in MODULE_ROLES.items()
    ]


def _compute(db: Session, user: User) -> dict:
    role_name = caller_role_name(user)
    primary_module = module_for_role(role_name)
    if user.tenant_id is None or primary_module is None:
        return {
            "primary_role": role_name or None,
            "primary_module": primary_module,
            "grants": [],
            "allowed_modules": [],
            "permissions": permission_names_for_user(db, user),
        }
    enabled = enabled_module_keys(db, user.tenant_id)
    grant_rows = (
        db.query(UserModuleGrant.module_key)
        .filter(UserModuleGrant.user_id == user.id, UserModuleGrant.tenant_id == user.tenant_id)
        .all()
    )
    grants = [row[0] for row in grant_rows if row[0] in enabled and row[0] != primary_module]
    allowed = []
    permissions: set[str] = set()
    if primary_module in enabled:
        allowed.append({"key": primary_module, "label": MODULE_LABELS[primary_module], "source": "primary"})
        permissions.update(permission_names_for_user(db, user))
    for key in grants:
        allowed.append({"key": key, "label": MODULE_LABELS[key], "source": "grant"})
        role = _role_by_name(db, MODULE_ROLES[key])
        if role is not None:
            permissions.update(permission_names_for_role(db, user.tenant_id, role))
    return {
        "primary_role": role_name,
        "primary_module": primary_module if primary_module in enabled else None,
        "grants": grants,
        "allowed_modules": allowed,
        "permissions": sorted(permissions),
    }


def resolve_access(db: Session, user: User) -> dict:
    if user.tenant_id is None or module_for_role(caller_role_name(user)) is None:
        return _compute(db, user)
    from redis_client import cache_get_json, cache_set_json

    key = _cache_key(user.tenant_id, user.id)
    cached = cache_get_json(key)
    if isinstance(cached, dict) and "allowed_modules" in cached and "permissions" in cached:
        return cached
    resolved = _compute(db, user)
    cache_set_json(key, resolved, CACHE_TTL_SECONDS)
    return resolved


def user_has_module(db: Session, user: User, module_key: str) -> bool:
    return any(item["key"] == module_key for item in resolve_access(db, user)["allowed_modules"])


def access_payload(db: Session, user: User) -> dict:
    resolved = resolve_access(db, user)
    return {
        "user_id": user.id,
        "primary_role": resolved["primary_role"],
        "primary_module": resolved["primary_module"],
        "grants": resolved["grants"],
        "allowed_modules": resolved["allowed_modules"],
    }
