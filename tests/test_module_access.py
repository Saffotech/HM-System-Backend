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
    revoke_user_grant,
    set_hospital_modules,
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
