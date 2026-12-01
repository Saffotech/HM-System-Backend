"""Outbound mail for the hospital owner and hospital admin.

Failures here never roll back registration, invoicing, or payment.
Jobs are remembered on the current session and sent only after that
session has committed.
"""
import hashlib
import logging
import secrets
import threading
from datetime import datetime, timedelta, timezone

from sqlalchemy import func
from sqlalchemy.orm import Session

from Email.Services.email_job_service import queue_job
from Email.Services.payload_crypto import PayloadCryptoError
from Models.password_reset_token import PasswordResetToken
from Models.role import Role
from Models.subscription_invoice import SubscriptionInvoice
from Models.tenant import Tenant
from Models.user import User
from config import settings

logger = logging.getLogger(__name__)

ADMIN_EMAIL_JOB_TYPES = frozenset(
    {
        "hospital_account_activation",
        "subscription_invoice",
        "subscription_receipt",
        "subscription_renewed",
        "subscription_expiring",
        "subscription_expired",
        "hospital_admin_password_reset",
        "password_reset",
    }
)
REMINDER_DAYS = 7
RESET_MINUTES = 30
_SESSION_KEY = "admin_email_job_ids"


def dispatch_admin_emails(db: Session) -> None:
    job_ids = list(db.info.pop(_SESSION_KEY, []))
    if not job_ids:
        return
    from Email.Services.email_task_service import process_email_job

    for job_id in job_ids:
        threading.Thread(
            target=process_email_job,
            args=(job_id,),
            name=f"admin-email-{job_id}",
            daemon=True,
        ).start()


def queue_patient_registration_email(db: Session, patient, *, email: str, initial_password: str) -> None:
    """Queue the welcome email inside a savepoint so a mail failure does not undo registration."""
    tenant = db.query(Tenant).filter(Tenant.id == patient.tenant_id).first()
    hospital_name = tenant.name if tenant is not None else "your hospital"
    registered = patient.created_at
    registration_date = registered.date().isoformat() if registered is not None else ""
    patient_name = " ".join(part for part in (patient.first_name, patient.last_name) if part).strip() or email
    user = (
        db.query(User)
        .execution_options(include_all_tenants=True)
        .filter(func.lower(User.email) == email.strip().lower())
        .first()
    )
    context = {
        "tenant_id": patient.tenant_id,
        "patient_id": patient.id,
        "user_id": user.id if user is not None else None,
        "hospital_name": hospital_name,
        "patient_name": patient_name,
        "patient_uid": patient.patient_uid,
        "patient_email": email.strip().lower(),
        "initial_password": initial_password,
        "registration_source": patient.registration_source or "",
        "registration_date": registration_date,
        "login_url": _frontend("/patient-login"),
    }
    try:
        with db.begin_nested():
            job = queue_job(
                db,
                job_type="patient_registration",
                recipient_email=context["patient_email"],
                recipient_name=patient_name,
                subject=f"Welcome to {hospital_name} – Patient Registration Successful",
                template_name="patient_registered.html",
                template_context=context,
                idempotency_key=f"patient_registration:{patient.id}"[:120],
            )
            db.info.setdefault(_SESSION_KEY, []).append(job.id)
    except PayloadCryptoError:
        logger.warning("Patient registration email was not queued because mail encryption is not configured")
    except Exception:
        logger.exception("Patient registration email was not queued")


def patient_registration_still_allowed(db: Session, context: dict, recipient_email: str) -> str | None:
    """Stop a retry after the patient changes the password or the account is no longer the one we queued."""
    from hash import verify_password

    user_id = context.get("user_id")
    user = db.query(User).filter(User.id == user_id).first() if user_id else None
    if user is None or not user.is_active or user.deleted_at is not None:
        return "Patient account is no longer active"
    if user.tenant_id != context.get("tenant_id"):
        return "Patient account hospital does not match"
    if (user.email or "").strip().lower() != (recipient_email or "").strip().lower():
        return "Patient email no longer matches this message"
    password = context.get("initial_password") or ""
    if not password or not verify_password(password, user.password):
        return "Initial password is no longer valid"
    return None


def queue_account_activation(db: Session, tenant: Tenant, admin: User) -> None:
    _queue(
        db,
        job_type="hospital_account_activation",
        email=admin.email,
        name=_person(admin),
        subject=f"SaffoCare — {tenant.name} is active",
        template_name="hospital_account_activation.html",
        context={
            "admin_name": _person(admin),
            "admin_email": admin.email,
            "hospital_name": tenant.name,
            "hospital_code": tenant.code,
            "plan": tenant.plan,
            "billing_cycle": tenant.billing_cycle,
            "login_url": _frontend("/"),
        },
        idempotency_key=f"hospital_activation:{tenant.id}:{admin.id}",
    )


def queue_invoice(db: Session, invoice: SubscriptionInvoice) -> None:
    tenant = _tenant(db, invoice)
    if tenant is None:
        return
    context = {
        "hospital_name": tenant.name,
        "invoice_number": invoice.number,
        "plan": invoice.plan,
        "billing_cycle": invoice.billing_cycle,
        "amount": _money(invoice.amount),
        "invoice_date": invoice.invoice_date.isoformat(),
        "due_date": invoice.due_date.isoformat(),
    }
    for email, name in _billing_recipients(db, tenant):
        _queue(
            db,
            job_type="subscription_invoice",
            email=email,
            name=name,
            subject=f"SaffoCare invoice {invoice.number}",
            template_name="subscription_invoice.html",
            context={**context, "recipient_name": name},
            idempotency_key=f"subscription_invoice:{invoice.id}:{email}",
        )


def queue_payment_emails(db: Session, invoice: SubscriptionInvoice) -> None:
    tenant = _tenant(db, invoice)
    if tenant is None:
        return
    receipt = {
        "hospital_name": tenant.name,
        "invoice_number": invoice.number,
        "amount": _money(invoice.payment_amount if invoice.payment_amount is not None else invoice.amount),
        "paid_at": invoice.paid_at.isoformat() if invoice.paid_at else "",
        "method": invoice.method or "",
        "reference": invoice.reference or "",
    }
    renewed = {
        "hospital_name": tenant.name,
        "plan": invoice.plan,
        "billing_cycle": invoice.billing_cycle,
        "renews_on": tenant.subscription_renews_on.isoformat() if tenant.subscription_renews_on else "",
    }
    first_period = tenant.subscription_started_on == invoice.invoice_date
    for email, name in _billing_recipients(db, tenant):
        _queue(
            db,
            job_type="subscription_receipt",
            email=email,
            name=name,
            subject=f"SaffoCare payment receipt {invoice.number}",
            template_name="subscription_receipt.html",
            context={**receipt, "recipient_name": name},
            idempotency_key=f"subscription_receipt:{invoice.id}:{email}",
        )
        if not first_period:
            _queue(
                db,
                job_type="subscription_renewed",
                email=email,
                name=name,
                subject=f"SaffoCare subscription renewed for {tenant.name}",
                template_name="subscription_renewed.html",
                context={**renewed, "recipient_name": name},
                idempotency_key=f"subscription_renewed:{invoice.id}:{email}",
            )


def queue_subscription_lifecycle_emails(db: Session) -> None:
    """One reminder in the week before renewal, and one notice per overdue invoice."""
    from zoneinfo import ZoneInfo

    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    horizon = today + timedelta(days=REMINDER_DAYS)
    tenants = (
        db.query(Tenant)
        .filter(
            Tenant.is_active.is_(True),
            Tenant.subscription_status.in_(("Active", "Trial")),
            Tenant.subscription_renews_on > today,
            Tenant.subscription_renews_on <= horizon,
        )
        .all()
    )
    for tenant in tenants:
        context = {
            "hospital_name": tenant.name,
            "plan": tenant.plan,
            "billing_cycle": tenant.billing_cycle,
            "renews_on": tenant.subscription_renews_on.isoformat(),
        }
        for email, name in _billing_recipients(db, tenant):
            _queue(
                db,
                job_type="subscription_expiring",
                email=email,
                name=name,
                subject=f"SaffoCare subscription renews on {tenant.subscription_renews_on.isoformat()}",
                template_name="subscription_expiring.html",
                context={**context, "recipient_name": name},
                idempotency_key=f"subscription_expiring:{tenant.id}:{tenant.subscription_renews_on.isoformat()}:{email}",
            )

    overdue = (
        db.query(SubscriptionInvoice)
        .filter(
            SubscriptionInvoice.status == "Pending",
            SubscriptionInvoice.due_date < today,
        )
        .all()
    )
    for invoice in overdue:
        tenant = _tenant(db, invoice)
        if tenant is None:
            continue
        context = {
            "hospital_name": tenant.name,
            "invoice_number": invoice.number,
            "due_date": invoice.due_date.isoformat(),
            "amount": _money(invoice.amount),
            "plan": invoice.plan,
            "billing_cycle": invoice.billing_cycle,
        }
        for email, name in _billing_recipients(db, tenant):
            _queue(
                db,
                job_type="subscription_expired",
                email=email,
                name=name,
                subject=f"SaffoCare invoice {invoice.number} is unpaid",
                template_name="subscription_expired.html",
                context={**context, "recipient_name": name},
                idempotency_key=f"subscription_expired:{invoice.id}:{email}",
            )


def complete_admin_password_reset(db: Session, raw_token: str, password: str) -> None:
    from fastapi import HTTPException

    from hash import hash_password

    digest = hashlib.sha256((raw_token or "").encode("utf-8")).hexdigest()
    now = datetime.now(timezone.utc)
    token = (
        db.query(PasswordResetToken)
        .filter(PasswordResetToken.token_hash == digest)
        .first()
    )
    expires_at = token.expires_at if token is not None else None
    if expires_at is not None and expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if token is None or token.used_at is not None or expires_at is None or expires_at <= now:
        raise HTTPException(status_code=400, detail="This reset link is invalid or has expired.")
    user = (
        db.query(User)
        .execution_options(include_all_tenants=True)
        .filter(User.id == token.user_id, User.deleted_at.is_(None))
        .first()
    )
    if user is None or not user.is_active:
        raise HTTPException(status_code=400, detail="This reset link is invalid or has expired.")
    user.password = hash_password(password)
    user.token_version = int(user.token_version or 0) + 1
    token.used_at = now
    db.commit()


def request_admin_password_reset(db: Session, email: str) -> None:
    """Queue a reset for any active account. Callers always use the same response."""
    normalized = (email or "").strip().lower()
    if not normalized or "@" not in normalized:
        return
    user = (
        db.query(User)
        .execution_options(include_all_tenants=True)
        .filter(func.lower(User.email) == normalized, User.deleted_at.is_(None))
        .first()
    )
    if user is None or not user.is_active:
        return
    raw = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    db.query(PasswordResetToken).filter(
        PasswordResetToken.user_id == user.id,
        PasswordResetToken.used_at.is_(None),
    ).update({PasswordResetToken.used_at: now}, synchronize_session=False)
    expires = now + timedelta(minutes=RESET_MINUTES)
    db.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=hashlib.sha256(raw.encode("utf-8")).hexdigest(),
            expires_at=expires,
            created_at=now,
        )
    )
    db.flush()
    _queue(
        db,
        job_type="password_reset",
        email=user.email,
        name=_person(user),
        subject="SaffoCare password reset",
        template_name="password_reset.html",
        context={
            "recipient_name": _person(user),
            "admin_email": user.email,
            "reset_url": _frontend(f"/reset-password?token={raw}"),
            "expires_at": expires.isoformat(),
        },
        idempotency_key=f"password_reset:{user.id}:{int(now.timestamp())}",
    )


def _queue(db, *, job_type, email, name, subject, template_name, context, idempotency_key) -> None:
    address = (email or "").strip().lower()
    if not address or "@" not in address:
        return
    try:
        job = queue_job(
            db,
            job_type=job_type,
            recipient_email=address,
            recipient_name=name,
            subject=subject,
            template_name=template_name,
            template_context={**context, "text_body": subject},
            idempotency_key=idempotency_key[:120],
        )
    except PayloadCryptoError:
        logger.warning("Hospital admin email %s was not queued because mail encryption is not configured", job_type)
        return
    except Exception:
        logger.exception("Hospital admin email %s was not queued", job_type)
        return
    db.info.setdefault(_SESSION_KEY, []).append(job.id)


def _billing_recipients(db: Session, tenant: Tenant) -> list[tuple[str, str]]:
    people: list[tuple[str, str]] = []
    seen: set[str] = set()
    admin = _admin_user(db, tenant.id)
    if admin is not None and admin.email:
        seen.add(admin.email.strip().lower())
        people.append((admin.email.strip().lower(), _person(admin)))
    hospital_email = (tenant.email or "").strip().lower()
    if hospital_email and hospital_email not in seen:
        people.append((hospital_email, tenant.name))
    return people


def _admin_user(db: Session, tenant_id: int) -> User | None:
    return (
        db.query(User)
        .join(Role, User.role_id == Role.id)
        .filter(
            User.tenant_id == tenant_id,
            Role.name == "admin",
            User.deleted_at.is_(None),
            User.is_active.is_(True),
        )
        .order_by(User.id.asc())
        .first()
    )


def _tenant(db: Session, invoice: SubscriptionInvoice) -> Tenant | None:
    if invoice.hospital is not None:
        return invoice.hospital
    return db.query(Tenant).filter(Tenant.id == invoice.tenant_id).first()


def _person(user: User) -> str:
    name = " ".join(part for part in (user.first_name, user.last_name) if part).strip()
    return name or user.email


def _money(amount: int | None) -> str:
    return f"INR {int(amount or 0):,}"


def _frontend(path: str) -> str:
    base = (settings.FRONTEND_URL or "").strip().rstrip("/")
    if not path.startswith("/"):
        path = "/" + path
    return f"{base}{path}"
