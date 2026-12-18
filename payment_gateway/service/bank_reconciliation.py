"""Compare statement credits with Cashfree batch totals and read order adjustments."""
from datetime import date, datetime, timezone
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from pydantic import BaseModel, Field, StringConstraints

from payment_gateway.models import (
    GatewayBankSettlementMatch, GatewayPaymentAttempt, GatewayPaymentOrder,
    GatewaySettlement, GatewaySettlementItem,
)
from payment_gateway.providers.provider_factory import get_provider_for_account
from payment_gateway.service.settlement_service import Currency, Money, ProviderId, _scope


UTR = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class StatementCredit(BaseModel):
    utr: UTR
    amount: Money = Field(gt=0)
    currency: Currency
    credited_on: date


class ProviderBatch(BaseModel):
    cf_settlement_id: ProviderId
    status: str
    settlement_utr: UTR
    amount_settled: Money
    adjustment: Money | None = None


class AdjustmentQuery(BaseModel):
    settlement_id: ProviderId | None = None
    cursor: str | None = Field(default=None, max_length=4096)


class AdjustmentEvent(BaseModel):
    event_id: ProviderId
    event_type: Literal["REFUND", "DISPUTE", "CHARGEBACK"]
    event_status: str
    sale_type: Literal["DEBIT", "CREDIT"]
    event_currency: Currency
    event_settlement_amount: Money


def _order(db, user, order_id, *, lock=False):
    query = db.query(GatewayPaymentOrder).filter(
        GatewayPaymentOrder.id == order_id, *_scope(user)
    )
    order = (query.with_for_update() if lock else query).one_or_none()
    if order is None:
        raise HTTPException(status_code=404, detail="Payment order not found")
    return order


def _linked_batch(db, order, *, lock=False):
    query = (
        db.query(GatewaySettlement)
        .join(GatewaySettlementItem, GatewaySettlementItem.settlement_id == GatewaySettlement.id)
        .join(GatewayPaymentAttempt, GatewayPaymentAttempt.id == GatewaySettlementItem.attempt_id)
        .filter(GatewayPaymentAttempt.order_id == order.id,
                GatewaySettlement.provider == order.provider,
                GatewaySettlement.merchant_account == order.merchant_account)
        .distinct()
    )
    batch_ids = [row.id for row in query.all()]
    if len(batch_ids) != 1:
        raise HTTPException(status_code=409, detail="The order must have exactly one imported settlement batch")
    return db.get(GatewaySettlement, batch_ids[0], with_for_update=lock, populate_existing=True)


def _require_isolated_batch(db, order):
    # A bank credit is merchant-wide. Legacy hospital payments used a shared account.
    if order.settlement_scope == "hospital" and order.merchant_account.count(":") != 2:
        raise HTTPException(status_code=409, detail="Bank matching requires a dedicated hospital merchant account")
    other_scope = db.query(GatewayPaymentOrder.id).filter(
        GatewayPaymentOrder.provider == order.provider,
        GatewayPaymentOrder.merchant_account == order.merchant_account,
        (GatewayPaymentOrder.settlement_scope != order.settlement_scope)
        | (
            (GatewayPaymentOrder.settlement_scope == "hospital")
            & GatewayPaymentOrder.tenant_id.is_distinct_from(order.tenant_id)
        ),
    ).first()
    if other_scope:
        raise HTTPException(status_code=409, detail="This merchant account contains payments from multiple scopes")


def match_statement_credit(db, user, order_id, credit: StatementCredit):
    order = _order(db, user, order_id, lock=True)
    _require_isolated_batch(db, order)
    batch = _linked_batch(db, order, lock=True)
    if batch.status != "SUCCESS" or not batch.utr or not batch.processed_at:
        raise HTTPException(status_code=409, detail="Cashfree has not reported a completed transfer for this batch")
    if credit.currency != batch.currency or credit.utr != batch.utr:
        raise HTTPException(status_code=409, detail="Statement currency or UTR does not match the settlement")
    bank_timezone = ZoneInfo("Asia/Kolkata")
    if not batch.processed_at.astimezone(bank_timezone).date() <= credit.credited_on <= datetime.now(bank_timezone).date():
        raise HTTPException(status_code=409, detail="Statement date is outside the settlement credit period")

    try:
        provider = get_provider_for_account(order.provider, order.merchant_account)
        response = provider.fetch_settlement_batch(batch.provider_settlement_id)
        summaries = [ProviderBatch.model_validate(row) for row in response["data"]]
    except (KeyError, TypeError, ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=502, detail="Could not verify the Cashfree batch total") from exc
    if len(summaries) != 1 or response.get("cursor"):
        raise HTTPException(status_code=502, detail="Cashfree did not return a unique settlement batch")
    summary = summaries[0]
    if (
        summary.cf_settlement_id != batch.provider_settlement_id
        or summary.status != "SUCCESS"
        or summary.settlement_utr != credit.utr
        or summary.amount_settled != credit.amount
    ):
        raise HTTPException(status_code=409, detail="Statement credit differs from the completed Cashfree batch")

    existing = db.get(GatewayBankSettlementMatch, batch.id)
    if existing:
        if (existing.utr, existing.amount, existing.currency, existing.credited_on) != (
            credit.utr, credit.amount, credit.currency, credit.credited_on,
        ):
            raise HTTPException(status_code=409, detail="A different statement credit is already recorded")
    else:
        db.add(GatewayBankSettlementMatch(
            settlement_id=batch.id, **credit.model_dump(),
            matched_by=user.id, matched_at=datetime.now(timezone.utc),
        ))
    db.commit()
    return {"matched": True, "batch_adjustment": str(summary.adjustment) if summary.adjustment is not None else None}


def order_adjustments(db, user, order_id, query: AdjustmentQuery):
    order = _order(db, user, order_id)
    settlement_id = query.settlement_id or _linked_batch(db, order).provider_settlement_id
    try:
        provider = get_provider_for_account(order.provider, order.merchant_account)
        response = provider.fetch_settlement_events(settlement_id, query.cursor)
        events = []
        for row in response["data"]:
            details = row.get("event_details") or {}
            if (
                (row.get("order_details") or {}).get("order_id") != order.provider_order_id
                or str((row.get("settlement_details") or {}).get("cf_settlement_id")) != settlement_id
                or details.get("event_type") not in {"REFUND", "DISPUTE", "CHARGEBACK"}
            ):
                continue
            event = AdjustmentEvent.model_validate(details)
            if event.event_currency != order.currency:
                raise ValueError("Adjustment currency differs from the payment currency")
            events.append(event.model_dump(mode="json"))
        return {"items": events, "cursor": response.get("cursor"), "settlement_id": settlement_id}
    except (AttributeError, KeyError, TypeError, ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=502, detail="Could not retrieve Cashfree settlement adjustments") from exc
