from fastapi import APIRouter, Depends, HTTPException, Request, status
from jose import JWTError
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload
from database import get_db
from Models.user import User
from Models.role import Role
from Schemas.schemas import (
    ChangePasswordRequest,
    ForgotPasswordConfirmRequest,
    ForgotPasswordRequest,
    ForgotPasswordVerifyRequest,
    PatientSelfRegister,
    RefreshTokenRequest,
    UserCreate,
    UserLogin,
)
from hash import verify_password
from jwt_token import (
    create_access_token,
    create_refresh_token,
    decode_access_token,
    decode_refresh_token,
)
from dependencies import (
    PLATFORM_ROLES,
    PermissionChecker,
    get_current_user,
    oauth2_scheme,
    require_token_version,
)
import uuid
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from Services.audit_helpers import client_ip, user_agent
from Services import audit_service, auth_service

router = APIRouter(prefix="/auth", tags=["Auth"])


def _permissions_for_user(user: User, db: Session) -> list[str]:
    from Services.module_access_service import resolve_access

    return list(resolve_access(db, user)["permissions"])


def _module_access_payload(user: User, db: Session) -> dict:
    from Services.module_access_service import access_payload

    access = access_payload(db, user)
    return {
        "primary_role": access["primary_role"],
        "primary_module": access["primary_module"],
        "grants": access["grants"],
        "allowed_modules": access["allowed_modules"],
    }

def _hospital_blocked(user: User) -> bool:
    role_name = user.role_obj.name if user.role_obj else ""
    if user.tenant_id is None:
        return role_name not in PLATFORM_ROLES
    return user.tenant is None or not user.tenant.is_active


def _hospital_payload(user: User) -> dict | None:
    if user.tenant is None:
        return None
    return {
        "id": user.tenant.id,
        "name": user.tenant.name,
        "code": user.tenant.code,
    }

def _rotate_refresh_nonce(db: Session, user: User, presented: str | None) -> str:
    """Accept the current refresh id once, then replace it.

    A second use of the id that was just rotated is rejected. Reuse after the
    short overlap window also invalidates the session.
    """
    presented = presented if isinstance(presented, str) and presented else None
    current = user.refresh_nonce
    now = datetime.now(timezone.utc)
    if presented is None or not current or presented != current:
        previous = user.refresh_previous_nonce
        rotated = user.refresh_rotated_at
        if rotated is not None and rotated.tzinfo is None:
            rotated = rotated.replace(tzinfo=timezone.utc)
        recent = (
            presented
            and previous
            and presented == previous
            and rotated is not None
            and (now - rotated).total_seconds() <= 10
        )
        if not recent and presented and current and presented != current:
            user.token_version = int(user.token_version or 0) + 1
            user.refresh_nonce = None
            user.refresh_previous_nonce = None
            db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )
    new_jti = uuid.uuid4().hex
    updated = (
        db.query(User)
        .filter(User.id == user.id, User.refresh_nonce == presented)
        .update(
            {
                User.refresh_previous_nonce: presented,
                User.refresh_nonce: new_jti,
                User.refresh_rotated_at: now,
            },
            synchronize_session=False,
        )
    )
    if updated != 1:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )
    db.commit()
    db.refresh(user)
    return new_jti


def _issue_token_pair(user: User, db: Session, session_exp: int, jti: str | None = None) -> dict:
    permissions = _permissions_for_user(user, db)
    if jti is None:
        jti = uuid.uuid4().hex
        user.refresh_previous_nonce = user.refresh_nonce
        user.refresh_nonce = jti
        user.refresh_rotated_at = datetime.now(timezone.utc)
        db.commit()
    access_token = create_access_token(
        {
            "sub": str(user.id),
            "role": user.role_obj.name if user.role_obj else "",
            "role_id": user.role_id,
            "permissions": permissions,
            "tenant_id": user.tenant_id,
            "hospital": _hospital_payload(user),
            "tv": int(user.token_version or 0),
        },
        session_exp,
    )
    refresh_token = create_refresh_token(user.id, int(user.token_version or 0), jti, session_exp)
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "role": user.role_obj.name if user.role_obj else "",
        "permissions": permissions,
        "first_name": user.first_name,
        "user_id": user.id,
        "tenant_id": user.tenant_id,
        "hospital": _hospital_payload(user),
        **_module_access_payload(user, db),
    }


@router.post("/register", status_code=201)
def register(
    data: UserCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _: bool = Depends(PermissionChecker("users:create")),
):
    return auth_service.register_staff(db, data, current_user)


@router.post("/patient/register", status_code=201)
def register_patient(data: PatientSelfRegister, db: Session = Depends(get_db)):
    return auth_service.register_patient_account(db, data)


@router.post("/forgot-password")
def forgot_password(data: ForgotPasswordRequest, db: Session = Depends(get_db)):
    from Services.hospital_admin_email_service import dispatch_admin_emails
    from Services.password_otp_service import request_password_otp

    request_password_otp(db, str(data.email))
    db.commit()
    dispatch_admin_emails(db)
    return {"message": "If an account exists for that email, a code is on its way."}


@router.post("/forgot-password/verify")
def verify_forgot_password(data: ForgotPasswordVerifyRequest, db: Session = Depends(get_db)):
    from Services.password_otp_service import verify_password_otp

    token = verify_password_otp(db, str(data.email), data.otp)
    return {"verification_token": token}


@router.post("/forgot-password/confirm")
def confirm_forgot_password(data: ForgotPasswordConfirmRequest, db: Session = Depends(get_db)):
    from Services.password_otp_service import confirm_password_otp

    confirm_password_otp(db, data.verification_token, data.password, data.confirm_password)
    return {"message": "Password updated. Sign in with the new password."}


@router.post("/change-password")
def change_password(
    data: ChangePasswordRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Any signed-in role replaces their own password. The current token stops working."""
    return auth_service.change_password(db, current_user, data)


@router.post("/login")
def login(
    request: Request,
    data: UserLogin,
    db: Session = Depends(get_db),
):
    email = (data.email or "").strip().lower()
    user = (
        db.query(User)
        .options(
            joinedload(User.role_obj).joinedload(Role.permissions),
            joinedload(User.tenant),
        )
        .filter(func.lower(User.email) == email)
        .first()
    )

    if not user or not verify_password(data.password, user.password):
        audit_service.log_event(
            db,
            actor=None,
            action="auth.login_failed",
            resource_type="user",
            summary=f"Failed login attempt for {data.email}",
            details={"email": data.email},
            ip_address=client_ip(request),
            user_agent=user_agent(request),
        )
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if user.deleted_at is not None:
        audit_service.log_event(
            db,
            actor=None,
            action="auth.login_failed",
            resource_type="user",
            summary=f"Failed login attempt for deleted user {data.email}",
            details={"email": data.email},
            ip_address=client_ip(request),
            user_agent=user_agent(request),
        )
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if not user.is_active:
        audit_service.log_event(
            db,
            actor=user,
            action="auth.login_failed",
            resource_type="user",
            resource_id=user.id,
            summary=f"Failed login attempt for deactivated user {user.email}",
            details={"email": user.email, "role": user.role_obj.name if user.role_obj else ""},
            ip_address=client_ip(request),
            user_agent=user_agent(request),
        )
        raise HTTPException(status_code=403, detail="Account is deactivated")

    if _hospital_blocked(user):
        detail = (
            "Hospital is inactive"
            if user.tenant_id is not None
            else "This account is not linked to a hospital"
        )
        raise HTTPException(status_code=403, detail=detail)
    user.last_login = datetime.now(ZoneInfo("Asia/Kolkata"))
    user.login_count = (user.login_count or 0) + 1
    user.token_version = int(user.token_version or 0) + 1
    db.commit()

    role_name = user.role_obj.name if user.role_obj else ""
    audit_service.log_event(
        db,
        actor=user,
        action="auth.login",
        resource_type="user",
        resource_id=user.id,
        summary=f"{role_name or 'user'} logged in ({user.email})",
        details={"email": user.email, "role": role_name},
        ip_address=client_ip(request),
        user_agent=user_agent(request),
    )

    from config import settings

    session_exp = int(
        (datetime.now(timezone.utc) + timedelta(minutes=settings.SESSION_ABSOLUTE_EXPIRE_MINUTES)).timestamp()
    )
    tokens = _issue_token_pair(user, db, session_exp)
    from Services.patient_portal_service import care_status_for_user

    care_status = care_status_for_user(db, user)
    if care_status is not None:
        tokens["care_status"] = care_status
    return tokens


@router.post("/logout")
def logout(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    token: str = Depends(oauth2_scheme),
):
    try:
        claimed = require_token_version(decode_access_token(token))
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Advance the version only when this token is still the current session.
    # A delayed logout from an older login then updates zero rows.
    db.query(User).filter(
        User.id == current_user.id,
        User.token_version == claimed,
    ).update(
        {User.token_version: claimed + 1},
        synchronize_session=False,
    )
    db.expire(current_user)
    db.commit()

    audit_service.log_event(
        db,
        actor=current_user,
        action="auth.logout",
        resource_type="user",
        resource_id=current_user.id,
        summary=f"User logged out ({current_user.email})",
        details={"email": current_user.email},
        ip_address=client_ip(request),
        user_agent=user_agent(request),
    )
    return {"message": "Logged out successfully"}


@router.post("/refresh")
def refresh_tokens(data: RefreshTokenRequest, db: Session = Depends(get_db)):
    try:
        payload = decode_refresh_token(data.refresh_token)
        user_id = payload.get("sub")
        if user_id is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired refresh token",
            )
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )

    user = (
        db.query(User)
        .options(
            joinedload(User.role_obj).joinedload(Role.permissions),
            joinedload(User.tenant),
        )
        .filter(User.id == int(user_id), User.deleted_at.is_(None))
        .first()
    )
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated",
        )
    try:
        claimed = require_token_version(payload)
    except HTTPException:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )
    if claimed != int(user.token_version or 0):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )

    if _hospital_blocked(user):
        detail = (
            "Hospital is inactive"
            if user.tenant_id is not None
            else "This account is not linked to a hospital"
        )
        raise HTTPException(status_code=403, detail=detail)

    jti = _rotate_refresh_nonce(db, user, payload.get("jti"))
    tokens = _issue_token_pair(user, db, payload["session_exp"], jti)
    return {
        "access_token": tokens["access_token"],
        "refresh_token": tokens["refresh_token"],
        "token_type": tokens["token_type"],
        "permissions": tokens["permissions"],
    }


@router.get("/me")
def get_me(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    from Services.auth_profile_image import profile_image_url_for_user

    user = (
        db.query(User)
        .options(
            joinedload(User.role_obj).joinedload(Role.permissions),
            joinedload(User.doctor_profile),
            joinedload(User.nurse_profile),
            joinedload(User.receptionist_profile),
            joinedload(User.lab_technician_profile),
            joinedload(User.opd_billing_profile),
            joinedload(User.pharmacist_profile),
            joinedload(User.admin_profile),
            joinedload(User.manager_profile),
            joinedload(User.tenant),
        )
        .filter(User.id == current_user.id)
        .first()
    )
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    from Services.patient_portal_service import care_status_for_user

    care_status = care_status_for_user(db, user)
    payload = {
        "user_id": user.id,
        "email": user.email,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "role": user.role_obj.name if user.role_obj else None,
        "role_id": user.role_id,
        "is_active": user.is_active,
        "created_at": str(user.created_at),
        "profile_image_url": profile_image_url_for_user(user),
        "permissions": _permissions_for_user(user, db),
        "tenant_id": user.tenant_id,
        "hospital": _hospital_payload(user),
        **_module_access_payload(user, db),
    }
    if care_status is not None:
        payload["care_status"] = care_status
    return payload
