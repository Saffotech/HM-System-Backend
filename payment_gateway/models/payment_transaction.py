from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import Column, DateTime, ForeignKey, Integer, Numeric, String, UniqueConstraint

from database import Base

IST = ZoneInfo("Asia/Kolkata")


class GatewayPaymentAttempt(Base):
    __tablename__ = "gateway_payment_attempts"
    __table_args__ = (
        UniqueConstraint(
            "provider",
            "provider_payment_id",
            name="uq_gateway_attempts_provider_payment",
        ),
    )

    id = Column(Integer, primary_key=True)
    order_id = Column(Integer, ForeignKey("gateway_payment_orders.id"), nullable=False, index=True)
    provider = Column(String(30), nullable=False)
    provider_payment_id = Column(String(80), nullable=False)
    amount = Column(Numeric(12, 2), nullable=False)
    currency = Column(String(3), nullable=False)
    status = Column(String(32), nullable=False, index=True)
    method = Column(String(40), nullable=True)
    ledger_kind = Column(String(40), nullable=True)
    ledger_transaction_id = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(IST))
