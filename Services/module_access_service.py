"""Resolve which hospital desks one account may open.

The primary role stays the job title. Extra desks are rows in user_module_grants.
A hospital can turn a desk off for everyone. Redis caches the result and is
never required; a cache miss or a dead Redis reads Postgres.
"""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy.orm import Session

from Models.module_access import TenantModuleSetting, UserModuleDepartment, UserModuleGrant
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


# Doctor and lab desks are tied to a department. The others are not.
MODULE_DEPARTMENT_KIND = {"doctor": "doctor", "lab": "lab"}


def active_departments(db: Session, tenant_id: int) -> list[dict]:
    from Models.department import Department

    rows = (
        db.query(Department)
        .filter(Department.tenant_id == tenant_id, Department.is_active.is_(True))
        .order_by(Department.name.asc())
        .all()
    )
    return [
        {"id": row.id, "name": row.name, "code": row.code, "kind": row.kind or "doctor"}
        for row in rows
    ]


def _department_payload(user: User) -> dict | None:
    department = getattr(user, "department", None)
    if department is None:
        return None
    return {
        "id": department.id,
        "name": department.name,
        "code": department.code,
        "kind": department.kind or "doctor",
    }


def hospital_catalog(db: Session, tenant_id: int) -> list[dict]:
    enabled = enabled_module_keys(db, tenant_id)
    return [
        {
            "key": key,
            "label": MODULE_LABELS[key],
            "role_name": role,
            "enabled": key in enabled,
            "needs_department": key in MODULE_DEPARTMENT_KIND,
            "department_kind": MODULE_DEPARTMENT_KIND.get(key),
        }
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
        .order_by(UserModuleGrant.id.asc())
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
    role_name = caller_role_name(user)
    if (
        isinstance(cached, dict)
        and "allowed_modules" in cached
        and "permissions" in cached
        and cached.get("primary_role") == (role_name or None)
    ):
        return cached
    resolved = _compute(db, user)
    cache_set_json(key, resolved, CACHE_TTL_SECONDS)
    return resolved


def user_has_module(db: Session, user: User, module_key: str) -> bool:
    return any(item["key"] == module_key for item in resolve_access(db, user)["allowed_modules"])


_PRIMARY_PROFILE_ATTR = {
    "doctor": "doctor_profile",
    "nurse": "nurse_profile",
    "opd_billing": "opd_billing_profile",
    "ipd": "ipd_profile",
    "pharmacist": "pharmacist_profile",
    "receptionist": "receptionist_profile",
    "lab_technician": "lab_technician_profile",
}


def _primary_profile_row(user: User, attr: str | None):
    return getattr(user, attr, None) if attr else None


def primary_profile_view(db: Session, user: User) -> dict:
    """Job details always come from the primary role, even on another module's profile."""
    role_name = caller_role_name(user)
    module_key = module_for_role(role_name)
    label = MODULE_LABELS.get(module_key) or (role_name or "")
    profile = _primary_profile_row(user, _PRIMARY_PROFILE_ATTR.get(role_name))
    languages = []
    if profile is not None and isinstance(getattr(profile, "languages", None), list):
        languages = list(profile.languages)
    shift = None
    if profile is not None:
        shift = {
            "name": getattr(profile, "shift_name", None),
            "start_time": getattr(profile, "shift_start_time", None),
            "end_time": getattr(profile, "shift_end_time", None),
        }
    access = resolve_access(db, user)
    return {
        "employee_id": getattr(profile, "employee_id", None) if profile is not None else None,
        "joining_date": getattr(profile, "joining_date", None) if profile is not None else None,
        "qualification": getattr(profile, "qualification", None) if profile is not None else None,
        "experience_years": getattr(profile, "experience_years", None) if profile is not None else None,
        "bio": getattr(profile, "bio", None) if profile is not None else None,
        "languages": languages,
        "shift": shift,
        "role_display": f"{label} · Primary" if label else None,
        "primary_role": role_name or None,
        "primary_role_label": label or None,
        "extra_modules": [
            {"key": item["key"], "label": item["label"]}
            for item in access["allowed_modules"]
            if item.get("source") == "grant"
        ],
    }


def _shift_class(response):
    field = response.__class__.model_fields.get("shift")
    if field is None:
        return None
    for arg in getattr(field.annotation, "__args__", ()):
        if isinstance(arg, type) and hasattr(arg, "model_fields"):
            return arg
    return None


def stamp_primary_profile(db: Session, user: User, response):
    info = primary_profile_view(db, user)
    for key in ("employee_id", "joining_date", "qualification", "experience_years", "bio"):
        if hasattr(response, key) and info.get(key) is not None:
            setattr(response, key, info[key])
    if info["languages"] and hasattr(response, "languages"):
        response.languages = info["languages"]
    if info["shift"] and any(info["shift"].values()) and hasattr(response, "shift"):
        current = response.shift
        shift_cls = current.__class__ if current is not None else _shift_class(response)
        if shift_cls is not None:
            response.shift = shift_cls(**info["shift"])
    response.role_display = info["role_display"]
    response.primary_role = info["primary_role"]
    response.primary_role_label = info["primary_role_label"]
    response.extra_modules = info["extra_modules"]
    return response


def _validate_module_departments(db: Session, user: User, module_key: str, department_ids: list[int]) -> list[int]:
    from Models.department import Department

    kind = MODULE_DEPARTMENT_KIND.get(module_key)
    if kind is None:
        raise HTTPException(status_code=422, detail=f"Module '{module_key}' does not take a department")
    cleaned: list[int] = []
    seen: set[int] = set()
    for raw in department_ids:
        if raw in seen:
            continue
        seen.add(raw)
        cleaned.append(raw)
    if not cleaned:
        raise HTTPException(
            status_code=400,
            detail=f"Module '{module_key}' requires a department",
        )
    rows = (
        db.query(Department)
        .filter(Department.id.in_(cleaned), Department.tenant_id == user.tenant_id)
        .all()
    )
    found = {row.id: row for row in rows}
    for department_id in cleaned:
        row = found.get(department_id)
        if row is None:
            raise HTTPException(status_code=400, detail="Department is not in this hospital")
        if not row.is_active:
            raise HTTPException(status_code=400, detail=f"Department '{row.name}' is inactive")
        if (row.kind or "doctor") != kind:
            raise HTTPException(
                status_code=400,
                detail=f"Department '{row.name}' does not match module '{module_key}'",
            )
    return cleaned


def sync_department_assignments(
    db: Session,
    user: User,
    held_modules: set[str],
    assignments: dict[str, list[int]] | None,
) -> None:
    """Keep module departments. Never writes users.department_id."""
    stale = db.query(UserModuleDepartment).filter(UserModuleDepartment.user_id == user.id)
    if held_modules:
        stale = stale.filter(UserModuleDepartment.module_key.notin_(held_modules))
    stale.delete(synchronize_session=False)
    if assignments is None:
        db.flush()
        _drop_cache(user.tenant_id, user.id)
        return
    now = datetime.now(timezone.utc)
    for module_key, department_ids in assignments.items():
        key = (module_key or "").strip().lower()
        if key not in held_modules:
            raise HTTPException(status_code=400, detail=f"Module '{key}' is not assigned to this person")
        cleaned = _validate_module_departments(db, user, key, department_ids or [])
        db.query(UserModuleDepartment).filter(
            UserModuleDepartment.user_id == user.id,
            UserModuleDepartment.module_key == key,
        ).delete(synchronize_session=False)
        for index, department_id in enumerate(cleaned):
            db.add(
                UserModuleDepartment(
                    user_id=user.id,
                    tenant_id=user.tenant_id,
                    module_key=key,
                    department_id=department_id,
                    is_selected=index == 0,
                    created_at=now,
                    updated_at=now,
                )
            )
    db.flush()
    _require_held_departments(db, user, held_modules)
    _clear_invalid_selections(db, user)
    db.flush()
    _drop_cache(user.tenant_id, user.id)


def _require_held_departments(db: Session, user: User, held_modules: set[str]) -> None:
    primary = module_for_role(caller_role_name(user))
    for key in held_modules:
        if key not in MODULE_DEPARTMENT_KIND:
            continue
        if assigned_department_ids(db, user, key):
            continue
        if key == primary and user.department_id:
            continue
        raise HTTPException(
            status_code=400,
            detail=f"Module '{key}' requires a department",
        )


def _clear_invalid_selections(db: Session, user: User) -> None:
    """Drop a selected flag when that department is no longer assigned."""
    rows = (
        db.query(UserModuleDepartment)
        .filter(UserModuleDepartment.user_id == user.id)
        .order_by(UserModuleDepartment.module_key.asc(), UserModuleDepartment.id.asc())
        .all()
    )
    by_module: dict[str, list[UserModuleDepartment]] = {}
    for row in rows:
        by_module.setdefault(row.module_key, []).append(row)
    for group in by_module.values():
        selected = [row for row in group if row.is_selected]
        if len(selected) == 1:
            continue
        keep = min(selected, key=lambda row: row.id) if selected else group[0]
        for row in group:
            row.is_selected = row is keep


def set_active_department(db: Session, user: User, module_key: str, department_id: int) -> dict:
    """Remember which assigned department this person is viewing. Does not change assignments."""
    key = (module_key or "").strip().lower()
    if key not in MODULE_DEPARTMENT_KIND:
        raise HTTPException(status_code=422, detail=f"Module '{module_key}' does not take a department")
    if not user_has_module(db, user, key):
        raise HTTPException(status_code=403, detail="Module access denied")
    if department_id not in assigned_department_ids(db, user, key):
        raise HTTPException(status_code=400, detail="That department is not assigned for this module")
    _validate_module_departments(db, user, key, [department_id])
    rows = (
        db.query(UserModuleDepartment)
        .filter(UserModuleDepartment.user_id == user.id, UserModuleDepartment.module_key == key)
        .all()
    )
    now = datetime.now(timezone.utc)
    for row in rows:
        row.is_selected = row.department_id == department_id
        row.updated_at = now
    try:
        db.flush()
        db.commit()
    except Exception:
        db.rollback()
        raise
    _drop_cache(user.tenant_id, user.id)
    return access_payload(db, user)


def clinician_available(db: Session, user_id: int, module_key: str, department_id: int | None) -> bool:
    """True when this person can still be booked for that desk and department."""
    user = (
        db.query(User)
        .filter(User.id == user_id, User.is_active.is_(True), User.deleted_at.is_(None))
        .first()
    )
    if user is None:
        return False
    assigned = assigned_department_ids(db, user, module_key)
    if department_id is not None and department_id in assigned and user_has_module(db, user, module_key):
        return True
    if caller_role_name(user) == MODULE_ROLES.get(module_key):
        if department_id is None or user.department_id in (None, department_id):
            return True
        return department_id in assigned
    return False


def clinician_label(db: Session, user: User | None, module_key: str, department_id: int | None) -> str:
    """Name to show. Removed extra access becomes a clear unavailable label."""
    if module_key == "doctor":
        missing = "Doctor not available"
        prefix = "Dr. "
    else:
        missing = "Not available"
        prefix = ""
    if user is None or not clinician_available(db, user.id, module_key, department_id):
        return missing
    last = f" {user.last_name}" if user.last_name else ""
    return f"{prefix}{user.first_name}{last}".strip()


def view_department_ids(db: Session, user: User | None, module_key: str) -> list[int] | None:
    """Departments this person may see for the module.

    Primary job and an extra grant use the same rule: the selected department,
    otherwise every assigned department, otherwise the person's own department
    when that job is their primary role. None is only for modules that are not
    tied to a department.
    """
    if user is None:
        return []
    if module_key not in MODULE_DEPARTMENT_KIND:
        return None
    selected = active_department_id(db, user, module_key)
    if selected is not None:
        return [selected]
    assigned = assigned_department_ids(db, user, module_key)
    if assigned:
        return assigned
    if caller_role_name(user) == MODULE_ROLES.get(module_key) and user.department_id:
        return [user.department_id]
    return []


def active_department_id(db: Session, user: User, module_key: str) -> int | None:
    row = (
        db.query(UserModuleDepartment.department_id)
        .filter(
            UserModuleDepartment.user_id == user.id,
            UserModuleDepartment.tenant_id == user.tenant_id,
            UserModuleDepartment.module_key == module_key,
            UserModuleDepartment.is_selected.is_(True),
        )
        .order_by(UserModuleDepartment.id.asc())
        .first()
    )
    return row[0] if row else None


def granted_department_id(db: Session, user_id: int, module_key: str, primary_role: str) -> int | None:
    """Selected department for a primary job and for an extra grant."""
    from Models.user import User as UserModel

    user = db.query(UserModel).filter(UserModel.id == user_id).first()
    if user is None:
        return None
    selected = active_department_id(db, user, module_key)
    if selected is not None:
        return selected
    if caller_role_name(user) == primary_role and user.department_id:
        return user.department_id
    assigned = assigned_department_ids(db, user, module_key)
    if len(assigned) == 1:
        return assigned[0]
    return None


def module_write_allowed(db: Session, user: User, module_key: str) -> bool:
    """Primary job and an extra desk can both update records for that module."""
    return user_has_module(db, user, module_key)


def department_assignment_payload(db: Session, user: User) -> dict[str, list[dict]]:
    from Models.department import Department

    rows = (
        db.query(UserModuleDepartment, Department)
        .join(Department, Department.id == UserModuleDepartment.department_id)
        .filter(UserModuleDepartment.user_id == user.id, UserModuleDepartment.tenant_id == user.tenant_id)
        .order_by(UserModuleDepartment.module_key.asc(), UserModuleDepartment.id.asc())
        .all()
    )
    grouped: dict[str, list[dict]] = {}
    for assignment, department in rows:
        grouped.setdefault(assignment.module_key, []).append(
            {
                "id": department.id,
                "name": department.name,
                "code": department.code,
                "kind": department.kind or "doctor",
                "selected": bool(assignment.is_selected),
            }
        )
    return grouped


def assigned_department_ids(db: Session, user: User, module_key: str) -> list[int]:
    rows = (
        db.query(UserModuleDepartment.department_id)
        .filter(
            UserModuleDepartment.user_id == user.id,
            UserModuleDepartment.tenant_id == user.tenant_id,
            UserModuleDepartment.module_key == module_key,
        )
        .order_by(UserModuleDepartment.id.asc())
        .all()
    )
    return [row[0] for row in rows]


def user_ids_assigned_to_department(db: Session, module_key: str, department_id: int) -> list[int]:
    rows = (
        db.query(UserModuleDepartment.user_id)
        .filter(
            UserModuleDepartment.module_key == module_key,
            UserModuleDepartment.department_id == department_id,
        )
        .all()
    )
    return [row[0] for row in rows]


def access_payload(db: Session, user: User) -> dict:
    resolved = resolve_access(db, user)
    departments = active_departments(db, user.tenant_id) if user.tenant_id is not None else []
    return {
        "user_id": user.id,
        "primary_role": resolved["primary_role"],
        "primary_module": resolved["primary_module"],
        "grants": resolved["grants"],
        "allowed_modules": resolved["allowed_modules"],
        "department": _department_payload(user),
        "departments": departments,
        "department_assignments": department_assignment_payload(db, user),
        "active_departments": _active_department_map(db, user),
    }


def _active_department_map(db: Session, user: User) -> dict[str, dict | None]:
    grouped = department_assignment_payload(db, user)
    active: dict[str, dict | None] = {}
    for key, items in grouped.items():
        chosen = next((item for item in items if item.get("selected")), None)
        if chosen is None:
            active[key] = None
            continue
        mode = "edit" if module_write_allowed(db, user, key) else "view"
        active[key] = {**chosen, "mode": mode}
    return active


def revoke_user_grant(db: Session, user: User, module_key: str) -> list[str]:
    """Remove one extra desk. The primary role cannot be removed this way."""
    key = (module_key or "").strip().lower()
    if key not in MODULE_ROLES:
        raise HTTPException(status_code=422, detail=f"Unknown module '{module_key}'")
    if key == module_for_role(caller_role_name(user)):
        raise HTTPException(status_code=400, detail="The primary role cannot be removed")
    current = [
        row[0]
        for row in db.query(UserModuleGrant.module_key)
        .filter(UserModuleGrant.user_id == user.id, UserModuleGrant.module_key == key)
        .all()
    ]
    if not current:
        raise HTTPException(status_code=404, detail="That module is not granted")
    db.query(UserModuleDepartment).filter(
        UserModuleDepartment.user_id == user.id,
        UserModuleDepartment.module_key == key,
    ).delete(synchronize_session=False)
    return replace_user_grants(
        db,
        user,
        [
            row[0]
            for row in db.query(UserModuleGrant.module_key)
            .filter(UserModuleGrant.user_id == user.id, UserModuleGrant.module_key != key)
            .order_by(UserModuleGrant.id.asc())
            .all()
        ],
    )


def sync_grants_for_role(db: Session, user: User) -> None:
    """Drop extra desks that no longer make sense after the job title changes."""
    role_name = caller_role_name(user)
    query = db.query(UserModuleGrant).filter(UserModuleGrant.user_id == user.id)
    if role_name not in set(MODULE_ROLES.values()):
        query.delete(synchronize_session=False)
    else:
        primary = module_for_role(role_name)
        query.filter(UserModuleGrant.module_key == primary).delete(synchronize_session=False)
    held = {
        row.module_key
        for row in db.query(UserModuleGrant).filter(UserModuleGrant.user_id == user.id).all()
    }
    primary = module_for_role(role_name)
    if primary:
        held.add(primary)
    stale = db.query(UserModuleDepartment).filter(UserModuleDepartment.user_id == user.id)
    if held:
        stale = stale.filter(UserModuleDepartment.module_key.notin_(held))
    stale.delete(synchronize_session=False)
    db.flush()
    _drop_cache(user.tenant_id, user.id)


def assert_role_or_module(db: Session, user: User, role_name: str, module_key: str, detail: str) -> None:
    """Allow the primary job title or a granted desk for that module."""
    if caller_role_name(user) == role_name or user_has_module(db, user, module_key):
        return
    raise HTTPException(status_code=403, detail=detail)
