"""Import Cashfree order settlements without changing hospital billing balances."""
import csv
from decimal import Decimal
from io import StringIO
from typing import Annotated

from fastapi import HTTPException
from pydantic import AwareDatetime, BaseModel, Field
from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert

from payment_gateway.models import (
    GatewayBankSettlementMatch, GatewayPaymentAttempt, GatewayPaymentOrder, GatewaySettlement, GatewaySettlementItem,
)
from payment_gateway.providers.cashfree_provider import CashfreeProvider, CashfreeResourceNotFound
from payment_gateway.providers.provider_factory import get_provider_for_account
from payment_gateway.service.payment_service import _role_name


Money = Annotated[Decimal, Field(max_digits=18, decimal_places=2)]
CAPTURED_ORDER_STATUSES = {"successful", "partially_refunded", "fully_refunded"}
Currency = Annotated[str, Field(pattern=r"^[A-Z]{3}$")]
ProviderId = Annotated[str, Field(min_length=1, max_length=80, coerce_numbers_to_str=True)]


class OrderDetails(BaseModel):
    order_id: ProviderId


class PaymentDetails(BaseModel):
    cf_payment_id: ProviderId
    payment_amount: Money
    payment_currency: Currency
    charges_currency: Currency
    pg_service_charge: Money
    pg_service_tax: Money
    settlement_amount: Money


class SettlementDetails(BaseModel):
    cf_settlement_id: ProviderId
    status: str = Field(min_length=1, max_length=40)
    settlement_currency: Currency
    settlement_utr: str | None = Field(default=None, max_length=100)
    settlement_processed_on: AwareDatetime | None = None


class OrderSettlement(BaseModel):
    order_details: OrderDetails
    payment_details: PaymentDetails
    settlement_details: SettlementDetails


def _scope(user):
    role = _role_name(user)
    if user.tenant_id is not None and role in {"admin", "super_admin", "manager", "accountant", "legal_finance"}:
        return (GatewayPaymentOrder.tenant_id == user.tenant_id, GatewayPaymentOrder.settlement_scope == "hospital")
    if user.tenant_id is None and role in {"platform_admin", "accountant", "legal_finance"}:
        return (GatewayPaymentOrder.settlement_scope == "company",)
    raise HTTPException(status_code=403, detail="You cannot access settlement records")


def _item_out(item, settlement, order):
    return {
        "order_id": order.id,
        "billing_module": order.billing_module,
        "environment": order.environment,
        "payment_amount": str(item.payment_amount),
        "gateway_fee": str(item.gateway_fee),
        "gateway_tax": str(item.gateway_tax),
        "total_deductions": str(item.payment_amount - item.net_settlement_amount),
        "net_settlement_amount": str(item.net_settlement_amount),
        "currency": settlement.currency,
        "settlement_id": settlement.provider_settlement_id,
        "settlement_status": settlement.status,
        "settlement_utr": settlement.utr,
        "settled_at": settlement.processed_at if settlement.status == "SUCCESS" else None,
    }


def sync_order_settlement(db, user, order_id):
    order = db.query(GatewayPaymentOrder).filter(
        GatewayPaymentOrder.id == order_id, *_scope(user)
    ).with_for_update().one_or_none()
    if order is None:
        raise HTTPException(status_code=404, detail="Payment order not found")
    return import_order_settlement(db, order)


def import_order_settlement(db, order):
    if not order.provider_order_id or order.status not in CAPTURED_ORDER_STATUSES:
        raise HTTPException(status_code=409, detail="Verify the payment before importing its settlement")

    try:
        provider = get_provider_for_account(order.provider, order.merchant_account)
        if not isinstance(provider, CashfreeProvider):
            raise RuntimeError("Settlement import requires a Cashfree account")
        remote = OrderSettlement.model_validate(provider.fetch_order_settlement(order.provider_order_id))
    except CashfreeResourceNotFound as exc:
        raise HTTPException(status_code=404, detail="Cashfree has no linked settlement for this order yet") from exc
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=502, detail="Cashfree settlement data is unavailable or incomplete") from exc

    payment = remote.payment_details
    settlement = remote.settlement_details
    attempt = db.query(GatewayPaymentAttempt).filter_by(
        order_id=order.id, provider=order.provider,
        provider_payment_id=payment.cf_payment_id, status="successful",
    ).one_or_none()
    if (
        remote.order_details.order_id != order.provider_order_id
        or attempt is None
        or payment.payment_amount != attempt.amount
        or attempt.currency != order.currency
        or {payment.payment_currency, payment.charges_currency, settlement.settlement_currency} != {order.currency}
    ):
        raise HTTPException(status_code=409, detail="Cashfree settlement does not match the recorded payment")

    batch_values = {
        "status": settlement.status.strip().upper(),
        "currency": settlement.settlement_currency,
        "utr": settlement.settlement_utr,
        "processed_at": settlement.settlement_processed_on,
    }
    batch_id = db.execute(
        insert(GatewaySettlement).values(
            provider=order.provider, merchant_account=order.merchant_account,
            provider_settlement_id=settlement.cf_settlement_id, **batch_values,
        ).on_conflict_do_update(
            index_elements=["provider", "merchant_account", "provider_settlement_id"],
            set_=batch_values,
        ).returning(GatewaySettlement.id)
    ).scalar_one()
    item_values = {
        "settlement_id": batch_id,
        "payment_amount": payment.payment_amount,
        "gateway_fee": payment.pg_service_charge,
        "gateway_tax": payment.pg_service_tax,
        "net_settlement_amount": payment.settlement_amount,
    }
    db.execute(
        insert(GatewaySettlementItem).values(attempt_id=attempt.id, **item_values)
        .on_conflict_do_update(index_elements=["attempt_id"], set_=item_values)
    )
    result = _item_out(
        db.get(GatewaySettlementItem, attempt.id),
        db.get(GatewaySettlement, batch_id),
        order,
    )
    db.commit()
    return result


def _settlement_rows(db, user, environment):
    return (
        db.query(
            GatewaySettlementItem, GatewaySettlement, GatewayPaymentOrder,
            GatewayPaymentAttempt, GatewayBankSettlementMatch,
        )
        .select_from(GatewayPaymentAttempt)
        .join(GatewayPaymentOrder, GatewayPaymentOrder.id == GatewayPaymentAttempt.order_id)
        .outerjoin(GatewaySettlementItem, GatewaySettlementItem.attempt_id == GatewayPaymentAttempt.id)
        .outerjoin(GatewaySettlement, GatewaySettlement.id == GatewaySettlementItem.settlement_id)
        .outerjoin(
            GatewayBankSettlementMatch,
            GatewayBankSettlementMatch.settlement_id == GatewaySettlement.id,
        )
        .filter(
            *_scope(user), GatewayPaymentOrder.environment == environment,
            GatewayPaymentOrder.provider == "cashfree", GatewayPaymentAttempt.status == "successful",
        )
    )


def _report_row(item, settlement, order, attempt, match):
    return {
        "attempt_id": attempt.id,
        "bank_matched": bool(
            match and settlement.status == "SUCCESS"
            and settlement.utr == match.utr and settlement.currency == match.currency
        ),
        **(_item_out(item, settlement, order) if item else {
            "order_id": order.id, "billing_module": order.billing_module,
            "payment_amount": str(attempt.amount), "currency": attempt.currency,
            "settlement_status": "NOT_IMPORTED",
        }),
    }


def export_settlements(db, user, environment):
    rows = _settlement_rows(db, user, environment)
    columns = (
        "order_id", "attempt_id", "billing_module", "currency", "payment_amount",
        "gateway_fee", "gateway_tax", "total_deductions", "net_settlement_amount",
        "settlement_status", "settlement_id", "settlement_utr", "settled_at", "bank_matched",
    )
    output = StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(columns)
    for row in rows.order_by(GatewayPaymentAttempt.id.desc()).yield_per(500):
        values = _report_row(*row)
        for field in ("settlement_id", "settlement_utr", "settlement_status"):
            value = values.get(field)
            if value and value.lstrip().startswith(("=", "+", "-", "@")):
                values[field] = "'" + value
        writer.writerow(values.get(column) for column in columns)
    return output.getvalue()


def settlement_report(db, user, environment, page, page_size):
    scoped = _settlement_rows(db, user, environment)
    item = GatewaySettlementItem
    module = GatewayPaymentOrder.billing_module
    currency = GatewaySettlement.currency
    totals = (
        scoped.filter(GatewaySettlement.status == "SUCCESS").with_entities(
            module, currency, func.sum(item.payment_amount), func.sum(item.gateway_fee),
            func.sum(item.gateway_tax), func.sum(item.net_settlement_amount),
        ).group_by(module, currency).all()
    )
    rows = scoped.order_by(GatewayPaymentAttempt.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return {
        "total": scoped.count(),
        "successful_totals": [
            {"billing_module": name, "currency": code, "payment_amount": str(gross),
             "gateway_fee": str(fee), "gateway_tax": str(tax), "total_deductions": str(gross - net),
             "net_settlement_amount": str(net)}
            for name, code, gross, fee, tax, net in totals
        ],
        "items": [_report_row(*row) for row in rows],
    }
