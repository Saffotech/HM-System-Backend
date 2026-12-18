"""Gateway payment orders, attempts, refunds, and webhook events.

Revision ID: p1a2y3m4e5n6
Revises: r2s3t4u5v6w7
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "p1a2y3m4e5n6"
down_revision: Union[str, Sequence[str], None] = "r2s3t4u5v6w7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "gateway_payment_orders",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("tenant_id", sa.Integer(), sa.ForeignKey("tenants.id"), nullable=True),
        sa.Column("patient_id", sa.Integer(), sa.ForeignKey("patients.id"), nullable=True),
        sa.Column("billing_module", sa.String(length=40), nullable=False),
        sa.Column("reference_id", sa.Integer(), nullable=False),
        sa.Column("purpose", sa.String(length=40), nullable=False),
        sa.Column("settlement_scope", sa.String(length=20), nullable=False),
        sa.Column("provider", sa.String(length=30), nullable=False),
        sa.Column("merchant_account", sa.String(length=80), nullable=False),
        sa.Column("environment", sa.String(length=10), nullable=False),
        sa.Column("provider_order_id", sa.String(length=80), nullable=True),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("idempotency_key", sa.String(length=80), nullable=False),
        sa.Column("payment_session_id", sa.Text(), nullable=True),
        sa.Column("failure_reason", sa.String(length=300), nullable=True),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("tenant_id", "idempotency_key", name="uq_gateway_orders_idempotency"),
        sa.UniqueConstraint("provider", "provider_order_id", name="uq_gateway_orders_provider_order"),
    )
    op.create_index("ix_gateway_payment_orders_tenant_id", "gateway_payment_orders", ["tenant_id"])
    op.create_index("ix_gateway_payment_orders_patient_id", "gateway_payment_orders", ["patient_id"])
    op.create_index("ix_gateway_payment_orders_billing_module", "gateway_payment_orders", ["billing_module"])
    op.create_index("ix_gateway_payment_orders_reference_id", "gateway_payment_orders", ["reference_id"])
    op.create_index("ix_gateway_payment_orders_status", "gateway_payment_orders", ["status"])
    op.create_table(
        "gateway_payment_attempts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("gateway_payment_orders.id"), nullable=False),
        sa.Column("provider", sa.String(length=30), nullable=False),
        sa.Column("provider_payment_id", sa.String(length=80), nullable=False),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("method", sa.String(length=40), nullable=True),
        sa.Column("ledger_kind", sa.String(length=40), nullable=True),
        sa.Column("ledger_transaction_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("provider", "provider_payment_id", name="uq_gateway_attempts_provider_payment"),
    )
    op.create_index("ix_gateway_payment_attempts_order_id", "gateway_payment_attempts", ["order_id"])
    op.create_index("ix_gateway_payment_attempts_status", "gateway_payment_attempts", ["status"])
    op.create_table(
        "gateway_refunds",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("gateway_payment_orders.id"), nullable=False),
        sa.Column("provider", sa.String(length=30), nullable=False),
        sa.Column("provider_refund_id", sa.String(length=80), nullable=False),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("reason", sa.String(length=300), nullable=True),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("provider", "provider_refund_id", name="uq_gateway_refunds_provider_id"),
    )
    op.create_index("ix_gateway_refunds_order_id", "gateway_refunds", ["order_id"])
    op.create_table(
        "gateway_webhook_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("provider", sa.String(length=30), nullable=False),
        sa.Column("event_id", sa.String(length=160), nullable=False),
        sa.Column("event_type", sa.String(length=80), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("payload_digest", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("provider", "event_id", name="uq_gateway_webhook_event"),
    )


def downgrade() -> None:
    op.drop_table("gateway_webhook_events")
    op.drop_table("gateway_refunds")
    op.drop_table("gateway_payment_attempts")
    op.drop_table("gateway_payment_orders")
