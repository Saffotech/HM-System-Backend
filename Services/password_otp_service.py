"""Forgot-password codes. The same response is used whether or not the email exists."""
import hashlib
import hmac
import secrets
import threading
import time
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from Models.password_reset_token import PasswordResetToken
from Models.user import User
from hash import hash_password, verify_password

OTP_MINUTES = 10
GRANT_MINUTES = 10
SEND_WINDOW_MINUTES = 15
MAX_SENDS = 3
MAX_ATTEMPTS = 5
GENERIC_CODE_ERROR = "The code is invalid or has expired."
RATE_LIMIT_ERROR = "Please wait a few minutes before trying again."

_send_lock = threading.Lock()
_send_hits: dict[str, list[float]] = {}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _aware(value: datetime | None) -> datetime | None:
    if value is not None and value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _active_user(db: Session, email: str) -> User | None:
    normalized = (email or "").strip().lower()
    if not normalized or "@" not in normalized:
        return None
    user = (
        db.query(User)
        .execution_options(include_all_tenants=True)
        .filter(func.lower(User.email) == normalized, User.deleted_at.is_(None))
        .first()
    )
    if user is None or not user.is_active:
        return None
    return user


def _too_many(key: str, limit: int) -> bool:
    cutoff = time.monotonic() - SEND_WINDOW_MINUTES * 60
    with _send_lock:
        recent = [stamp for stamp in _send_hits.get(key, []) if stamp >= cutoff]
        if len(recent) >= limit:
            _send_hits[key] = recent
            return True
        recent.append(time.monotonic())
        _send_hits[key] = recent
        return False


def _db_send_count(db: Session, user_id: int, now: datetime) -> int:
    window_start = now - timedelta(minutes=SEND_WINDOW_MINUTES)
    return (
        db.query(PasswordResetToken)
        .filter(
            PasswordResetToken.user_id == user_id,
            PasswordResetToken.purpose == "otp",
            PasswordResetToken.created_at >= window_start,
        )
        .count()
    )


def request_password_otp(db: Session, email: str) -> None:
    """Queue a code, or do nothing. Callers always return the same message."""
    normalized = (email or "").strip().lower()
    if _too_many(f"send:{normalized}", MAX_SENDS):
        return
    user = _active_user(db, normalized)
    if user is None:
        return
    now = _now()
    if _db_send_count(db, user.id, now) >= MAX_SENDS:
        return
    otp = f"{secrets.randbelow(1_000_000):06d}"
    db.query(PasswordResetToken).filter(
        PasswordResetToken.user_id == user.id,
        PasswordResetToken.purpose == "otp",
        PasswordResetToken.used_at.is_(None),
    ).update({PasswordResetToken.used_at: now}, synchronize_session=False)
    db.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=_digest(otp),
            purpose="otp",
            attempt_count=0,
            expires_at=now + timedelta(minutes=OTP_MINUTES),
            created_at=now,
        )
    )
    db.flush()
    from Services.hospital_admin_email_service import queue_password_otp_email

    queue_password_otp_email(db, user, otp, OTP_MINUTES)


def verify_password_otp(db: Session, email: str, otp: str) -> str:
    code = (otp or "").strip()
    normalized = (email or "").strip().lower()
    if _too_many(f"verify:{normalized}", MAX_ATTEMPTS + 3):
        raise HTTPException(status_code=429, detail=RATE_LIMIT_ERROR)
    user = _active_user(db, email)
    now = _now()
    if user is None or not code.isdigit() or len(code) != 6:
        raise HTTPException(status_code=400, detail=GENERIC_CODE_ERROR)
    token = (
        db.query(PasswordResetToken)
        .filter(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.purpose == "otp",
            PasswordResetToken.used_at.is_(None),
        )
        .order_by(PasswordResetToken.id.desc())
        .first()
    )
    expires_at = _aware(token.expires_at) if token is not None else None
    if token is None or expires_at is None or expires_at <= now:
        raise HTTPException(status_code=400, detail=GENERIC_CODE_ERROR)
    if not hmac.compare_digest(token.token_hash, _digest(code)):
        token.attempt_count = int(token.attempt_count or 0) + 1
        if token.attempt_count >= MAX_ATTEMPTS:
            token.used_at = now
        db.commit()
        raise HTTPException(status_code=400, detail=GENERIC_CODE_ERROR)
    token.used_at = now
    raw = secrets.token_urlsafe(32)
    db.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=_digest(raw),
            purpose="grant",
            attempt_count=0,
            expires_at=now + timedelta(minutes=GRANT_MINUTES),
            created_at=now,
        )
    )
    db.commit()
    return raw


def confirm_password_otp(db: Session, verification_token: str, password: str, confirm_password: str) -> None:
    if password != confirm_password:
        raise HTTPException(status_code=422, detail="Passwords do not match.")
    digest = _digest(verification_token or "")
    now = _now()
    token = (
        db.query(PasswordResetToken)
        .filter(
            PasswordResetToken.token_hash == digest,
            PasswordResetToken.purpose == "grant",
        )
        .first()
    )
    expires_at = _aware(token.expires_at) if token is not None else None
    if token is None or token.used_at is not None or expires_at is None or expires_at <= now:
        raise HTTPException(status_code=400, detail=GENERIC_CODE_ERROR)
    user = (
        db.query(User)
        .execution_options(include_all_tenants=True)
        .filter(User.id == token.user_id, User.deleted_at.is_(None))
        .first()
    )
    if user is None or not user.is_active:
        raise HTTPException(status_code=400, detail=GENERIC_CODE_ERROR)
    email = (user.email or "").strip().lower()
    if email and password.strip().lower() == email:
        raise HTTPException(status_code=422, detail="New password cannot be your email address.")
    if verify_password(password, user.password):
        raise HTTPException(status_code=422, detail="Choose a different password.")
    user.password = hash_password(password)
    user.token_version = int(user.token_version or 0) + 1
    token.used_at = now
    from Services.hospital_admin_email_service import dispatch_admin_emails, queue_password_changed_email

    queue_password_changed_email(db, user)
    db.commit()
    dispatch_admin_emails(db)
