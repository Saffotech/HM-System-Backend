"""
Shared Patient Master — create/lookup demographics only.

Does NOT create OPD visits, appointments, tokens, or bills.
OPD and IPD both use this for the hospital Patient record (UHID).
"""
import secrets
import string
from typing import Optional, Protocol

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from Models.patient import Patient, RegistrationSource, registration_source_value
from Models.role import Role
from Models.user import User
from Schemas.patient_schema import PatientOut, gender_code_to_label
from Services import opd_helpers as h
from hash import hash_password


class PatientDemographics(Protocol):
    first_name: str
    phone: str
    last_name: Optional[str]
    gender: Optional[int]
    blood_group: Optional[str]
    date_of_birth: Optional[object]
    address: Optional[str]
    state: Optional[str]
    aadhaar_number: Optional[str]
    email: Optional[str]
    emergency_contact_name: Optional[str]
    emergency_contact_phone: Optional[str]
    allergies: Optional[str]
    insurance_policy_no: Optional[str]


def patient_to_model(
    data: PatientDemographics,
    patient_uid: str,
    registered_by: int,
    registration_source: str | RegistrationSource = RegistrationSource.OPD,
) -> Patient:
    return Patient(
        patient_uid=patient_uid,
        first_name=data.first_name,
        last_name=data.last_name,
        date_of_birth=data.date_of_birth,
        gender=gender_code_to_label(data.gender),
        blood_group=data.blood_group,
        phone=data.phone,
        email=data.email,
        address=data.address,
        state=data.state,
        aadhaar_number=data.aadhaar_number,
        emergency_contact_name=data.emergency_contact_name,
        emergency_contact_phone=data.emergency_contact_phone,
        allergies=data.allergies,
        insurance_policy_no=data.insurance_policy_no,
        registered_by=registered_by,
        registration_source=registration_source_value(registration_source),
    )


def _ensure_aadhaar_unique(db: Session, aadhaar: str) -> None:
    existing = (
        db.query(Patient)
        .filter(
            Patient.aadhaar_number == aadhaar,
            Patient.is_active.is_(True),
        )
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=409,
            detail=f"Patient with this Aadhaar already exists. UID: {existing.patient_uid}",
        )


def create_patient_record(
    db: Session,
    data: PatientDemographics,
    registered_by: int,
    *,
    registration_source: str | RegistrationSource = RegistrationSource.OPD,
    require_aadhaar: bool = True,
    commit: bool = True,
) -> Patient:
    """
    Create a Patient master row only (UHID + demographics).

    When commit=False the caller owns the transaction (e.g. OPD register+visit).
    """
    aadhaar_raw = getattr(data, "aadhaar_number", None)
    if require_aadhaar and not aadhaar_raw:
        raise HTTPException(status_code=422, detail="Aadhaar number is required")

    if aadhaar_raw:
        aadhaar = h.normalize_aadhaar(aadhaar_raw)
        _ensure_aadhaar_unique(db, aadhaar)
        if hasattr(data, "model_copy"):
            data = data.model_copy(update={"aadhaar_number": aadhaar})
        else:
            # Plain objects / Protocol — set attribute if mutable
            try:
                data.aadhaar_number = aadhaar  # type: ignore[attr-defined]
            except Exception:
                pass

    patient = patient_to_model(
        data,
        h.next_patient_uid(db),
        registered_by,
        registration_source=registration_source,
    )
    db.add(patient)
    db.flush()

    if commit:
        db.commit()
        db.refresh(patient)

    return patient


def initial_password() -> str:
    """10-character password with an uppercase letter, a lowercase letter, and a digit."""
    alphabet = string.ascii_uppercase + string.ascii_lowercase + string.digits
    while True:
        password = "".join(secrets.choice(alphabet) for _ in range(10))
        if (
            any(char.isupper() for char in password)
            and any(char.islower() for char in password)
            and any(char.isdigit() for char in password)
        ):
            return password


def _patient_role(db: Session) -> Role:
    role = db.query(Role).filter(Role.name == "patient").first()
    if role is None:
        role = Role(name="patient", description="Hospital patient login")
        db.add(role)
        db.flush()
    return role


def open_patient_login(
    db: Session,
    patient: Patient,
    registered_by: int,
    *,
    require_email: bool,
) -> tuple[str, str] | None:
    """Create the patient portal login. Returns None when no email is required and none was given.

    An email that already belongs to any user is rejected. The existing password is not changed.
    """
    email = (patient.email or "").strip().lower()
    if not email:
        if require_email:
            raise HTTPException(status_code=422, detail="Email is required so the patient can sign in later.")
        return None
    taken = (
        db.query(User)
        .execution_options(include_all_tenants=True)
        .filter(func.lower(User.email) == email)
        .first()
    )
    if taken:
        raise HTTPException(status_code=409, detail="This email already has a login.")
    registrar = db.query(User).filter(User.id == registered_by).first()
    password = initial_password()
    user = User(
        first_name=patient.first_name,
        last_name=patient.last_name,
        email=email,
        username=patient.patient_uid,
        password=hash_password(password),
        role_id=_patient_role(db).id,
        tenant_id=patient.tenant_id or (registrar.tenant_id if registrar else None),
        phone=(patient.phone or "")[-15:] or None,
        is_active=True,
    )
    db.add(user)
    db.flush()
    # Portal routes resolve the patient by this id. Without it, login succeeds
    # and GET /patient/me returns 404.
    patient.user_id = user.id
    return email, password


def register_patient_only(
    db: Session,
    data: PatientDemographics,
    registered_by: int,
) -> tuple[PatientOut, str, str]:
    """Public entry: patient master registration with no visit/bill side effects.

    Returns the patient, the portal login email, and the one-time password.
    Email and password are empty when no login was created.
    """
    patient = create_patient_record(
        db,
        data,
        registered_by,
        registration_source=RegistrationSource.IPD,
        require_aadhaar=True,
        commit=False,
    )
    login = open_patient_login(db, patient, registered_by, require_email=False)
    if login is not None:
        from Services.hospital_admin_email_service import queue_patient_registration_email

        queue_patient_registration_email(db, patient, email=login[0], initial_password=login[1])
    db.commit()
    from Services.hospital_admin_email_service import dispatch_admin_emails

    dispatch_admin_emails(db)
    db.refresh(patient)
    login_email, temporary_password = login if login is not None else ("", "")
    return PatientOut.model_validate(patient), login_email, temporary_password
