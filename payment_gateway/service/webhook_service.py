"""Verified Cashfree webhooks. Invalid signatures are rejected before any write."""
import hashlib
import json
import logging

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from payment_gateway.models.payment_order import GatewayPaymentOrder
from payment_gateway.models.webhook_event import GatewayWebhookEvent
from payment_gateway.providers.provider_factory import get_provider_for_account
from payment_gateway.service.payment_service import apply_provider_state
from payment_gateway.service.dispute_service import DISPUTE_EVENTS, handle_dispute_webhook
from payment_gateway.service.refund_service import apply_refund_event

logger = logging.getLogger("payment_gateway.webhook")


def handle_cashfree_webhook(db: Session, raw_body: bytes, headers: dict[str, str]) -> dict:
    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise PermissionError("Invalid webhook body")
    if not isinstance(payload, dict):
        raise PermissionError("Invalid webhook body")
    if isinstance(payload.get("type"), str) and payload["type"] in DISPUTE_EVENTS:
        return handle_dispute_webhook(db, payload, raw_body, headers)
    data = payload.get("data") or {}
    order_info = data.get("order") or {}
    provider_order_id = order_info.get("order_id")
    if not provider_order_id:
        raise PermissionError("Webhook is missing an order id")
    order = (
        db.query(GatewayPaymentOrder)
        .filter(
            GatewayPaymentOrder.provider == "cashfree",
            GatewayPaymentOrder.provider_order_id == str(provider_order_id),
        )
        .first()
    )
    if order is None:
        raise PermissionError("Unknown payment order")
    provider = get_provider_for_account(order.provider, order.merchant_account)
    provider.verify_webhook(raw_body, headers)
    event = provider.normalize_webhook(payload)
    if event.currency and event.currency != order.currency:
        raise PermissionError("Webhook currency mismatch")
    from payment_gateway.service.payment_service import _money

    if event.amount is not None and event.provider_refund_id is None and event.amount != _money(order.amount):
        raise PermissionError("Webhook amount mismatch")
    digest = hashlib.sha256(raw_body).hexdigest()
    saved = GatewayWebhookEvent(
        provider="cashfree",
        event_id=event.event_id[:160],
        event_type=event.event_type[:80],
        status=event.status,
        payload_digest=digest,
    )
    db.add(saved)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        return {"received": True, "duplicate": True}
    if event.provider_refund_id and event.amount is not None:
        apply_refund_event(db, order, event.provider_refund_id, event.amount, event.status)
        db.commit()
        return {"received": True}
    apply_provider_state(db, order)
    return {"received": True}
