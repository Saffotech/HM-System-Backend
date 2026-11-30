"""Merge patient profile and document email heads.

Revision ID: l6m7n8o9p0q1
Revises: k5l6m7n8o9p0, g4h5i6j7k8l9
"""
from typing import Sequence, Union

revision: str = "l6m7n8o9p0q1"
down_revision: Union[str, Sequence[str], None] = ("k5l6m7n8o9p0", "g4h5i6j7k8l9")
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
