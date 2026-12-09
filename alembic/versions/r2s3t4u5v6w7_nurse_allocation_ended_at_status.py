"""Add missing nurse allocation lifecycle columns.

Revision ID: r2s3t4u5v6w7
Revises: q1r2s3t4u5v6

The earlier revision 282ce03aff1f is already recorded on some databases
without these columns. This upgrade adds them only when they are absent.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "r2s3t4u5v6w7"
down_revision: Union[str, Sequence[str], None] = "q1r2s3t4u5v6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "nurse_shift_bed_allocations" not in inspector.get_table_names():
        return

    columns = {column["name"] for column in inspector.get_columns("nurse_shift_bed_allocations")}
    if "ended_at" not in columns:
        op.add_column(
            "nurse_shift_bed_allocations",
            sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        )
    if "status" not in columns:
        op.add_column(
            "nurse_shift_bed_allocations",
            sa.Column("status", sa.String(length=20), nullable=True, server_default="active"),
        )
        op.execute(
            sa.text(
                """
                UPDATE nurse_shift_bed_allocations
                SET status = CASE
                    WHEN is_active IS TRUE THEN 'active'
                    ELSE 'deactivated'
                END
                WHERE status IS NULL
                """
            )
        )
        op.alter_column(
            "nurse_shift_bed_allocations",
            "status",
            existing_type=sa.String(length=20),
            nullable=False,
        )

    indexes = {index["name"] for index in inspector.get_indexes("nurse_shift_bed_allocations")}
    if "ix_nurse_shift_bed_allocations_ended_at" not in indexes:
        op.create_index(
            "ix_nurse_shift_bed_allocations_ended_at",
            "nurse_shift_bed_allocations",
            ["ended_at"],
            unique=False,
        )
    if "ix_nurse_shift_bed_allocations_status" not in indexes:
        op.create_index(
            "ix_nurse_shift_bed_allocations_status",
            "nurse_shift_bed_allocations",
            ["status"],
            unique=False,
        )


def downgrade() -> None:
    # Leave the columns. A database that already had them from 282ce03aff1f
    # must not lose them when this repair revision is reversed.
    return
