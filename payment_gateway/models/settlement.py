from sqlalchemy import Boolean, Column, Date, DateTime, ForeignKey, Integer, Numeric, String, UniqueConstraint

from database import Base


class GatewaySettlement(Base):
    __tablename__ = "gateway_settlements"
    __table_args__ = (
        UniqueConstraint("provider", "merchant_account", "provider_settlement_id",
                         name="uq_gateway_settlement_provider_account_id"),
    )

    id = Column(Integer, primary_key=True)
    provider = Column(String(30), nullable=False)
    merchant_account = Column(String(80), nullable=False)
    provider_settlement_id = Column(String(80), nullable=False)
    status = Column(String(40), nullable=False)
    currency = Column(String(3), nullable=False)
    utr = Column(String(100))
    processed_at = Column(DateTime(timezone=True))


class GatewaySettlementItem(Base):
    __tablename__ = "gateway_settlement_items"

    attempt_id = Column(Integer, ForeignKey("gateway_payment_attempts.id"), primary_key=True)
    settlement_id = Column(Integer, ForeignKey("gateway_settlements.id"), nullable=False, index=True)
    payment_amount = Column(Numeric(18, 2), nullable=False)
    gateway_fee = Column(Numeric(18, 2), nullable=False)
    gateway_tax = Column(Numeric(18, 2), nullable=False)
    net_settlement_amount = Column(Numeric(18, 2), nullable=False)


class GatewayBankSettlementMatch(Base):
    __tablename__ = "gateway_bank_settlement_matches"

    settlement_id = Column(Integer, ForeignKey("gateway_settlements.id"), primary_key=True)
    utr = Column(String(100), nullable=False)
    amount = Column(Numeric(18, 2), nullable=False)
    currency = Column(String(3), nullable=False)
    credited_on = Column(Date, nullable=False)
    matched_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    matched_at = Column(DateTime(timezone=True), nullable=False)


class GatewayDispute(Base):
    __tablename__ = "gateway_disputes"

    order_id = Column(Integer, ForeignKey("gateway_payment_orders.id"), primary_key=True)
    provider_dispute_id = Column(String(80), primary_key=True)
    amount = Column(Numeric(18, 2), nullable=False)
    currency = Column(String(3), nullable=False)
    status = Column(String(80), nullable=False)
    dispute_type = Column(String(80), nullable=False)
    reason = Column(String(500))
    action_on = Column(String(40))
    respond_by = Column(DateTime(timezone=True))
    provider_updated_at = Column(DateTime(timezone=True), nullable=False)
    closed = Column(Boolean, nullable=False)
