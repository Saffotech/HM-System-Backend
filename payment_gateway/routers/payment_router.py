from typing import Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from Models.user import User
from database import get_db
from dependencies import get_current_user
from payment_gateway.schema.payment_schema import (
    CreatePaymentOrderRequest,
    PaymentAttemptResponse,
    PaymentOrderResponse,
    TransactionListResponse,
)
from payment_gateway.schema.refund_schema import RefundCreateRequest, RefundResponse
from payment_gateway.service import payment_service, refund_service, settlement_service
from payment_gateway.service.bank_reconciliation import (
    AdjustmentQuery, StatementCredit, match_statement_credit, order_adjustments,
)
from payment_gateway.service.dispute_service import list_disputes
from payment_gateway.service.reconciliation_service import reconcile_open_orders

router = APIRouter(prefix="/payments", tags=["Payments"])


def _order_out(order) -> PaymentOrderResponse:
    return PaymentOrderResponse(
        order_id=order.id,
        provider=order.provider,
        environment=order.environment,
        status=order.status,
        amount=order.amount,
        currency=order.currency,
        provider_order_id=order.provider_order_id,
        payment_session_id=order.payment_session_id,
        billing_module=order.billing_module,
        reference_id=order.reference_id,
    )


def _attempt_out(row) -> PaymentAttemptResponse:
    return PaymentAttemptResponse(
        transaction_id=row.id,
        order_id=row.order_id,
        provider=row.provider,
        provider_payment_id=row.provider_payment_id,
        amount=row.amount,
        currency=row.currency,
        status=row.status,
        method=row.method,
        ledger_kind=row.ledger_kind,
        ledger_transaction_id=row.ledger_transaction_id,
    )


@router.post("/orders", response_model=PaymentOrderResponse)
def create_payment_order(
    data: CreatePaymentOrderRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return _order_out(payment_service.create_order(db, user, data))


@router.get("/orders/{order_id}", response_model=PaymentOrderResponse)
def read_payment_order(
    order_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return _order_out(payment_service.get_order(db, user, order_id))


@router.post("/orders/{order_id}/verify", response_model=PaymentOrderResponse)
def verify_payment_order(
    order_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return _order_out(payment_service.verify_order(db, user, order_id))


@router.get("/transactions", response_model=TransactionListResponse)
def list_transactions(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    total, rows = payment_service.list_attempts(db, user, page, page_size)
    return TransactionListResponse(total=total, items=[_attempt_out(row) for row in rows])


@router.get("/transactions/{transaction_id}", response_model=PaymentAttemptResponse)
def read_transaction(
    transaction_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return _attempt_out(payment_service.get_attempt(db, user, transaction_id))


@router.post("/transactions/{transaction_id}/refund", response_model=RefundResponse)
def refund_transaction(
    transaction_id: int,
    data: RefundCreateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    refund = refund_service.create_refund(db, user, transaction_id, data)
    return RefundResponse(
        refund_id=refund.id,
        order_id=refund.order_id,
        provider=refund.provider,
        provider_refund_id=refund.provider_refund_id,
        amount=refund.amount,
        currency=refund.currency,
        status=refund.status,
        reason=refund.reason,
    )


@router.get("/refunds/{refund_id}", response_model=RefundResponse)
def read_refund(
    refund_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    refund = refund_service.get_refund(db, user, refund_id)
    return RefundResponse(
        refund_id=refund.id,
        order_id=refund.order_id,
        provider=refund.provider,
        provider_refund_id=refund.provider_refund_id,
        amount=refund.amount,
        currency=refund.currency,
        status=refund.status,
        reason=refund.reason,
    )


@router.post("/reconciliation/run")
def run_reconciliation(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if payment_service._role_name(user) not in {"admin", "manager", "accountant", "legal_finance", "platform_admin"}:
        from fastapi import HTTPException

        raise HTTPException(status_code=403, detail="You cannot run reconciliation")
    return {"checked": reconcile_open_orders(db)}


@router.post("/orders/{order_id}/settlement/sync")
def sync_settlement(
    order_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return settlement_service.sync_order_settlement(db, user, order_id)


@router.get("/settlements")
def list_settlements(
    environment: Literal["test", "live"] = "test",
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return settlement_service.settlement_report(db, user, environment, page, page_size)


@router.get("/settlements/export")
def export_settlements(
    environment: Literal["test", "live"] = "test",
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    content = settlement_service.export_settlements(db, user, environment)
    return Response(
        content=content, media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="cashfree-settlements-{environment}.csv"'},
    )


@router.post("/orders/{order_id}/settlement/bank-match")
def reconcile_bank_credit(
    order_id: int,
    data: StatementCredit,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return match_statement_credit(db, user, order_id, data)


@router.post("/orders/{order_id}/settlement/adjustments")
def read_settlement_adjustments(
    order_id: int,
    data: AdjustmentQuery,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return order_adjustments(db, user, order_id, data)


@router.get("/disputes")
def read_payment_disputes(
    environment: Literal["test", "live"] = "test",
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return list_disputes(db, user, environment, page, page_size)
