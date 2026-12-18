from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import Column, DateTime, Integer, String, UniqueConstraint

from database import Base

IST = ZoneInfo("Asia/Kolkata")


class GatewayWebhookEvent(Base):
    __tablename__ = "gateway_webhook_events"
    __table_args__ = (
        UniqueConstraint("provider", "event_id", name="uq_gateway_webhook_event"),
    )

    id = Column(Integer, primary_key=True)
    provider = Column(String(30), nullable=False)
    event_id = Column(String(160), nullable=False)
    event_type = Column(String(80), nullable=False)
    status = Column(String(32), nullable=False)
    payload_digest = Column(String(64), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(IST))
