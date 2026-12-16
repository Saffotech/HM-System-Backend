"""Simplify IPD claim status and store a rejection reason.

Revision ID: t4u5v6w7x8y9
Revises: s3t4u5v6w7x8
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "t4u5v6w7x8y9"
down_revision: Union[str, Sequence[str], None] = "s3t4u5v6w7x8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    columns = {column["name"] for column in sa.inspect(bind).get_columns("ipd_insurance_claims")}
    if "rejection_reason" not in columns:
        op.add_column(
            "ipd_insurance_claims",
            sa.Column("rejection_reason", sa.Text(), nullable=True),
        )
    op.execute(
        """
        UPDATE ipd_insurance_claims
        SET claim_status = 'pending'
        WHERE lower(claim_status) = 'under_review'
        """
    )
    op.execute(
        """
        UPDATE ipd_insurance_claims
        SET claim_status = 'approved'
        WHERE lower(claim_status) IN ('partially_approved', 'settled', 'approved')
          AND COALESCE(approved_amount, 0) > 0
        """
    )
    op.execute(
        """
        UPDATE ipd_insurance_claims
        SET claim_status = 'pending',
            approved_amount = 0
        WHERE lower(claim_status) IN ('partially_approved', 'settled')
          AND COALESCE(approved_amount, 0) <= 0
          AND (
            insurance_payments IS NULL
            OR insurance_payments = '[]'::jsonb
          )
        """
    )


def downgrade() -> None:
    op.drop_column("ipd_insurance_claims", "rejection_reason")
