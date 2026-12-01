"""Merge password-reset and document/patient heads into one head.

Revision ID: m7n8o9p0q1r2
Revises: i5j6k7l8m9n0, l6m7n8o9p0q1
"""
from typing import Sequence, Union

revision: str = "m7n8o9p0q1r2"
down_revision: Union[str, Sequence[str], None] = ("i5j6k7l8m9n0", "l6m7n8o9p0q1")
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
