"""One selected department per module, and rotating refresh tokens.

Revision ID: s3t4u5v6w7x8
Revises: r2s3t4u5v6w7
Create Date: 2026-12-09

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "s3t4u5v6w7x8"
down_revision: Union[str, Sequence[str], None] = "r2s3t4u5v6w7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        UPDATE user_module_department_assignments AS row
        SET is_selected = FALSE
        WHERE row.is_selected IS TRUE
          AND row.id <> (
            SELECT MIN(other.id)
            FROM user_module_department_assignments AS other
            WHERE other.user_id = row.user_id
              AND other.module_key = row.module_key
              AND other.is_selected IS TRUE
          )
        """
    )
    op.create_index(
        "uq_user_module_one_selected",
        "user_module_department_assignments",
        ["user_id", "module_key"],
        unique=True,
        postgresql_where=sa.text("is_selected IS TRUE"),
        sqlite_where=sa.text("is_selected = 1"),
    )
    op.add_column("users", sa.Column("refresh_nonce", sa.String(length=64), nullable=True))
    op.add_column("users", sa.Column("refresh_previous_nonce", sa.String(length=64), nullable=True))
    op.add_column("users", sa.Column("refresh_rotated_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "refresh_rotated_at")
    op.drop_column("users", "refresh_previous_nonce")
    op.drop_column("users", "refresh_nonce")
    op.drop_index("uq_user_module_one_selected", table_name="user_module_department_assignments")
