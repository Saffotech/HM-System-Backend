"""Forgot-password codes: purpose and failed-attempt count.

Revision ID: n8o9p0q1r2s3
Revises: m7n8o9p0q1r2
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "n8o9p0q1r2s3"
down_revision: Union[str, Sequence[str], None] = "m7n8o9p0q1r2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    tables = set(sa.inspect(bind).get_table_names())
    if "password_reset_tokens" not in tables:
        return
    columns = {column["name"] for column in sa.inspect(bind).get_columns("password_reset_tokens")}
    if "purpose" not in columns:
        op.add_column(
            "password_reset_tokens",
            sa.Column("purpose", sa.String(length=16), nullable=False, server_default="otp"),
        )
    if "attempt_count" not in columns:
        op.add_column(
            "password_reset_tokens",
            sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        )


def downgrade() -> None:
    bind = op.get_bind()
    tables = set(sa.inspect(bind).get_table_names())
    if "password_reset_tokens" not in tables:
        return
    columns = {column["name"] for column in sa.inspect(bind).get_columns("password_reset_tokens")}
    if "attempt_count" in columns:
        op.drop_column("password_reset_tokens", "attempt_count")
    if "purpose" in columns:
        op.drop_column("password_reset_tokens", "purpose")
