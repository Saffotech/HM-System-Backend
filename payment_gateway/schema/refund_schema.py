from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field


class RefundCreateRequest(BaseModel):
    amount: Decimal = Field(gt=0)
    reason: Optional[str] = Field(default=None, max_length=300)


class RefundResponse(BaseModel):
    refund_id: int
    order_id: int
    provider: str
    provider_refund_id: str
    amount: Decimal
    currency: str
    status: str
    reason: Optional[str] = None
