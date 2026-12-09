from sqlalchemy import Column, Integer, String, Boolean, Date, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from database import Base
from datetime import datetime
from zoneinfo import ZoneInfo

class User(Base):
    __tablename__ = "users"

    id              = Column(Integer, primary_key=True, index=True)
    first_name      = Column(String, nullable=False)
    last_name       = Column(String, nullable=True)
    username        = Column(String, nullable=True)
    email           = Column(String, unique=True, nullable=False, index=True)
    password        = Column(String, nullable=False)
    # RBAC — role_id replaces role string
    role_id         = Column(Integer, ForeignKey("roles.id"), nullable=True)
    role_obj        = relationship("Role")
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    tenant = relationship("Tenant")
    token_version = Column(Integer, nullable=False, default=0, server_default="0")
    refresh_nonce = Column(String(64), nullable=True)
    refresh_previous_nonce = Column(String(64), nullable=True)
    refresh_rotated_at = Column(DateTime(timezone=True), nullable=True)

    department_id = Column(
        Integer,
        ForeignKey("departments.id"),
        nullable=True
    )

    department = relationship("Department")
    doctor_profile = relationship(
        "DoctorProfile",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    nurse_profile = relationship(
        "NurseProfile",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    receptionist_profile = relationship(
        "ReceptionistProfile",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    lab_technician_profile = relationship(
        "LabTechnicianProfile",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    opd_billing_profile = relationship(
        "OpdBillingProfile",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    ipd_profile = relationship(
        "IpdProfile",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    pharmacist_profile = relationship(
        "PharmacistProfile",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    admin_profile = relationship(
        "AdminProfile",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    accountant_profile = relationship(
        "AccountantProfile",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    platform_admin_profile = relationship(
        "PlatformAdminProfile",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    crm_profile = relationship(
        "CrmProfile",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    legal_finance_profile = relationship(
        "LegalFinanceProfile",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    manager_profile = relationship(
        "ManagerProfile",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )

    specialization = Column(String(120), nullable=True)

    # profile
    gender          = Column(Integer, nullable=True)
    date_of_birth   = Column(Date, nullable=True)
    phone           = Column(String(20), nullable=True)
    phone_code      = Column(String(10), nullable=True)
    address         = Column(String, nullable=True)
    city            = Column(String(100), nullable=True)
    state           = Column(String(100), nullable=True)
    country         = Column(String(100), nullable=True)
    postal_code     = Column(String(20), nullable=True)
    emergency_contact_name = Column(String(120), nullable=True)
    emergency_contact_phone = Column(String(20), nullable=True)
    profile_picture = Column(String, nullable=True)

    # tracking
    last_login      = Column(DateTime(timezone=True), nullable=True)
    login_count     = Column(Integer, default=0)
    deleted_at      = Column(DateTime(timezone=True), nullable=True)
    is_active       = Column(Boolean, default=True)
    created_at      = Column(DateTime(timezone=True),
                        default=lambda: datetime.now(ZoneInfo("Asia/Kolkata")))

