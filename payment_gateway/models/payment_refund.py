from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import Column, DateTime, ForeignKey, Integer, Numeric, String, UniqueConstraint

from database import Base

IST = ZoneInfo("Asia/Kolkata")


class GatewayRefund(Base):
    __tablename__ = "gateway_refunds"
    __table_args__ = (
        UniqueConstraint("provider", "provider_refund_id", name="uq_gateway_refunds_provider_id"),
    )

    id = Column(Integer, primary_key=True)
    order_id = Column(Integer, ForeignKey("gateway_payment_orders.id"), nullable=False, index=True)
    provider = Column(String(30), nullable=False)
    provider_refund_id = Column(String(80), nullable=False)
    amount = Column(Numeric(12, 2), nullable=False)
    currency = Column(String(3), nullable=False)
    status = Column(String(32), nullable=False)
    reason = Column(String(300), nullable=True)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(IST))
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(IST),
        onupdate=lambda: datetime.now(IST),
    )
