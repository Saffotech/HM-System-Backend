from fastapi import Depends, HTTPException, status
from jose import JWTError
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session, joinedload
from database import get_db
from Models.user import User
from Models.role import Role
from jwt_token import decode_access_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")

MODULE_PATH_PREFIXES = (
    ("/pharmacy", "pharmacy"),
    ("/lab-catalog", "lab"),
    ("/lab-tests", "doctor"),
    ("/lab", "lab"),
    ("/doctor", "doctor"),
    ("/appointments", "doctor"),
    ("/prescriptions", "doctor"),
    ("/consultations", "doctor"),
    ("/queue", "doctor"),
    ("/opd", "opd"),
    ("/ipd", "ipd"),
    ("/nurse", "nurse"),
    ("/receptionist", "reception"),
)


def module_for_path(path: str) -> str | None:
    """Module required by a staff API path. Public and platform paths return None."""
    path = (path or "").split("?", 1)[0]
    if not path.startswith("/"):
        path = "/" + path
    for prefix, module_key in MODULE_PATH_PREFIXES:
        if path == prefix or path.startswith(prefix + "/"):
            return module_key
    return None


def module_denied_detail(db: Session, authorization: str | None, path: str) -> str | None:
    """None when this request does not need a module, or the caller has it."""
    module_key = module_for_path(path)
    if module_key is None:
        return None
    if not authorization or not authorization.lower().startswith("bearer "):
        return None
    token = authorization.split(" ", 1)[1].strip()
    if not token:
        return None
    try:
        payload = decode_access_token(token)
        user_id = payload.get("sub")
        if user_id is None:
            return None
    except JWTError:
        return None
    user = (
        db.query(User)
        .options(joinedload(User.role_obj).joinedload(Role.permissions), joinedload(User.tenant))
        .filter(User.id == int(user_id))
        .first()
    )
    if user is None or not user.is_active:
        return None
    from Services.module_access_service import user_has_module

    db.info["tenant_id"] = user.tenant_id
    if user_has_module(db, user, module_key):
        return None
    # Bed inventory is hospital setup (Admin → Settings → OPD), not the OPD desk.
    # Admin and manager have no desk module, so /opd/beds was rejected before save.
    role_name = user.role_obj.name if user.role_obj else ""
    bed_path = path.split("?", 1)[0].rstrip("/")
    if role_name in {"admin", "manager"} and (
        bed_path == "/opd/beds" or bed_path.startswith("/opd/beds/")
    ):
        return None
    # IPD admit reads payment settings and searches registered patients through
    # these two OPD reads. The rest of /opd stays OPD-only.
    if (
        module_key == "opd"
        and path.rstrip("/") in {"/opd/settings", "/opd/patients"}
        and user_has_module(db, user, "ipd")
    ):
        return None
    return f"Module access denied: {module_key}"

PLATFORM_ROLES = frozenset({"platform_admin", "crm", "accountant", "legal_finance"})


def _role_name(user: User) -> str:
    return user.role_obj.name if user.role_obj else ""


def require_token_version(payload: dict) -> int:
    """Return the token's tv claim. Missing or non-integer claims are rejected."""
    raw = payload.get("tv")
    if type(raw) is not int:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return raw


def _reject_if_token_stale(user: User, payload: dict) -> None:
    claimed = require_token_version(payload)
    current = int(user.token_version or 0)
    if claimed != current:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )


def _bind_hospital_session(db: Session, user: User) -> None:
    if user.tenant_id is None and _role_name(user) not in PLATFORM_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account is not linked to a hospital",
        )
    if user.tenant_id is not None and (user.tenant is None or not user.tenant.is_active):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Hospital is inactive",
        )
    db.info["tenant_id"] = user.tenant_id
    db.info["platform_user"] = _role_name(user) in PLATFORM_ROLES


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db)

) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"}
    )
    try:
        payload      = decode_access_token(token)
        user_id: str = payload.get("sub")
        if user_id is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    # load user WITH role relationship
    user = db.query(User).filter(User.id == int(user_id)).first()
    if not user:
        raise credentials_exception
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated"
        )
    _reject_if_token_stale(user, payload)
    _bind_hospital_session(db, user)
    return user


def _permissions_for_user(user: User, db: Session | None = None) -> list[str]:
    if db is not None:
        from Services.module_access_service import resolve_access

        return list(resolve_access(db, user)["permissions"])
    if not user.role_obj:
        return []
    return [p.name for p in (user.role_obj.permissions or [])]


class ViewOnlyGuard:
    """Block writes when Doctor or Lab is an extra desk, not the person's job."""

    def __init__(self, module_key: str):
        self.module_key = module_key

    def __call__(self, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> User:
        from Services.module_access_service import module_write_allowed

        if not module_write_allowed(db, user, self.module_key):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This module is view-only",
            )
        return user


class RequireModule:
    """Allow the call when the primary role or an extra grant includes this desk."""

    def __init__(self, module_key: str):
        self.module_key = module_key

    def __call__(self, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> User:
        from Services.module_access_service import user_has_module

        if not user_has_module(db, user, self.module_key):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Module access denied: {self.module_key}",
            )
        return user


# Checks permission against live role permissions (DB), with JWT as fallback.
# Live DB check means seed/role updates apply without waiting for token re-issue.
class PermissionChecker:
    def __init__(self, required_permission: str, *also_allowed: str):
        self.required_permissions = (required_permission, *also_allowed)

    def __call__(
        self,
        token: str = Depends(oauth2_scheme),
        db: Session = Depends(get_db),
    ) -> bool:
        try:
            payload = decode_access_token(token)
            user_id = payload.get("sub")
            if user_id is None:
                raise HTTPException(status_code=401, detail="Invalid token")

            user = (
                db.query(User)
                .options(
                    joinedload(User.role_obj).joinedload(Role.permissions),
                    joinedload(User.tenant),
                )
                .filter(User.id == int(user_id))
                .first()
            )

            if not user:
                raise HTTPException(status_code=401, detail="Invalid token")
            if not user.is_active:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Account is deactivated",
                )
            _reject_if_token_stale(user, payload)
            _bind_hospital_session(db, user)

            live_permissions = set(_permissions_for_user(user, db))
            token_permissions = set(payload.get("permissions") or [])
            if user.role_obj is not None:
                permissions = live_permissions
            else:
                permissions = token_permissions

            if not any(name in permissions for name in self.required_permissions):
                needed = " or ".join(self.required_permissions)
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Permission denied: {needed} required",
                )
            return True
        except JWTError:
            raise HTTPException(status_code=401, detail="Invalid token")
