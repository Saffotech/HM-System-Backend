"""Module grants, hospital switches, and permission union."""
import importlib
import pkgutil
from datetime import date

import Models
import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

for module in pkgutil.iter_modules(Models.__path__):
    importlib.import_module("Models." + module.name)

from Models.department import Department  # noqa: E402
from Models.module_access import TenantModuleSetting, UserModuleDepartment, UserModuleGrant  # noqa: E402
from Models.role import (  # noqa: E402
    Permission,
    Role,
    RolePermission,
    TenantRolePermission,
    TenantRolePermissionState,
)
from Models.tenant import Tenant  # noqa: E402
from Models.user import User  # noqa: E402
from Services.module_access_service import (  # noqa: E402
    replace_user_grants,
    resolve_access,
    revoke_user_grant,
    set_hospital_modules,
    module_write_allowed,
    set_active_department,
    sync_department_assignments,
    sync_grants_for_role,
)
from hash import hash_password  # noqa: E402
from redis_client import cache_delete_prefix  # noqa: E402


@pytest.fixture()
def db():
    engine = create_engine("sqlite://")
    for table in (
        Tenant.__table__,
        Role.__table__,
        Permission.__table__,
        RolePermission.__table__,
        User.__table__,
        TenantModuleSetting.__table__,
        UserModuleGrant.__table__,
        Department.__table__,
        UserModuleDepartment.__table__,
        TenantRolePermissionState.__table__,
        TenantRolePermission.__table__,
    ):
        table.create(engine)
    session = sessionmaker(bind=engine)()
    today = date.today()
    hospital = Tenant(
        name="GreenLife",
        code="GL",
        hospital_type="General",
        plan="Standard",
        billing_cycle="Monthly",
        subscription_started_on=today,
        subscription_renews_on=today,
    )
    other = Tenant(
        name="Other",
        code="OT",
        hospital_type="General",
        plan="Standard",
        billing_cycle="Monthly",
        subscription_started_on=today,
        subscription_renews_on=today,
    )
    lab = Role(name="lab_technician", description="Lab")
    doctor = Role(name="doctor", description="Doctor")
    session.add_all([hospital, other, lab, doctor])
    session.flush()
    lab_perm = Permission(name="lab:view", description="Lab")
    doctor_perm = Permission(name="doctor:view", description="Doctor")
    session.add_all([lab_perm, doctor_perm])
    session.flush()
    session.add_all([
        RolePermission(role_id=lab.id, permission_id=lab_perm.id),
        RolePermission(role_id=doctor.id, permission_id=doctor_perm.id),
    ])
    person = User(
        first_name="Ananya",
        email="ananya@clinic.test",
        password=hash_password("password-1"),
        role_id=lab.id,
        tenant_id=hospital.id,
        is_active=True,
        token_version=0,
    )
    session.add(person)
    session.commit()
    person.role_obj = lab
    cache_delete_prefix("module-access:")
    yield session
    cache_delete_prefix("module-access:")
    session.close()


def test_primary_role_only_until_a_grant_exists(db):
    person = db.query(User).filter(User.email == "ananya@clinic.test").one()
    access = resolve_access(db, person)
    assert access["primary_role"] == "lab_technician"
    assert access["primary_module"] == "lab"
    assert access["grants"] == []
    assert [item["key"] for item in access["allowed_modules"]] == ["lab"]
    assert access["allowed_modules"][0]["source"] == "primary"
    assert access["permissions"] == ["lab:view"]


def test_grant_adds_the_other_desks_permissions(db):
    person = db.query(User).filter(User.email == "ananya@clinic.test").one()
    replace_user_grants(db, person, ["opd", "doctor", "lab"])
    db.commit()
    access = resolve_access(db, person)
    assert access["grants"] == ["opd", "doctor"]
    assert [item["source"] for item in access["allowed_modules"]] == ["primary", "grant", "grant"]
    assert "doctor:view" in access["permissions"]
    assert "lab:view" in access["permissions"]


def test_unknown_module_is_rejected(db):
    person = db.query(User).filter(User.email == "ananya@clinic.test").one()
    with pytest.raises(HTTPException) as caught:
        replace_user_grants(db, person, ["hospital_admin"])
    assert caught.value.status_code == 422


def test_disabled_hospital_module_blocks_and_revokes_grants(db):
    person = db.query(User).filter(User.email == "ananya@clinic.test").one()
    replace_user_grants(db, person, ["doctor"])
    db.commit()
    set_hospital_modules(db, person.tenant_id, [{"key": "doctor", "enabled": False}])
    db.commit()
    access = resolve_access(db, person)
    assert "doctor" not in access["grants"]
    assert db.query(UserModuleGrant).count() == 0
    with pytest.raises(HTTPException) as caught:
        replace_user_grants(db, person, ["doctor"])
    assert caught.value.status_code == 400


def test_turning_off_the_primary_desk_hides_it_without_deleting_the_account(db):
    person = db.query(User).filter(User.email == "ananya@clinic.test").one()
    set_hospital_modules(db, person.tenant_id, [{"key": "lab", "enabled": False}])
    db.commit()
    access = resolve_access(db, person)
    assert access["primary_module"] is None
    assert access["allowed_modules"] == []
    assert access["permissions"] == []
    assert person.is_active is True


def test_empty_list_clears_extra_desks(db):
    person = db.query(User).filter(User.email == "ananya@clinic.test").one()
    replace_user_grants(db, person, ["doctor", "doctor", " DOCTOR "])
    db.commit()
    assert resolve_access(db, person)["grants"] == ["doctor"]
    replace_user_grants(db, person, [])
    db.commit()
    assert resolve_access(db, person)["grants"] == []
    assert db.query(UserModuleGrant).count() == 0


def test_primary_desk_cannot_be_revoked(db):
    person = db.query(User).filter(User.email == "ananya@clinic.test").one()
    replace_user_grants(db, person, ["doctor"])
    db.commit()
    with pytest.raises(HTTPException) as caught:
        revoke_user_grant(db, person, "lab")
    assert caught.value.status_code == 400
    assert resolve_access(db, person)["grants"] == ["doctor"]
    with pytest.raises(HTTPException) as missing:
        revoke_user_grant(db, person, "nurse")
    assert missing.value.status_code == 404


def test_disabling_one_desk_keeps_the_other(db):
    person = db.query(User).filter(User.email == "ananya@clinic.test").one()
    replace_user_grants(db, person, ["doctor", "opd"])
    db.commit()
    set_hospital_modules(db, person.tenant_id, [{"key": "doctor", "enabled": False}])
    db.commit()
    access = resolve_access(db, person)
    assert access["grants"] == ["opd"]
    assert "doctor:view" not in access["permissions"]
    assert access["primary_module"] == "lab"


def test_one_hospital_cannot_turn_off_another_hospitals_desk(db):
    person = db.query(User).filter(User.email == "ananya@clinic.test").one()
    other = db.query(Tenant).filter(Tenant.code == "OT").one()
    doctor = db.query(Role).filter(Role.name == "doctor").one()
    outsider = User(
        first_name="Other",
        email="other@clinic.test",
        password=hash_password("password-1"),
        role_id=doctor.id,
        tenant_id=other.id,
        is_active=True,
        token_version=0,
    )
    db.add(outsider)
    db.commit()
    outsider.role_obj = doctor
    set_hospital_modules(db, person.tenant_id, [{"key": "doctor", "enabled": False}])
    db.commit()
    access = resolve_access(db, outsider)
    assert access["primary_module"] == "doctor"
    assert "doctor:view" in access["permissions"]


def test_cached_access_follows_a_role_change(db, monkeypatch):
    person = db.query(User).filter(User.email == "ananya@clinic.test").one()
    store = {}

    def fake_get(key):
        return store.get(key)

    def fake_set(key, value, ttl):
        store[key] = value
        return True

    monkeypatch.setattr("redis_client.cache_get_json", fake_get)
    monkeypatch.setattr("redis_client.cache_set_json", fake_set)
    monkeypatch.setattr("redis_client.cache_delete", lambda key: store.pop(key, None))
    first = resolve_access(db, person)
    assert first["primary_module"] == "lab"
    doctor = db.query(Role).filter(Role.name == "doctor").one()
    person.role_id = doctor.id
    person.role_obj = doctor
    sync_grants_for_role(db, person)
    second = resolve_access(db, person)
    assert second["primary_role"] == "doctor"
    assert second["primary_module"] == "doctor"
    assert "doctor:view" in second["permissions"]
    assert "lab:view" not in second["permissions"]


def test_departments_follow_module_and_hospital(db):
    from Models.department import Department
    from Services.module_access_service import access_payload, hospital_catalog

    hospital = db.query(Tenant).filter(Tenant.code == "GL").one()
    other = db.query(Tenant).filter(Tenant.code == "OT").one()
    db.add_all([
        Department(tenant_id=hospital.id, name="Cardiology", code="CARD", kind="doctor", is_active=True),
        Department(tenant_id=hospital.id, name="Closed Unit", code="OLD", kind="doctor", is_active=False),
        Department(tenant_id=hospital.id, name="Laboratory", code="LAB", kind="lab", is_active=True),
        Department(tenant_id=other.id, name="Other Cardiology", code="OC", kind="doctor", is_active=True),
    ])
    db.commit()
    catalog = {item["key"]: item for item in hospital_catalog(db, hospital.id)}
    assert catalog["doctor"]["needs_department"] is True
    assert catalog["doctor"]["department_kind"] == "doctor"
    assert catalog["lab"]["department_kind"] == "lab"
    assert catalog["opd"]["needs_department"] is False
    assert catalog["nurse"]["department_kind"] is None
    person = db.query(User).filter(User.email == "ananya@clinic.test").one()
    cardio = db.query(Department).filter(Department.code == "CARD").one()
    person.department = cardio
    payload = access_payload(db, person)
    assert payload["department"]["name"] == "Cardiology"
    assert payload["department"]["kind"] == "doctor"
    assert {row["name"] for row in payload["departments"]} == {"Cardiology", "Laboratory"}


def test_other_module_profile_shows_primary_job_and_extra_desk(db, monkeypatch):
    from datetime import date

    from Schemas.opd_billing_profile_schema import (
        AddressInfo,
        EmergencyContactInfo,
        OpdBillingProfileResponse,
    )
    from Services.module_access_service import primary_profile_view, stamp_primary_profile

    person = db.query(User).filter(User.email == "ananya@clinic.test").one()
    replace_user_grants(db, person, ["opd"])
    db.commit()

    class PrimaryJob:
        employee_id = "SC-1002"
        joining_date = date(2024, 6, 1)
        qualification = "BSc"
        experience_years = 4
        bio = "Lab desk"
        languages = ["English"]
        shift_name = "Morning"
        shift_start_time = "08:00"
        shift_end_time = "16:00"

    monkeypatch.setattr(
        "Services.module_access_service._primary_profile_row",
        lambda user, attr: PrimaryJob(),
    )
    view = primary_profile_view(db, person)
    assert view["role_display"] == "Lab Technician · Primary"
    assert view["extra_modules"] == [{"key": "opd", "label": "OPD"}]
    assert view["employee_id"] == "SC-1002"
    assert view["joining_date"] == date(2024, 6, 1)

    screen = OpdBillingProfileResponse(
        user_id=person.id,
        first_name="Ananya",
        last_name=None,
        email="ananya@example.com",
        address=AddressInfo(),
        emergency_contact=EmergencyContactInfo(),
        employee_id=None,
        joining_date=None,
        shift=None,
    )
    stamped = stamp_primary_profile(db, person, screen)
    assert stamped.role_display == "Lab Technician · Primary"
    assert stamped.extra_modules[0]["label"] == "OPD"
    assert stamped.employee_id == "SC-1002"
    assert stamped.joining_date == date(2024, 6, 1)
    assert stamped.shift.name == "Morning"
    assert stamped.shift.start_time == "08:00"


def test_module_department_is_saved_without_changing_the_person(db):
    from Services.lab_department_helpers import require_lab_tech_department_id
    from Services.module_access_service import access_payload
    from Services.opd_helpers import get_doctor_in_department

    person = db.query(User).filter(User.email == "ananya@clinic.test").one()
    hospital_id = person.tenant_id
    other = db.query(Tenant).filter(Tenant.code == "OT").one()
    cardio = Department(tenant_id=hospital_id, name="Cardiology", code="CARD", kind="doctor", is_active=True)
    laboratory = Department(tenant_id=hospital_id, name="Laboratory", code="LAB", kind="lab", is_active=True)
    closed = Department(tenant_id=hospital_id, name="Old Lab", code="OLD", kind="lab", is_active=False)
    foreign = Department(tenant_id=other.id, name="Other Cardio", code="OC", kind="doctor", is_active=True)
    db.add_all([cardio, laboratory, closed, foreign])
    db.flush()
    person.department_id = laboratory.id
    replace_user_grants(db, person, ["doctor"])
    sync_department_assignments(
        db,
        person,
        {"lab", "doctor"},
        {"doctor": [cardio.id], "lab": [laboratory.id]},
    )
    db.commit()
    db.refresh(person)
    assert person.department_id == laboratory.id
    payload = access_payload(db, person)
    assert payload["department_assignments"]["doctor"][0]["name"] == "Cardiology"
    assert payload["department_assignments"]["lab"][0]["code"] == "LAB"
    from Services.module_access_service import view_department_ids

    from Services.opd_helpers import list_doctors_in_department

    assert view_department_ids(db, person, "doctor") == [cardio.id]
    assert get_doctor_in_department(db, person.id, cardio.id).id == person.id
    _, listed = list_doctors_in_department(db, cardio.id)
    assert person.id in {doctor.id for doctor in listed}
    from Services.module_access_service import clinician_available, clinician_label

    assert module_write_allowed(db, person, "doctor") is True
    assert access_payload(db, person)["active_departments"]["doctor"]["mode"] == "edit"
    assert clinician_available(db, person.id, "doctor", cardio.id) is True
    assert clinician_label(db, person, "doctor", cardio.id).startswith("Dr. ")
    assert require_lab_tech_department_id(person) == laboratory.id

    with pytest.raises(HTTPException):
        sync_department_assignments(db, person, {"lab", "doctor"}, {"doctor": [laboratory.id]})
    with pytest.raises(HTTPException):
        sync_department_assignments(db, person, {"lab", "doctor"}, {"lab": [closed.id]})
    with pytest.raises(HTTPException):
        sync_department_assignments(db, person, {"lab", "doctor"}, {"doctor": [foreign.id]})
    with pytest.raises(HTTPException):
        sync_department_assignments(db, person, {"lab"}, {"doctor": [cardio.id]})

    revoke_user_grant(db, person, "doctor")
    db.commit()
    assert clinician_available(db, person.id, "doctor", cardio.id) is False
    assert clinician_label(db, person, "doctor", cardio.id) == "Doctor not available"
    assert "doctor" not in access_payload(db, person)["department_assignments"]
    assert "doctor" not in access_payload(db, person)["active_departments"]


def test_active_department_switches_without_changing_assignments(db):
    from Services.lab_department_helpers import require_lab_tech_department_id
    from Services.module_access_service import access_payload

    person = db.query(User).filter(User.email == "ananya@clinic.test").one()
    hospital_id = person.tenant_id
    lab_a = Department(tenant_id=hospital_id, name="Laboratory", code="LAB", kind="lab", is_active=True)
    lab_b = Department(tenant_id=hospital_id, name="Radiology", code="RAD", kind="lab", is_active=True)
    db.add_all([lab_a, lab_b])
    db.flush()
    general = person.department_id
    sync_department_assignments(db, person, {"lab"}, {"lab": [lab_a.id, lab_b.id]})
    db.commit()
    assert require_lab_tech_department_id(person) == lab_a.id
    set_active_department(db, person, "lab", lab_b.id)
    db.commit()
    db.refresh(person)
    assert person.department_id == general
    assert require_lab_tech_department_id(person) == lab_b.id
    payload = access_payload(db, person)
    assert payload["active_departments"]["lab"]["id"] == lab_b.id
    assert payload["active_departments"]["lab"]["mode"] == "edit"
    assert [item["id"] for item in payload["department_assignments"]["lab"]] == [lab_a.id, lab_b.id]
    from Services.module_access_service import view_department_ids

    assert view_department_ids(db, person, "lab") == [lab_b.id]
    assert view_department_ids(db, person, "doctor") == []
    assert module_write_allowed(db, person, "doctor") is False
    with pytest.raises(HTTPException):
        set_active_department(db, person, "lab", 999999)


def test_primary_doctor_is_limited_to_the_selected_department(db):
    from Models.opd_billing import Appointment, AppointmentStatus
    from Services.doctor_appointment_service import _doctor_appointments_query
    from Services.module_access_service import granted_department_id, view_department_ids
    from datetime import datetime, timezone

    person = db.query(User).filter(User.email == "ananya@clinic.test").one()
    doctor = db.query(Role).filter(Role.name == "doctor").one()
    person.role_id = doctor.id
    person.role_obj = doctor
    cardio = Department(tenant_id=person.tenant_id, name="Cardiology", code="CARD", kind="doctor", is_active=True)
    derma = Department(tenant_id=person.tenant_id, name="Dermatology", code="DERM", kind="doctor", is_active=True)
    db.add_all([cardio, derma])
    db.flush()
    person.department_id = cardio.id
    Appointment.__table__.create(db.get_bind(), checkfirst=True)
    sync_department_assignments(db, person, {"doctor"}, {"doctor": [cardio.id, derma.id]})
    set_active_department(db, person, "doctor", derma.id)
    now = datetime.now(timezone.utc)
    db.add_all([
        Appointment(
            tenant_id=person.tenant_id, appointment_uid="CARD", patient_id=1,
            doctor_id=person.id, department_id=cardio.id, scheduled_at=now, status=AppointmentStatus.scheduled,
        ),
        Appointment(
            tenant_id=person.tenant_id, appointment_uid="DERM", patient_id=2,
            doctor_id=person.id, department_id=derma.id, scheduled_at=now, status=AppointmentStatus.scheduled,
        ),
    ])
    db.commit()
    assert view_department_ids(db, person, "doctor") == [derma.id]
    assert granted_department_id(db, person.id, "doctor", "doctor") == derma.id
    rows = _doctor_appointments_query(db, person.id).all()
    assert {row.appointment_uid for row in rows} == {"DERM"}


def test_doctor_grant_without_a_department_is_rejected(db):
    person = db.query(User).filter(User.email == "ananya@clinic.test").one()
    replace_user_grants(db, person, ["doctor"])
    with pytest.raises(HTTPException):
        sync_department_assignments(db, person, {"lab", "doctor"}, {"doctor": []})


def test_only_one_department_can_be_selected(db):
    from sqlalchemy.exc import IntegrityError

    person = db.query(User).filter(User.email == "ananya@clinic.test").one()
    lab_a = Department(tenant_id=person.tenant_id, name="Laboratory", code="LAB", kind="lab", is_active=True)
    lab_b = Department(tenant_id=person.tenant_id, name="Radiology", code="RAD", kind="lab", is_active=True)
    db.add_all([lab_a, lab_b])
    db.flush()
    sync_department_assignments(db, person, {"lab"}, {"lab": [lab_a.id, lab_b.id]})
    db.commit()
    rows = db.query(UserModuleDepartment).filter_by(user_id=person.id, module_key="lab").all()
    for row in rows:
        row.is_selected = True
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_used_refresh_token_is_rejected(db):
    from datetime import datetime, timedelta, timezone

    from jwt_token import create_refresh_token, decode_refresh_token
    from Routers.auth import _rotate_refresh_nonce

    person = db.query(User).filter(User.email == "ananya@clinic.test").one()
    person.refresh_nonce = "current-jti"
    person.token_version = 0
    db.commit()
    token = create_refresh_token(person.id, 0, "current-jti", int(datetime.now(timezone.utc).timestamp()) + 3600)
    assert decode_refresh_token(token)["jti"] == "current-jti"
    new_jti = _rotate_refresh_nonce(db, person, "current-jti")
    assert new_jti != "current-jti"
    with pytest.raises(HTTPException):
        _rotate_refresh_nonce(db, person, "current-jti")
    db.refresh(person)
    assert int(person.token_version or 0) == 0
    person.refresh_rotated_at = datetime.now(timezone.utc) - timedelta(seconds=30)
    db.commit()
    with pytest.raises(HTTPException):
        _rotate_refresh_nonce(db, person, "current-jti")
    db.refresh(person)
    assert int(person.token_version or 0) == 1


def test_pharmacy_path_requires_the_pharmacy_module():
    from dependencies import module_for_path

    assert module_for_path("/pharmacy/medicines") == "pharmacy"
    assert module_for_path("/auth/login") is None
    assert module_for_path("/lab-tests") == "doctor"
    assert module_for_path("/lab/orders") == "lab"
