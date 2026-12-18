"""Track settlement polling and statement matches."""
import sqlalchemy as sa
from alembic import op

revision = "b8264d5ab953"
down_revision = "s4e5t6t7l8e9"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("gateway_payment_orders", sa.Column("settlement_checked_at", sa.DateTime(timezone=True)))
    op.create_index("ix_gateway_payment_orders_settlement_checked_at", "gateway_payment_orders", ["settlement_checked_at"])
    op.create_table(
        "gateway_bank_settlement_matches",
        sa.Column("settlement_id", sa.Integer(), sa.ForeignKey("gateway_settlements.id"), primary_key=True),
        sa.Column("utr", sa.String(100), nullable=False),
        sa.Column("amount", sa.Numeric(18, 2), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("credited_on", sa.Date(), nullable=False),
        sa.Column("matched_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("matched_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade():
    op.drop_table("gateway_bank_settlement_matches")
    op.drop_index("ix_gateway_payment_orders_settlement_checked_at", table_name="gateway_payment_orders")
    op.drop_column("gateway_payment_orders", "settlement_checked_at")
