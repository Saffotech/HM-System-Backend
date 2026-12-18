"""Provider refunds. Hospital ledger reversal stays a finance action."""
from decimal import Decimal, ROUND_HALF_UP

from fastapi import HTTPException
from sqlalchemy.orm import Session

from Models.user import User
from payment_gateway.models.payment_order import GatewayOrderStatus, GatewayPaymentOrder
from payment_gateway.models.payment_refund import GatewayRefund
from payment_gateway.models.payment_transaction import GatewayPaymentAttempt
from payment_gateway.providers.base_provider import RefundRequest
from payment_gateway.providers.provider_factory import UnsupportedPaymentProvider, get_provider_for_account
from payment_gateway.schema.refund_schema import RefundCreateRequest
from payment_gateway.service.payment_service import _money, _role_name, get_attempt

_REFUND_ROLES = {"admin", "manager", "accountant", "legal_finance", "platform_admin"}


def _can_refund(user: User) -> bool:
    return _role_name(user) in _REFUND_ROLES


def create_refund(db: Session, user: User, transaction_id: int, data: RefundCreateRequest) -> GatewayRefund:
    if not _can_refund(user):
        raise HTTPException(status_code=403, detail="You cannot refund payments")
    attempt = get_attempt(db, user, transaction_id)
    if attempt.status != "successful":
        raise HTTPException(status_code=400, detail="Only a successful payment can be refunded")
    order = db.query(GatewayPaymentOrder).filter(GatewayPaymentOrder.id == attempt.order_id).one()
    prior = (
        db.query(GatewayRefund)
        .filter(GatewayRefund.order_id == order.id, GatewayRefund.status.in_(["pending", "successful"]))
        .all()
    )
    already = sum((_money(row.amount) for row in prior), Decimal("0.00"))
    amount = _money(data.amount)
    if amount <= 0 or already + amount > _money(attempt.amount):
        raise HTTPException(status_code=400, detail="Refund exceeds the captured amount")
    refund = GatewayRefund(
        order_id=order.id,
        provider=order.provider,
        provider_refund_id=f"rf{order.id}{attempt.id}{len(prior) + 1}",
        amount=amount,
        currency=order.currency,
        status="pending",
        reason=data.reason,
        created_by=user.id,
    )
    db.add(refund)
    db.flush()
    try:
        provider = get_provider_for_account(order.provider, order.merchant_account)
        remote = provider.initiate_refund(
            RefundRequest(
                provider_order_id=order.provider_order_id,
                merchant_refund_id=refund.provider_refund_id,
                amount=amount,
                note=data.reason,
            )
        )
    except (UnsupportedPaymentProvider, RuntimeError) as exc:
        refund.status = "failed"
        db.commit()
        raise HTTPException(status_code=502, detail="Could not create the refund") from exc
    if remote.amount != amount or remote.currency != order.currency:
        refund.status = "failed"
        db.commit()
        raise HTTPException(status_code=409, detail="Provider refund did not match the requested amount")
    refund.provider_refund_id = remote.provider_refund_id
    refund.status = remote.status
    _sync_order_refund_status(db, order)
    db.commit()
    db.refresh(refund)
    return refund


def get_refund(db: Session, user: User, refund_id: int) -> GatewayRefund:
    refund = db.query(GatewayRefund).filter(GatewayRefund.id == refund_id).first()
    if refund is None:
        raise HTTPException(status_code=404, detail="Refund not found")
    get_attempt_order(db, user, refund.order_id)
    try:
        provider = get_provider_for_account(
            refund.provider,
            db.query(GatewayPaymentOrder).filter(GatewayPaymentOrder.id == refund.order_id).one().merchant_account,
        )
        remote = provider.fetch_refund(
            db.query(GatewayPaymentOrder).filter(GatewayPaymentOrder.id == refund.order_id).one().provider_order_id,
            refund.provider_refund_id,
        )
        refund.status = remote.status
        db.commit()
        db.refresh(refund)
    except Exception:
        db.rollback()
    return refund


def get_attempt_order(db: Session, user: User, order_id: int) -> None:
    from payment_gateway.service.payment_service import get_order

    get_order(db, user, order_id)


def apply_refund_event(db: Session, order: GatewayPaymentOrder, provider_refund_id: str, amount: Decimal, status: str) -> None:
    refund = (
        db.query(GatewayRefund)
        .filter(
            GatewayRefund.provider == order.provider,
            GatewayRefund.provider_refund_id == provider_refund_id,
        )
        .first()
    )
    if refund is None:
        refund = GatewayRefund(
            order_id=order.id,
            provider=order.provider,
            provider_refund_id=provider_refund_id,
            amount=amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
            currency=order.currency,
            status=status,
        )
        db.add(refund)
    else:
        refund.status = status
    _sync_order_refund_status(db, order)


def _sync_order_refund_status(db: Session, order: GatewayPaymentOrder) -> None:
    rows = (
        db.query(GatewayRefund)
        .filter(GatewayRefund.order_id == order.id, GatewayRefund.status == "successful")
        .all()
    )
    refunded = sum((_money(row.amount) for row in rows), Decimal("0.00"))
    captured = (
        db.query(GatewayPaymentAttempt)
        .filter(GatewayPaymentAttempt.order_id == order.id, GatewayPaymentAttempt.status == "successful")
        .all()
    )
    captured_amount = sum((_money(row.amount) for row in captured), Decimal("0.00"))
    if refunded <= 0 or captured_amount <= 0:
        return
    if refunded >= captured_amount:
        order.status = GatewayOrderStatus.fully_refunded.value
    else:
        order.status = GatewayOrderStatus.partially_refunded.value
