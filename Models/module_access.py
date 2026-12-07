"""Hospital module switches and extra module grants for one staff account."""
from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, UniqueConstraint

from database import Base


def _utcnow():
    return datetime.now(timezone.utc)


class TenantModuleSetting(Base):
    """A row exists only when a hospital has explicitly enabled or disabled a module."""

    __tablename__ = "tenant_module_settings"

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    module_key = Column(String(32), nullable=False)
    is_enabled = Column(Boolean, nullable=False, default=True)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)
    __table_args__ = (
        UniqueConstraint("tenant_id", "module_key", name="uq_tenant_module_settings"),
    )


class UserModuleDepartment(Base):
    """Department for one module. Does not change the person's general department."""

    __tablename__ = "user_module_department_assignments"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    module_key = Column(String(32), nullable=False)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=False, index=True)
    is_selected = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "module_key",
            "department_id",
            name="uq_user_module_department",
        ),
    )


class UserModuleGrant(Base):
    """Extra desk for one person. The primary role is not stored here."""

    __tablename__ = "user_module_grants"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    module_key = Column(String(32), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)
    __table_args__ = (
        UniqueConstraint("user_id", "module_key", name="uq_user_module_grants"),
    )
