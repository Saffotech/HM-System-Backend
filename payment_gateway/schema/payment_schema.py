from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field


class CreatePaymentOrderRequest(BaseModel):
    billing_module: str = Field(pattern="^(opd_visit|ipd_bill|subscription_invoice)$")
    reference_id: int = Field(gt=0)
    amount: Optional[Decimal] = Field(default=None, gt=0)
    idempotency_key: str = Field(min_length=8, max_length=80)


class PaymentOrderResponse(BaseModel):
    order_id: int
    provider: str
    environment: str
    status: str
    amount: Decimal
    currency: str
    provider_order_id: Optional[str] = None
    payment_session_id: Optional[str] = None
    billing_module: str
    reference_id: int


class PaymentAttemptResponse(BaseModel):
    transaction_id: int
    order_id: int
    provider: str
    provider_payment_id: str
    amount: Decimal
    currency: str
    status: str
    method: Optional[str] = None
    ledger_kind: Optional[str] = None
    ledger_transaction_id: Optional[int] = None


class TransactionListResponse(BaseModel):
    total: int
    items: list[PaymentAttemptResponse]
