"""active department per module

Revision ID: q1r2s3t4u5v6
Revises: p0q1r2s3t4u5
Create Date: 2026-12-07

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "q1r2s3t4u5v6"
down_revision: Union[str, Sequence[str], None] = "p0q1r2s3t4u5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "user_module_department_assignments",
        sa.Column("is_selected", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.execute(
        """
        UPDATE user_module_department_assignments AS row
        SET is_selected = TRUE
        WHERE row.id = (
            SELECT MIN(other.id)
            FROM user_module_department_assignments AS other
            WHERE other.user_id = row.user_id
              AND other.module_key = row.module_key
        )
        """
    )


def downgrade() -> None:
    op.drop_column("user_module_department_assignments", "is_selected")
