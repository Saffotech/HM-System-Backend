"""Receive authenticated Cashfree disputes and surface them to the owning finance team."""
from typing import Literal

from fastapi import HTTPException
from pydantic import AwareDatetime, BaseModel, Field, ValidationError
from sqlalchemy import and_, or_
from sqlalchemy.dialects.postgresql import insert

from payment_gateway.models import GatewayDispute, GatewayPaymentAttempt, GatewayPaymentOrder
from payment_gateway.providers.provider_factory import get_provider_for_account
from payment_gateway.service.settlement_service import Currency, Money, ProviderId, _scope

DISPUTE_EVENTS = {"DISPUTE_CREATED", "DISPUTE_UPDATED", "DISPUTE_CLOSED", "DISPUTE_CONTESTED"}


class DisputeOrder(BaseModel):
    order_id: ProviderId
    cf_payment_id: ProviderId
    payment_currency: Currency


class DisputeDetails(BaseModel):
    dispute_id: ProviderId
    dispute_type: str = Field(min_length=1, max_length=80)
    dispute_status: str = Field(min_length=1, max_length=80)
    dispute_amount: Money = Field(gt=0)
    dispute_amount_currency: Currency | None = None
    reason_description: str | None = None
    dispute_action_on: str | None = Field(default=None, max_length=40)
    respond_by: AwareDatetime | None = None
    updated_at: AwareDatetime | None = None


class DisputeData(BaseModel):
    order_details: DisputeOrder
    dispute: DisputeDetails


class DisputeWebhook(BaseModel):
    type: Literal["DISPUTE_CREATED", "DISPUTE_UPDATED", "DISPUTE_CLOSED", "DISPUTE_CONTESTED"]
    event_time: AwareDatetime
    data: DisputeData


def handle_dispute_webhook(db, payload, raw_body, headers):
    try:
        order_data = DisputeOrder.model_validate(payload["data"]["order_details"])
    except (KeyError, TypeError, ValidationError) as exc:
        raise PermissionError("Invalid dispute order reference") from exc
    order = db.query(GatewayPaymentOrder).filter_by(
        provider="cashfree", provider_order_id=order_data.order_id,
    ).one_or_none()
    if order is None:
        raise PermissionError("Unknown dispute order")
    provider = get_provider_for_account(order.provider, order.merchant_account)
    provider.verify_webhook(raw_body, headers)
    try:
        event = DisputeWebhook.model_validate(payload)
    except ValidationError as exc:
        raise PermissionError("Invalid Cashfree dispute payload") from exc

    details = event.data.dispute
    currency = details.dispute_amount_currency or order_data.payment_currency
    attempt = db.query(GatewayPaymentAttempt).filter_by(
        order_id=order.id, provider=order.provider,
        provider_payment_id=order_data.cf_payment_id, status="successful",
    ).one_or_none()
    if attempt is None:
        raise HTTPException(status_code=409, detail="Verify the captured payment before recording its dispute")
    if {currency, order_data.payment_currency, attempt.currency} != {order.currency} or details.dispute_amount > attempt.amount:
        raise PermissionError("Dispute does not match the captured payment")

    case = GatewayDispute
    values = {
        "amount": details.dispute_amount,
        "currency": currency,
        "status": details.dispute_status.strip(),
        "dispute_type": details.dispute_type,
        "reason": details.reason_description[:500] if details.reason_description else None,
        "action_on": details.dispute_action_on,
        "respond_by": details.respond_by,
        "provider_updated_at": details.updated_at or event.event_time,
        "closed": event.type == "DISPUTE_CLOSED",
    }
    statement = insert(case).values(order_id=order.id, provider_dispute_id=details.dispute_id, **values)
    db.execute(statement.on_conflict_do_update(
        index_elements=[case.order_id, case.provider_dispute_id],
        set_=values,
        where=or_(
            case.provider_updated_at < statement.excluded.provider_updated_at,
            and_(case.provider_updated_at == statement.excluded.provider_updated_at,
                 case.closed.is_(False), statement.excluded.closed.is_(True)),
        ),
    ))
    db.commit()
    return {"received": True}


def list_disputes(db, user, environment, page, page_size):
    query = (
        db.query(GatewayDispute)
        .join(GatewayPaymentOrder, GatewayPaymentOrder.id == GatewayDispute.order_id)
        .filter(*_scope(user), GatewayPaymentOrder.environment == environment)
    )
    cases = query.order_by(
        GatewayDispute.closed, GatewayDispute.respond_by.asc().nulls_last(),
        GatewayDispute.order_id.desc(), GatewayDispute.provider_dispute_id,
    ).offset((page - 1) * page_size).limit(page_size).all()
    return {
        "total": query.count(),
        "items": [
            {
                "order_id": case.order_id, "dispute_id": case.provider_dispute_id,
                "amount": str(case.amount), "currency": case.currency,
                "status": case.status, "type": case.dispute_type, "reason": case.reason,
                "closed": case.closed, "respond_by": case.respond_by,
                "action_required": not case.closed and case.action_on == "MERCHANT",
            }
            for case in cases
        ],
    }
