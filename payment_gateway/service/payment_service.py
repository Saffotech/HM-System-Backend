"""Create and verify gateway orders, then post one ledger row per provider payment."""
import logging
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy.orm import Session

from Models.ipd import IpdAdmission, IpdBill, IpdPaymentTransaction
from Models.opd_billing import PaymentTransaction
from Models.patient import OpdVisit, Patient
from Models.subscription_invoice import SubscriptionInvoice
from Models.user import User
from config import settings
from payment_gateway.models.payment_order import GatewayOrderStatus, GatewayPaymentOrder
from payment_gateway.models.payment_transaction import GatewayPaymentAttempt
from payment_gateway.providers.base_provider import CreateOrderRequest, CustomerInfo, ProviderPayment
from payment_gateway.providers.provider_factory import UnsupportedPaymentProvider, get_provider, get_provider_for_account
from payment_gateway.schema.payment_schema import CreatePaymentOrderRequest

logger = logging.getLogger("payment_gateway.service")
IST = ZoneInfo("Asia/Kolkata")
MONEY = Decimal("0.01")
OPEN_STATUSES = {GatewayOrderStatus.created.value, GatewayOrderStatus.pending.value}
RANK = {
    "created": 5,
    "pending": 10,
    "cancelled": 15,
    "expired": 15,
    "failed": 20,
    "successful": 50,
    "partially_refunded": 60,
    "fully_refunded": 70,
}
_DUMMY_CUSTOMER = CustomerInfo(
    customer_id="test_customer_001",
    customer_name="Test Patient",
    customer_email="test@example.com",
    customer_phone="9999999999",
)


def _money(value) -> Decimal:
    return Decimal(str(value or 0)).quantize(MONEY, rounding=ROUND_HALF_UP)


def _now():
    return datetime.now(IST)


def _role_name(user: User) -> str:
    role = getattr(user, "role_obj", None)
    return (getattr(role, "name", None) or "").strip().lower()


def _require_enabled() -> None:
    if not settings.PAYMENT_ENABLED:
        raise HTTPException(status_code=503, detail="Online payments are disabled")
    if settings.PAYMENT_MODE.strip().lower() != "test":
        raise HTTPException(
            status_code=403,
            detail="Live payments stay disabled until merchant settlement is approved",
        )


def _advance(order: GatewayPaymentOrder, status: str) -> None:
    current = RANK.get(order.status, 0)
    incoming = RANK.get(status, 0)
    if order.status in {"successful", "partially_refunded", "fully_refunded"} and incoming < RANK["successful"]:
        return
    if incoming >= current or status in {"partially_refunded", "fully_refunded"}:
        order.status = status
        order.updated_at = _now()


class QuotedBill:
    def __init__(self, tenant_id, patient_id, balance, purpose, scope):
        self.tenant_id = tenant_id
        self.patient_id = patient_id
        self.balance = balance
        self.purpose = purpose
        self.scope = scope


def quote_bill(
    db: Session, user: User, module: str, reference_id: int, *, sync_ipd_charges: bool = False
) -> QuotedBill:
    if module == "opd_visit":
        visit = db.query(OpdVisit).filter(OpdVisit.id == reference_id).first()
        if visit is None or visit.status == "cancelled":
            raise HTTPException(status_code=404, detail="Bill not found")
        _authorize_hospital_bill(db, user, visit.tenant_id, visit.patient_id)
        return QuotedBill(visit.tenant_id, visit.patient_id, _money(visit.balance_due), "opd", "hospital")
    if module == "ipd_bill":
        bill = db.query(IpdBill).filter(IpdBill.id == reference_id).first()
        if bill is None or bill.status == "void":
            raise HTTPException(status_code=404, detail="Bill not found")
        admission = db.query(IpdAdmission).filter(IpdAdmission.id == bill.admission_id).first()
        patient_id = admission.patient_id if admission else None
        _authorize_hospital_bill(db, user, bill.tenant_id, patient_id)
        if sync_ipd_charges:
            from Services.ipd_service import sync_open_bill_to_live_charges

            sync_open_bill_to_live_charges(db, bill)
        return QuotedBill(bill.tenant_id, patient_id, _money(bill.balance_due), "ipd", "hospital")
    if module == "subscription_invoice":
        invoice = db.query(SubscriptionInvoice).filter(SubscriptionInvoice.id == reference_id).first()
        if invoice is None:
            raise HTTPException(status_code=404, detail="Invoice not found")
        if user.tenant_id != invoice.tenant_id and _role_name(user) not in {"platform_admin", "accountant", "legal_finance"}:
            raise HTTPException(status_code=403, detail="Not allowed to pay this invoice")
        paid = _money(invoice.payment_amount or 0)
        balance = _money(invoice.amount) - paid
        if str(invoice.status).lower() == "paid":
            balance = Decimal("0.00")
        return QuotedBill(invoice.tenant_id, None, balance, "subscription", "company")
    raise HTTPException(status_code=400, detail="Unsupported billing module")


_BILLING_ROLES = {
    "admin",
    "manager",
    "receptionist",
    "opd_billing",
    "ipd",
    "accountant",
    "legal_finance",
    "platform_admin",
}


def _authorize_hospital_bill(db: Session, user: User, tenant_id: int, patient_id: int | None) -> None:
    if user.tenant_id == tenant_id and _role_name(user) in _BILLING_ROLES:
        return
    if patient_id is None:
        raise HTTPException(status_code=403, detail="Not allowed to pay this bill")
    patient = db.query(Patient).filter(Patient.id == patient_id).first()
    if patient is not None and patient.user_id == user.id:
        return
    raise HTTPException(status_code=403, detail="Not allowed to pay this bill")


def _lock_bill(db: Session, module: str, reference_id: int) -> None:
    if module == "opd_visit":
        db.query(OpdVisit).filter(OpdVisit.id == reference_id).with_for_update().first()
    elif module == "ipd_bill":
        db.query(IpdBill).filter(IpdBill.id == reference_id).with_for_update().first()
    elif module == "subscription_invoice":
        db.query(SubscriptionInvoice).filter(SubscriptionInvoice.id == reference_id).with_for_update().first()


def create_order(db: Session, user: User, data: CreatePaymentOrderRequest) -> GatewayPaymentOrder:
    _require_enabled()
    _lock_bill(db, data.billing_module, data.reference_id)
    quoted = quote_bill(db, user, data.billing_module, data.reference_id, sync_ipd_charges=True)
    if quoted.balance <= 0:
        raise HTTPException(status_code=400, detail="Nothing is due on this bill")
    amount = _money(data.amount) if data.amount is not None else quoted.balance
    if amount <= 0 or amount > quoted.balance:
        raise HTTPException(status_code=400, detail="Amount is outside the outstanding balance")
    existing = (
        db.query(GatewayPaymentOrder)
        .filter(GatewayPaymentOrder.idempotency_key == data.idempotency_key)
        .first()
    )
    if existing is not None:
        if existing.created_by != user.id or existing.billing_module != data.billing_module or existing.reference_id != data.reference_id or _money(existing.amount) != amount:
            raise HTTPException(status_code=409, detail="Idempotency key already used")
        return _resume(db, existing)
    conflict = (
        db.query(GatewayPaymentOrder)
        .filter(
            GatewayPaymentOrder.billing_module == data.billing_module,
            GatewayPaymentOrder.reference_id == data.reference_id,
            GatewayPaymentOrder.status.in_(list(OPEN_STATUSES)),
        )
        .first()
    )
    if data.billing_module == "subscription_invoice" and amount != quoted.balance:
        raise HTTPException(status_code=422, detail="Enter the full invoice amount")
    if conflict is not None:
        conflict = apply_provider_state(db, conflict)
        if conflict.status == GatewayOrderStatus.successful.value:
            return conflict
        if (
            conflict.status in OPEN_STATUSES
            and conflict.created_by == user.id
            and _money(conflict.amount) == amount
        ):
            return _resume(db, conflict)
        if conflict.status in OPEN_STATUSES:
            # An abandoned checkout must not block the next amount the cashier enters.
            conflict.status = GatewayOrderStatus.cancelled.value
            conflict.failure_reason = "Replaced by a new checkout"
            conflict.updated_at = _now()
            db.flush()
    try:
        provider = get_provider(tenant_id=quoted.tenant_id, scope=quoted.scope)
    except UnsupportedPaymentProvider as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    order = GatewayPaymentOrder(
        tenant_id=quoted.tenant_id,
        patient_id=quoted.patient_id,
        billing_module=data.billing_module,
        reference_id=data.reference_id,
        purpose=quoted.purpose,
        settlement_scope=quoted.scope,
        provider=provider.name,
        merchant_account=provider.merchant_account,
        environment=provider.environment,
        amount=amount,
        currency=settings.PAYMENT_CURRENCY.upper(),
        status=GatewayOrderStatus.created.value,
        idempotency_key=data.idempotency_key,
        created_by=user.id,
    )
    db.add(order)
    db.flush()
    return _submit(db, order, provider)


def _resume(db: Session, order: GatewayPaymentOrder) -> GatewayPaymentOrder:
    if order.provider_order_id and order.payment_session_id:
        return order
    provider = get_provider_for_account(order.provider, order.merchant_account)
    return _submit(db, order, provider)


def _submit(db: Session, order: GatewayPaymentOrder, provider) -> GatewayPaymentOrder:
    if not order.provider_order_id:
        order.provider_order_id = f"sc{order.id}"
        db.flush()
    merchant_order_id = order.provider_order_id
    try:
        created = provider.create_order(
            CreateOrderRequest(
                merchant_order_id=merchant_order_id,
                amount=_money(order.amount),
                currency=order.currency,
                customer=_DUMMY_CUSTOMER if order.environment == "test" else _DUMMY_CUSTOMER,
                idempotency_key=order.idempotency_key,
                return_url=f"{settings.FRONTEND_URL.rstrip('/')}/payments/return?order_id={order.id}",
            )
        )
    except RuntimeError as exc:
        fetched = _recover(provider, merchant_order_id)
        if fetched is None:
            order.failure_reason = str(exc)[:300]
            order.status = GatewayOrderStatus.failed.value
            db.commit()
            raise HTTPException(status_code=502, detail="Could not create the payment order") from exc
        created = fetched
    order.provider_order_id = created.provider_order_id
    order.payment_session_id = created.payment_session_id
    order.merchant_account = created.merchant_account
    _advance(order, "pending")
    db.commit()
    db.refresh(order)
    return order


def _recover(provider, merchant_order_id: str):
    try:
        return provider.fetch_order(merchant_order_id)
    except Exception:
        logger.warning("Could not recover provider order %s", merchant_order_id)
        return None


def get_order(db: Session, user: User, order_id: int) -> GatewayPaymentOrder:
    order = db.query(GatewayPaymentOrder).filter(GatewayPaymentOrder.id == order_id).first()
    if order is None:
        raise HTTPException(status_code=404, detail="Payment order not found")
    quote_bill(db, user, order.billing_module, order.reference_id)
    return order


def verify_order(db: Session, user: User, order_id: int) -> GatewayPaymentOrder:
    order = get_order(db, user, order_id)
    return apply_provider_state(db, order)


def apply_provider_state(db: Session, order: GatewayPaymentOrder, lock: bool = True) -> GatewayPaymentOrder:
    if lock:
        order = (
            db.query(GatewayPaymentOrder)
            .filter(GatewayPaymentOrder.id == order.id)
            .with_for_update()
            .one()
        )
    if not order.provider_order_id:
        return order
    try:
        provider = get_provider_for_account(order.provider, order.merchant_account)
        remote = provider.fetch_order(order.provider_order_id)
        payments = provider.fetch_payments(order.provider_order_id)
    except (UnsupportedPaymentProvider, RuntimeError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    if remote.currency != order.currency or remote.amount != _money(order.amount):
        order.failure_reason = "Provider amount or currency did not match the order"
        db.commit()
        raise HTTPException(status_code=409, detail=order.failure_reason)
    if remote.merchant_account != order.merchant_account:
        raise HTTPException(status_code=409, detail="Merchant account mismatch")
    success = [payment for payment in payments if payment.status == "successful"]
    posted = [_capture_payment(db, order, payment) for payment in success]
    if success and any(posted):
        _advance(order, GatewayOrderStatus.successful.value)
        order.completed_at = order.completed_at or _now()
    elif success:
        order.failure_reason = order.failure_reason or "Provider payment was not applied to the bill"
    elif payments:
        latest = payments[-1].status
        _advance(order, latest if latest in RANK else "pending")
    elif remote.status == "successful":
        # Cashfree can say PAID a moment before the payment row exists.
        # Marking the order successful here would skip the bill ledger.
        _advance(order, "pending")
    else:
        _advance(order, remote.status if remote.status in RANK else "pending")
    order.verified_at = _now()
    captured = any(posted)
    db.commit()
    if captured:
        from Services.hospital_admin_email_service import dispatch_admin_emails

        dispatch_admin_emails(db)
    db.refresh(order)
    return order


def _capture_payment(db: Session, order: GatewayPaymentOrder, payment: ProviderPayment) -> bool:
    if payment.currency != order.currency or payment.amount != _money(order.amount):
        raise HTTPException(status_code=409, detail="Captured payment does not match the order")
    existing = (
        db.query(GatewayPaymentAttempt)
        .filter(
            GatewayPaymentAttempt.provider == order.provider,
            GatewayPaymentAttempt.provider_payment_id == payment.provider_payment_id,
        )
        .first()
    )
    if existing is not None:
        return existing.ledger_transaction_id is not None
    attempt = GatewayPaymentAttempt(
        order_id=order.id,
        provider=order.provider,
        provider_payment_id=payment.provider_payment_id,
        amount=payment.amount,
        currency=payment.currency,
        status=payment.status,
        method=_method_label(payment.method),
    )
    db.add(attempt)
    db.flush()
    already_posted = (
        db.query(GatewayPaymentAttempt)
        .filter(
            GatewayPaymentAttempt.order_id == order.id,
            GatewayPaymentAttempt.id != attempt.id,
            GatewayPaymentAttempt.ledger_transaction_id.isnot(None),
        )
        .first()
    )
    if already_posted is not None:
        order.failure_reason = "Extra provider payment was not posted again"
        return False
    _post_ledger(db, order, attempt)
    return attempt.ledger_transaction_id is not None


def _method_label(method) -> str:
    text = str(method or "").lower()
    if "card" in text:
        return "card"
    return "upi"


def _post_ledger(db: Session, order: GatewayPaymentOrder, attempt: GatewayPaymentAttempt) -> None:
    if attempt.ledger_transaction_id is not None:
        return
    amount = float(attempt.amount)
    reference = f"{order.provider}:{attempt.provider_payment_id}"
    mode = attempt.method if attempt.method in {"upi", "card"} else "upi"
    if order.billing_module == "opd_visit":
        duplicate = (
            db.query(PaymentTransaction)
            .filter(PaymentTransaction.transaction_reference == reference)
            .first()
        )
        if duplicate is not None:
            attempt.ledger_kind = "opd_payment"
            attempt.ledger_transaction_id = duplicate.id
            return
        visit = db.query(OpdVisit).filter(OpdVisit.id == order.reference_id).with_for_update().one()
        if _money(visit.balance_due) + MONEY < _money(attempt.amount):
            order.failure_reason = "Captured amount exceeds the outstanding balance"
            return
        from Services.opd_helpers import record_payment

        txn = record_payment(db, visit, amount, mode, order.created_by or 0, reference)
        if txn.tenant_id is None:
            txn.tenant_id = visit.tenant_id
        from Services.appointment_service import link_orphan_visit_to_appointment
        from Services.opd_service import (
            enqueue_after_payment_with_notifications,
            notify_opd_payment_pending,
        )

        link_orphan_visit_to_appointment(db, visit)
        enqueue_after_payment_with_notifications(db, visit, handled_by=order.created_by)
        if visit.payment_status in ("pending", "partial"):
            notify_opd_payment_pending(db, visit, created_by=order.created_by)
        attempt.ledger_kind = "opd_payment"
        attempt.ledger_transaction_id = txn.id
        return
    if order.billing_module == "ipd_bill":
        duplicate = (
            db.query(IpdPaymentTransaction)
            .filter(IpdPaymentTransaction.transaction_reference == reference)
            .first()
        )
        if duplicate is not None:
            attempt.ledger_kind = "ipd_payment"
            attempt.ledger_transaction_id = duplicate.id
            return
        bill = db.query(IpdBill).filter(IpdBill.id == order.reference_id).with_for_update().one()
        if _money(bill.balance_due) + MONEY < _money(attempt.amount):
            order.failure_reason = "Captured amount exceeds the outstanding balance"
            return
        txn = IpdPaymentTransaction(
            tenant_id=bill.tenant_id,
            bill_id=bill.id,
            amount=amount,
            payment_mode=mode,
            transaction_reference=reference,
            paid_at=_now(),
            recorded_by=order.created_by,
        )
        db.add(txn)
        db.flush()
        paid = round((bill.paid_amount or 0) + amount, 2)
        bill.paid_amount = paid
        bill.payment_mode = mode
        bill.paid_at = _now()
        bill.balance_due = round(max((bill.grand_total or 0) - paid, 0), 2)
        bill.payment_status = "paid" if bill.balance_due <= 0 else "partial"
        attempt.ledger_kind = "ipd_payment"
        attempt.ledger_transaction_id = txn.id
        return
    invoice = (
        db.query(SubscriptionInvoice)
        .filter(SubscriptionInvoice.id == order.reference_id)
        .with_for_update()
        .one()
    )
    if invoice.reference == reference:
        attempt.ledger_kind = "subscription_invoice"
        attempt.ledger_transaction_id = invoice.id
        return
    if str(invoice.status).lower() == "paid" or int(attempt.amount) != int(invoice.amount):
        order.failure_reason = "Subscription invoice was already settled or the amount does not match"
        return
    invoice.payment_amount = int(attempt.amount)
    invoice.method = "UPI" if mode == "upi" else "Card"
    invoice.reference = reference[:100]
    invoice.status = "Paid"
    invoice.paid_at = _now().date()
    invoice.recorded_by = order.created_by
    from Services.audit_service import log_event
    from Services.hospital_admin_email_service import queue_payment_emails

    actor = db.query(User).filter(User.id == order.created_by).first() if order.created_by else None
    queue_payment_emails(db, invoice)
    if actor is not None:
        log_event(
            db,
            actor=actor,
            action="invoice.pay",
            resource_type="subscription_invoice",
            resource_id=invoice.id,
            summary=f"Recorded online payment for {invoice.number}",
            details={"amount": int(attempt.amount), "method": invoice.method, "tenant_id": invoice.tenant_id},
        )
    attempt.ledger_kind = "subscription_invoice"
    attempt.ledger_transaction_id = invoice.id


def list_attempts(db: Session, user: User, page: int, page_size: int):
    role = _role_name(user)
    query = db.query(GatewayPaymentAttempt).join(
        GatewayPaymentOrder, GatewayPaymentAttempt.order_id == GatewayPaymentOrder.id
    )
    if role == "patient":
        patient = db.query(Patient).filter(Patient.user_id == user.id).first()
        if patient is None:
            return 0, []
        query = query.filter(GatewayPaymentOrder.patient_id == patient.id)
    elif role in {"platform_admin", "accountant", "legal_finance"} and user.tenant_id is None:
        query = query.filter(GatewayPaymentOrder.settlement_scope == "company")
    elif role in _BILLING_ROLES and user.tenant_id is not None:
        query = query.filter(GatewayPaymentOrder.tenant_id == user.tenant_id)
    else:
        raise HTTPException(status_code=403, detail="You cannot view these payments")
    total = query.count()
    rows = (
        query.order_by(GatewayPaymentAttempt.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return total, rows


def get_attempt(db: Session, user: User, transaction_id: int) -> GatewayPaymentAttempt:
    attempt = db.query(GatewayPaymentAttempt).filter(GatewayPaymentAttempt.id == transaction_id).first()
    if attempt is None:
        raise HTTPException(status_code=404, detail="Transaction not found")
    get_order(db, user, attempt.order_id)
    return attempt
