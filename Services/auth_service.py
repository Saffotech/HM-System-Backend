from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from Models.department import Department
from Models.role import Role
from Models.tenant import Tenant
from Models.user import User
from Schemas.schemas import ChangePasswordRequest, PatientSelfRegister, UserCreate
from hash import hash_password, verify_password
from Services import audit_service
from Services.admin_users_service import _PROFILE_CREATE
from Services.employee_id_service import ensure_employee_id
from Services.lab_department_helpers import validate_lab_tech_department_id
from Services.role_policy import assert_can_assign_role, caller_role_name


def _email_unique_violation(exc: IntegrityError) -> bool:
    """True only for the users.email unique constraint, not other integrity failures."""
    orig = getattr(exc, "orig", None)
    diag = getattr(orig, "diag", None)
    name = (getattr(diag, "constraint_name", None) or "") if diag is not None else ""
    if name:
        return "email" in name.lower()
    text = str(orig or "")
    return "users.email" in text


def _patient_role(db: Session) -> Role:
    role = db.query(Role).filter(Role.name == "patient").first()
    if role is None:
        role = Role(name="patient", description="Hospital patient login")
        db.add(role)
        db.flush()
    return role


def register_patient_account(db: Session, data: PatientSelfRegister) -> dict:
    """Public signup. Creates the login and the same patients row the desk uses. No visit or bill."""
    email = str(data.email).strip().lower()
    existing = (
        db.query(User)
        .execution_options(include_all_tenants=True)
        .filter(func.lower(User.email) == email)
        .first()
    )
    if existing:
        raise HTTPException(status_code=409, detail="Email already registered")

    hospital = (
        db.query(Tenant)
        .filter(
            func.lower(Tenant.code) == data.hospital_code.strip().lower(),
            Tenant.is_active.is_(True),
        )
        .first()
    )
    if hospital is None:
        raise HTTPException(status_code=404, detail="Hospital not found")

    phone = "".join(ch for ch in data.phone if ch.isdigit())
    if len(phone) < 10:
        raise HTTPException(status_code=422, detail="Phone must be at least 10 digits")

    user = User(
        first_name=data.first_name.strip(),
        last_name=(data.last_name or "").strip() or None,
        email=email,
        phone=phone[-15:],
        password=hash_password(data.password),
        role_id=_patient_role(db).id,
        tenant_id=hospital.id,
        gender=data.gender,
        date_of_birth=data.date_of_birth,
    )
    try:
        db.add(user)
        db.flush()

        db.info["tenant_id"] = hospital.id
        from Services.patient_service import create_patient_record

        patient = create_patient_record(
            db,
            data.model_copy(update={"phone": phone[-15:], "email": email}),
            user.id,
            registration_source="OPD",
            require_aadhaar=True,
            commit=False,
        )
        patient.user_id = user.id
        user.username = patient.patient_uid
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if not _email_unique_violation(exc):
            raise
        raise HTTPException(status_code=409, detail="Email already registered") from None
    db.refresh(patient)
    return {
        "message": "Patient account created",
        "user_id": user.id,
        "patient_id": patient.id,
        "patient_uid": patient.patient_uid,
        "email": user.email,
        "hospital_code": hospital.code,
    }


def change_password(db: Session, user: User, data: ChangePasswordRequest) -> dict:
    """Change the signed-in user's own password.

    The token version moves forward, so every existing session (including
    this one) must sign in again with the new password.
    """
    if not verify_password(data.current_password, user.password):
        raise HTTPException(status_code=401, detail="Current password is incorrect")
    email = (user.email or "").strip().lower()
    if email and data.new_password.strip().lower() == email:
        raise HTTPException(
            status_code=422,
            detail="New password cannot be your email address.",
        )
    if data.current_password == data.new_password:
        raise HTTPException(status_code=422, detail="Choose a different password.")
    user.password = hash_password(data.new_password)
    user.token_version = int(user.token_version or 0) + 1
    from Services.hospital_admin_email_service import dispatch_admin_emails, queue_password_changed_email

    queue_password_changed_email(db, user)
    db.commit()
    dispatch_admin_emails(db)
    return {"message": "Password updated. Sign in again."}


def register_staff(db: Session, data: UserCreate, actor: User) -> dict:
    email = (data.email or "").strip().lower()
    existing = (
        db.query(User)
        .execution_options(include_all_tenants=True)
        .filter(func.lower(User.email) == email)
        .first()
    )
    if existing:
        raise HTTPException(status_code=409, detail="Email already registered")

    role = db.query(Role).filter(Role.id == data.role_id).first()
    if not role:
        raise HTTPException(status_code=404, detail=f"Role with id {data.role_id} not found")

    assert_can_assign_role(caller_role_name(actor), role.name)
    # Validate that the selected department exists and is active.
    if data.department_id is not None:
        department = (
            db.query(Department)
            .filter(
                Department.id == data.department_id,
                Department.is_active.is_(True),
            )
            .first()
        )

        if not department:
            raise HTTPException(
                status_code=400,
                detail="Selected department is inactive or does not exist.",
            )

    if role.name == "doctor" and not data.department_id:
        raise HTTPException(status_code=400, detail="department_id required for doctor")

    # Department required for doctors. Lab technicians should be LAB/RAD when set;
    # existing clients may omit it — lab APIs return 403 until admin assigns one.
    if role.name == "doctor":
        department_id = data.department_id
    elif role.name == "lab_technician":
        department_id = (
            validate_lab_tech_department_id(db, data.department_id)
            if data.department_id is not None
            else None
        )
    else:
        department_id = None

    new_user = User(
        first_name=data.first_name,
        last_name=data.last_name,
        email=email,
        password=hash_password(data.password),
        role_id=data.role_id,
        department_id=department_id,
        tenant_id=actor.tenant_id,
    )
    db.add(new_user)
    db.flush()

    create_profile = _PROFILE_CREATE.get(role.name)
    if create_profile:
        profile = create_profile(db, new_user.id)
        ensure_employee_id(db, new_user, profile)

    new_user.role_obj = role
    if data.module_keys:
        from Services.module_access_service import replace_user_grants

        replace_user_grants(db, new_user, data.module_keys)
    from Services.hospital_admin_email_service import dispatch_admin_emails, queue_employee_activation

    queue_employee_activation(db, new_user, data.password)
    db.commit()
    dispatch_admin_emails(db)
    db.refresh(new_user)
    if role.name == "doctor":
        from redis_client import invalidate_doctor_directory

        invalidate_doctor_directory(actor.tenant_id, new_user.department_id)

    audit_service.log_event(
        db,
        actor=actor,
        action="staff.register",
        resource_type="user",
        resource_id=new_user.id,
        summary=f"Registered {new_user.email} as {role.name}",
        details={"email": new_user.email, "role": role.name},
    )

    return {
        "message": "Staff registered successfully",
        "user_id": new_user.id,
        "email": new_user.email,
        "role": role.name,
    }
