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

from Models.module_access import TenantModuleSetting, UserModuleGrant  # noqa: E402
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
    set_hospital_modules,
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
    person = db.query(User).one()
    access = resolve_access(db, person)
    assert access["primary_role"] == "lab_technician"
    assert access["primary_module"] == "lab"
    assert access["grants"] == []
    assert [item["key"] for item in access["allowed_modules"]] == ["lab"]
    assert access["allowed_modules"][0]["source"] == "primary"
    assert access["permissions"] == ["lab:view"]


def test_grant_adds_the_other_desks_permissions(db):
    person = db.query(User).one()
    replace_user_grants(db, person, ["opd", "doctor", "lab"])
    db.commit()
    access = resolve_access(db, person)
    assert access["grants"] == ["opd", "doctor"]
    assert [item["source"] for item in access["allowed_modules"]] == ["primary", "grant", "grant"]
    assert "doctor:view" in access["permissions"]
    assert "lab:view" in access["permissions"]


def test_unknown_module_is_rejected(db):
    person = db.query(User).one()
    with pytest.raises(HTTPException) as caught:
        replace_user_grants(db, person, ["hospital_admin"])
    assert caught.value.status_code == 422


def test_disabled_hospital_module_blocks_and_revokes_grants(db):
    person = db.query(User).one()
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
    person = db.query(User).one()
    set_hospital_modules(db, person.tenant_id, [{"key": "lab", "enabled": False}])
    db.commit()
    access = resolve_access(db, person)
    assert access["primary_module"] is None
    assert access["allowed_modules"] == []
    assert access["permissions"] == []
    assert person.is_active is True
