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


def _column_names(table: str) -> set[str]:
    bind = op.get_bind()
    return {column["name"] for column in sa.inspect(bind).get_columns(table)}


def _index_names(table: str) -> set[str]:
    bind = op.get_bind()
    return {index["name"] for index in sa.inspect(bind).get_indexes(table)}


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
    # Startup schema repair can create this index before Alembic reaches this revision.
    if "uq_user_module_one_selected" not in _index_names("user_module_department_assignments"):
        op.create_index(
            "uq_user_module_one_selected",
            "user_module_department_assignments",
            ["user_id", "module_key"],
            unique=True,
            postgresql_where=sa.text("is_selected IS TRUE"),
            sqlite_where=sa.text("is_selected = 1"),
        )
    # main.ensure_user_refresh_nonce adds these columns when the API starts, so a
    # later upgrade must not fail with DuplicateColumn.
    user_columns = _column_names("users")
    if "refresh_nonce" not in user_columns:
        op.add_column("users", sa.Column("refresh_nonce", sa.String(length=64), nullable=True))
    if "refresh_previous_nonce" not in user_columns:
        op.add_column("users", sa.Column("refresh_previous_nonce", sa.String(length=64), nullable=True))
    if "refresh_rotated_at" not in user_columns:
        op.add_column("users", sa.Column("refresh_rotated_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    user_columns = _column_names("users")
    if "refresh_rotated_at" in user_columns:
        op.drop_column("users", "refresh_rotated_at")
    if "refresh_previous_nonce" in user_columns:
        op.drop_column("users", "refresh_previous_nonce")
    if "refresh_nonce" in user_columns:
        op.drop_column("users", "refresh_nonce")
    if "uq_user_module_one_selected" in _index_names("user_module_department_assignments"):
        op.drop_index("uq_user_module_one_selected", table_name="user_module_department_assignments")
