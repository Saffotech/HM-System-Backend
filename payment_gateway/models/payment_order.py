"""Gateway orders. Hospital balances stay on the existing billing ledger."""
import enum
from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import Column, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint

from database import Base

IST = ZoneInfo("Asia/Kolkata")


def _now():
    return datetime.now(IST)


class GatewayOrderStatus(str, enum.Enum):
    created = "created"
    pending = "pending"
    successful = "successful"
    failed = "failed"
    cancelled = "cancelled"
    expired = "expired"
    partially_refunded = "partially_refunded"
    fully_refunded = "fully_refunded"


class GatewayPaymentOrder(Base):
    __tablename__ = "gateway_payment_orders"
    __table_args__ = (
        UniqueConstraint("tenant_id", "idempotency_key", name="uq_gateway_orders_idempotency"),
        UniqueConstraint("provider", "provider_order_id", name="uq_gateway_orders_provider_order"),
    )

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=True, index=True)
    billing_module = Column(String(40), nullable=False, index=True)
    reference_id = Column(Integer, nullable=False, index=True)
    purpose = Column(String(40), nullable=False)
    settlement_scope = Column(String(20), nullable=False, default="hospital")
    provider = Column(String(30), nullable=False)
    merchant_account = Column(String(80), nullable=False)
    environment = Column(String(10), nullable=False)
    provider_order_id = Column(String(80), nullable=True)
    amount = Column(Numeric(12, 2), nullable=False)
    currency = Column(String(3), nullable=False)
    status = Column(String(32), nullable=False, default=GatewayOrderStatus.created.value, index=True)
    idempotency_key = Column(String(80), nullable=False)
    payment_session_id = Column(Text, nullable=True)
    failure_reason = Column(String(300), nullable=True)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    verified_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    settlement_checked_at = Column(DateTime(timezone=True), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=_now, onupdate=_now)
