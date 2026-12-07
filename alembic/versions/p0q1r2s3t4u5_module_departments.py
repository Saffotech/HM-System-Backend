"""module department assignments

Revision ID: p0q1r2s3t4u5
Revises: o9p0q1r2s3t4
Create Date: 2026-12-07

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "p0q1r2s3t4u5"
down_revision: Union[str, Sequence[str], None] = "o9p0q1r2s3t4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "user_module_department_assignments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("tenant_id", sa.Integer(), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("module_key", sa.String(length=32), nullable=False),
        sa.Column("department_id", sa.Integer(), sa.ForeignKey("departments.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "module_key", "department_id", name="uq_user_module_department"),
    )
    op.create_index("ix_user_module_department_user", "user_module_department_assignments", ["user_id"])
    op.create_index("ix_user_module_department_tenant", "user_module_department_assignments", ["tenant_id"])
    op.create_index("ix_user_module_department_dept", "user_module_department_assignments", ["department_id"])
    op.execute(
        """
        INSERT INTO user_module_department_assignments
            (user_id, tenant_id, module_key, department_id, created_at, updated_at)
        SELECT u.id, u.tenant_id,
               CASE r.name WHEN 'doctor' THEN 'doctor' ELSE 'lab' END,
               u.department_id, NOW(), NOW()
        FROM users u
        JOIN roles r ON r.id = u.role_id
        JOIN departments d ON d.id = u.department_id AND d.tenant_id = u.tenant_id
        WHERE u.deleted_at IS NULL
          AND u.department_id IS NOT NULL
          AND (
                (r.name = 'doctor' AND d.kind = 'doctor')
             OR (r.name = 'lab_technician' AND d.kind = 'lab')
          )
        """
    )


def downgrade() -> None:
    op.drop_index("ix_user_module_department_dept", table_name="user_module_department_assignments")
    op.drop_index("ix_user_module_department_tenant", table_name="user_module_department_assignments")
    op.drop_index("ix_user_module_department_user", table_name="user_module_department_assignments")
    op.drop_table("user_module_department_assignments")
