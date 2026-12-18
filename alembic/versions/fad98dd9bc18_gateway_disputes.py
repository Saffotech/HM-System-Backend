"""Store signed Cashfree dispute notifications."""
from alembic import op
import sqlalchemy as sa

revision = "fad98dd9bc18"
down_revision = "b8264d5ab953"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "gateway_disputes",
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("gateway_payment_orders.id"), primary_key=True),
        sa.Column("provider_dispute_id", sa.String(80), primary_key=True),
        sa.Column("amount", sa.Numeric(18, 2), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("status", sa.String(80), nullable=False),
        sa.Column("dispute_type", sa.String(80), nullable=False),
        sa.Column("reason", sa.String(500)),
        sa.Column("action_on", sa.String(40)),
        sa.Column("respond_by", sa.DateTime(timezone=True)),
        sa.Column("provider_updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("closed", sa.Boolean(), nullable=False),
    )


def downgrade():
    op.drop_table("gateway_disputes")
