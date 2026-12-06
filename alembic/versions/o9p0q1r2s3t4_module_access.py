"""Hospital module switches and per-person extra desks.

Revision ID: o9p0q1r2s3t4
Revises: n8o9p0q1r2s3
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "o9p0q1r2s3t4"
down_revision: Union[str, Sequence[str], None] = "n8o9p0q1r2s3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    tables = set(sa.inspect(bind).get_table_names())
    if "tenant_module_settings" not in tables:
        op.create_table(
            "tenant_module_settings",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("tenant_id", sa.Integer(), sa.ForeignKey("tenants.id"), nullable=False),
            sa.Column("module_key", sa.String(length=32), nullable=False),
            sa.Column("is_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("tenant_id", "module_key", name="uq_tenant_module_settings"),
        )
        op.create_index("ix_tenant_module_settings_tenant_id", "tenant_module_settings", ["tenant_id"])
    if "user_module_grants" not in tables:
        op.create_table(
            "user_module_grants",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("tenant_id", sa.Integer(), sa.ForeignKey("tenants.id"), nullable=False),
            sa.Column("module_key", sa.String(length=32), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("user_id", "module_key", name="uq_user_module_grants"),
        )
        op.create_index("ix_user_module_grants_user_id", "user_module_grants", ["user_id"])
        op.create_index("ix_user_module_grants_tenant_id", "user_module_grants", ["tenant_id"])


def downgrade() -> None:
    bind = op.get_bind()
    tables = set(sa.inspect(bind).get_table_names())
    if "user_module_grants" in tables:
        op.drop_index("ix_user_module_grants_tenant_id", table_name="user_module_grants")
        op.drop_index("ix_user_module_grants_user_id", table_name="user_module_grants")
        op.drop_table("user_module_grants")
    if "tenant_module_settings" in tables:
        op.drop_index("ix_tenant_module_settings_tenant_id", table_name="tenant_module_settings")
        op.drop_table("tenant_module_settings")
