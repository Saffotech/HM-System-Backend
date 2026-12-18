"""Add Cashfree settlement batches and order settlement items."""
import sqlalchemy as sa
from alembic import op

revision = "s4e5t6t7l8e9"
down_revision = "p1a2y3m4e5n6"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "gateway_settlements",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("provider", sa.String(30), nullable=False),
        sa.Column("merchant_account", sa.String(80), nullable=False),
        sa.Column("provider_settlement_id", sa.String(80), nullable=False),
        sa.Column("status", sa.String(40), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("utr", sa.String(100)),
        sa.Column("processed_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("provider", "merchant_account", "provider_settlement_id",
                            name="uq_gateway_settlement_provider_account_id"),
    )
    op.create_table(
        "gateway_settlement_items",
        sa.Column("attempt_id", sa.Integer(), sa.ForeignKey("gateway_payment_attempts.id"), primary_key=True),
        sa.Column("settlement_id", sa.Integer(), sa.ForeignKey("gateway_settlements.id"), nullable=False),
        sa.Column("payment_amount", sa.Numeric(18, 2), nullable=False),
        sa.Column("gateway_fee", sa.Numeric(18, 2), nullable=False),
        sa.Column("gateway_tax", sa.Numeric(18, 2), nullable=False),
        sa.Column("net_settlement_amount", sa.Numeric(18, 2), nullable=False),
    )
    op.create_index("ix_gateway_settlement_items_settlement_id", "gateway_settlement_items", ["settlement_id"])


def downgrade():
    op.drop_table("gateway_settlement_items")
    op.drop_table("gateway_settlements")
