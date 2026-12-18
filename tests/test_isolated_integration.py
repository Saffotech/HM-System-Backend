"""Authenticated flows against saffocare_pytest_isolated only.

Refuses to run if the connection is not that database.
"""
import os
import importlib
import pkgutil
from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

os.environ.setdefault("DISABLE_BACKGROUND_WORKERS", "1")

import Models

for module in pkgutil.iter_modules(Models.__path__):
    importlib.import_module("Models." + module.name)

from Models.department import Department
from Models.ipd import IpdAdmission, IpdInsuranceClaim
from Models.password_reset_token import PasswordResetToken
from Models.opd_billing import Bed, PaymentTransaction
from Models.opd_settings import OpdSettings
from Models.patient import OpdVisit, Patient
from Models.role import Permission, Role, RolePermission
from Models.tenant import Tenant
from Models.user import User
from Routers import admin_router, auth, crm_profile_router, departments_router, ipd, ipd_insurance_router, opd
from database import get_db
from hash import hash_password
from http_errors import register_exception_handlers
from jwt_token import create_access_token

ISOLATED_NAME = "saffocare_pytest_isolated"


def _isolated_url() -> str:
    from config import settings

    return settings.DATABASE_URL.rsplit("/", 1)[0] + "/" + ISOLATED_NAME


@pytest.fixture(scope="module")
def isolated():
    url = _isolated_url()
    if url.rsplit("/", 1)[-1] != ISOLATED_NAME:
        pytest.skip("refusing a database that is not the isolated test database")
    engine = create_engine(url)
    try:
        with engine.connect() as connection:
            name = connection.execute(text("SELECT current_database()")).scalar()
    except Exception as exc:
        pytest.skip(f"isolated postgres unavailable: {exc}")
    if name != ISOLATED_NAME:
        pytest.skip(f"connected to {name}, not {ISOLATED_NAME}")
    session_factory = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    db = session_factory()
    db.execute(
        text(
            "TRUNCATE TABLE payment_transactions, opd_visits, ipd_admissions, beds, "
            "patients, users, role_permissions, permissions, roles, departments, "
            "opd_settings, tenants "
            "RESTART IDENTITY CASCADE"
        )
    )
    db.commit()
    today = date.today()
    hospital_a = Tenant(
        name="Isolated A",
        code="ISOA",
        hospital_type="General",
        plan="Standard",
        billing_cycle="Monthly",
        subscription_started_on=today,
        subscription_renews_on=today,
        is_active=True,
    )
    hospital_b = Tenant(
        name="Isolated B",
        code="ISOB",
        hospital_type="General",
        plan="Standard",
        billing_cycle="Monthly",
        subscription_started_on=today,
        subscription_renews_on=today,
        is_active=True,
    )
    db.add_all([hospital_a, hospital_b])
    db.flush()
    opd_role = Role(name="opd_billing", description="OPD")
    ipd_role = Role(name="ipd", description="IPD")
    db.add_all([opd_role, ipd_role])
    db.flush()
    names = [
        "billing:update",
        "opd:view",
        "ipd:admission:create",
        "ipd:patients:view",
        "ipd:bill:pay",
        "patients:view",
    ]
    perms = {name: Permission(name=name, description=name) for name in names}
    db.add_all(perms.values())
    db.flush()
    for perm in (perms["billing:update"], perms["opd:view"], perms["patients:view"]):
        db.add(RolePermission(role_id=opd_role.id, permission_id=perm.id))
    for perm in (perms["ipd:admission:create"], perms["ipd:patients:view"], perms["ipd:bill:pay"]):
        db.add(RolePermission(role_id=ipd_role.id, permission_id=perm.id))
    dept_a = Department(name="General", code="GEN", tenant_id=hospital_a.id, kind="doctor", is_active=True)
    dept_b = Department(name="General", code="GEN", tenant_id=hospital_b.id, kind="doctor", is_active=True)
    db.add_all([dept_a, dept_b])
    db.flush()
    clerk = User(
        first_name="Clerk",
        email="clerk-a@isolated.test",
        password=hash_password("secret12"),
        role_id=opd_role.id,
        tenant_id=hospital_a.id,
        is_active=True,
        token_version=0,
    )
    ward = User(
        first_name="Ward",
        email="ward-a@isolated.test",
        password=hash_password("secret12"),
        role_id=ipd_role.id,
        tenant_id=hospital_a.id,
        is_active=True,
        token_version=0,
    )
    other = User(
        first_name="Other",
        email="clerk-b@isolated.test",
        password=hash_password("secret12"),
        role_id=opd_role.id,
        tenant_id=hospital_b.id,
        is_active=True,
        token_version=0,
    )
    db.add_all([clerk, ward, other])
    db.flush()
    patient_a = Patient(
        tenant_id=hospital_a.id,
        patient_uid="P-A",
        first_name="Asha",
        phone="9999999999",
        registration_source="OPD",
        is_active=True,
        registered_by=clerk.id,
    )
    patient_a2 = Patient(
        tenant_id=hospital_a.id,
        patient_uid="P-A2",
        first_name="Bina",
        phone="9999999998",
        registration_source="OPD",
        is_active=True,
        registered_by=clerk.id,
    )
    patient_b = Patient(
        tenant_id=hospital_b.id,
        patient_uid="P-B",
        first_name="Other",
        phone="8888888888",
        registration_source="OPD",
        is_active=True,
        registered_by=other.id,
    )
    db.add_all([patient_a, patient_a2, patient_b])
    db.flush()

    def visit(uid, patient, grand):
        row = OpdVisit(
            tenant_id=hospital_a.id,
            bill_number=uid,
            token_number=uid,
            patient_id=patient.id,
            department_id=dept_a.id,
            grand_total=grand,
            balance_due=grand,
            payment_status="pending",
            status="doctor_assigned",
            registered_by=clerk.id,
        )
        db.add(row)
        return row

    pay_visit = visit("BILL-PAY", patient_a, 100)
    over_visit = visit("BILL-OVER", patient_a, 100)
    blank_visit = visit("BILL-BLANK", patient_a, 100)
    bed = Bed(
        tenant_id=hospital_a.id,
        bed_number="1",
        ward_name="W1",
        department_id=dept_a.id,
        status="available",
        is_active=True,
        bed_type="single",
    )
    bed_free = Bed(
        tenant_id=hospital_a.id,
        bed_number="2",
        ward_name="W1",
        department_id=dept_a.id,
        status="available",
        is_active=True,
        bed_type="single",
    )
    db.add(OpdSettings(tenant_id=hospital_a.id, extra={}))
    db.add_all([bed, bed_free])
    db.commit()
    deadline = int((datetime.now(timezone.utc) + timedelta(hours=2)).timestamp())

    def token_for(user):
        return create_access_token({"sub": str(user.id), "tv": 0}, deadline)

    state = {
        "factory": session_factory,
        "clerk": token_for(clerk),
        "ward": token_for(ward),
        "other": token_for(other),
        "patient_a": patient_a.id,
        "patient_a2": patient_a2.id,
        "patient_b": patient_b.id,
        "pay_visit": pay_visit.id,
        "over_visit": over_visit.id,
        "blank_visit": blank_visit.id,
        "bed": bed.id,
        "bed_free": bed_free.id,
    }
    yield state
    db.close()
    engine.dispose()


@pytest.fixture()
def api(isolated, monkeypatch):
    monkeypatch.setattr(
        "Services.hospital_admin_email_service.dispatch_admin_emails",
        lambda db: None,
    )
    monkeypatch.setattr(
        "Services.hospital_admin_email_service.queue_patient_event",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        "Services.opd_service.enqueue_after_payment_with_notifications",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr("Services.opd_service.notify_opd_payment_pending", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        "Services.opd_service.appointment_service.link_orphan_visit_to_appointment",
        lambda *args, **kwargs: None,
    )
    application = FastAPI()
    register_exception_handlers(application)
    application.include_router(crm_profile_router.router)
    application.include_router(departments_router.router)
    application.include_router(admin_router.router)
    application.include_router(auth.router)
    application.include_router(opd.router)
    application.include_router(ipd.router)
    application.include_router(ipd_insurance_router.router)

    def override():
        db = isolated["factory"]()
        try:
            yield db
        finally:
            db.close()

    application.dependency_overrides[get_db] = override
    return TestClient(application, raise_server_exceptions=False)


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_opd_payment_rejects_overpay_blank_mode_and_a_second_full_payment(api, isolated):
    headers = _auth(isolated["clerk"])
    over = api.post(
        f"/opd/visit/{isolated['over_visit']}/pay",
        json={"payment_mode": "cash", "paid_amount": 150},
        headers=headers,
    )
    assert over.status_code == 400, over.text
    assert over.json()["code"] == "BAD_REQUEST"
    assert "exceeds balance" in over.json()["detail"]

    blank = api.post(
        f"/opd/visit/{isolated['blank_visit']}/pay",
        json={"payment_mode": "   ", "paid_amount": 10},
        headers=headers,
    )
    assert blank.status_code == 400
    assert blank.json()["detail"].startswith("Invalid payment_mode")

    first = api.post(
        f"/opd/visit/{isolated['pay_visit']}/pay",
        json={"payment_mode": "cash", "paid_amount": 100},
        headers=headers,
    )
    assert first.status_code == 200, first.text
    assert first.json()["payment_status"] == "paid"
    assert first.json()["balance_due"] == 0

    second = api.post(
        f"/opd/visit/{isolated['pay_visit']}/pay",
        json={"payment_mode": "cash", "paid_amount": 1},
        headers=headers,
    )
    assert second.status_code == 400
    assert second.json()["detail"] == "Bill is already fully paid"

    db = isolated["factory"]()
    try:
        assert db.query(PaymentTransaction).filter(PaymentTransaction.visit_id == isolated["over_visit"]).count() == 0
        assert db.query(PaymentTransaction).filter(PaymentTransaction.visit_id == isolated["blank_visit"]).count() == 0
        assert db.query(PaymentTransaction).filter(PaymentTransaction.visit_id == isolated["pay_visit"]).count() == 1
        paid = db.get(OpdVisit, isolated["pay_visit"])
        assert paid.balance_due == 0
        assert paid.payment_status == "paid"
    finally:
        db.close()


def test_duplicate_admission_and_occupied_bed(api, isolated):
    headers = _auth(isolated["ward"])
    body = {"patient_id": isolated["patient_a"], "bed_id": isolated["bed"], "payment_mode": "self"}
    first = api.post("/ipd/admissions", json=body, headers=headers)
    assert first.status_code == 201, first.text
    again = api.post("/ipd/admissions", json=body, headers=headers)
    assert again.status_code == 400
    assert "already has an active IPD admission" in again.json()["detail"]
    other = api.post(
        "/ipd/admissions",
        json={"patient_id": isolated["patient_a2"], "bed_id": isolated["bed"], "payment_mode": "self"},
        headers=headers,
    )
    assert other.status_code == 400
    assert other.json()["detail"] == "Bed is not available"
    free = api.post(
        "/ipd/admissions",
        json={"patient_id": isolated["patient_a2"], "bed_id": isolated["bed_free"], "payment_mode": "self"},
        headers=headers,
    )
    assert free.status_code == 201, free.text


def test_other_hospital_cannot_read_patient(api, isolated):
    response = api.get(f"/opd/patient/{isolated['patient_a']}", headers=_auth(isolated["other"]))
    assert response.status_code == 404, response.text
    assert response.json()["code"] == "NOT_FOUND"
    assert response.json()["detail"] == "Patient not found"


def test_insurance_payment_without_a_claim_is_not_found(api, isolated):
    response = api.post(
        "/ipd/insurance/claims/999999/payments/patient",
        json={"amount": 10, "mode": "cash"},
        headers=_auth(isolated["ward"]),
    )
    assert response.status_code == 404, response.text
    body = response.json()
    assert body["code"] == "NOT_FOUND"
    assert isinstance(body["errors"], list)


def test_insurance_installments_settlement_and_overpayment(api, isolated, monkeypatch):
    monkeypatch.setattr(
        "Services.ipd_insurance_service._live_charge_subtotal",
        lambda db, admission_id: 1000.0,
    )
    db = isolated["factory"]()
    try:
        patient = db.get(Patient, isolated["patient_a"])
        admission = IpdAdmission(
            tenant_id=patient.tenant_id,
            admission_no="ADM-INS",
            patient_id=patient.id,
            status="admitted",
            payment_type="insurance_cashless",
            admitted_at=datetime.now(timezone.utc),
        )
        db.add(admission)
        db.flush()
        claim = IpdInsuranceClaim(
            tenant_id=patient.tenant_id,
            admission_id=admission.id,
            patient_id=patient.id,
            claim_type="cashless",
            insurer="Test Cover",
            policy_no="POL-1",
            policy_holder="Asha",
            relationship="self",
            claimed_amount=1000,
            approved_amount=800,
            claim_status="approved",
            policy_status="Active",
            insurance_payments=[],
            patient_payments=[],
        )
        db.add(claim)
        db.commit()
        claim_id = claim.id
    finally:
        db.close()

    headers = _auth(isolated["ward"])
    first = api.post(
        f"/ipd/insurance/claims/{claim_id}/payments/insurance",
        json={"amount": 300, "idempotency_key": "pay-1"},
        headers=headers,
    )
    assert first.status_code == 201, first.text
    duplicate = api.post(
        f"/ipd/insurance/claims/{claim_id}/payments/insurance",
        json={"amount": 300, "idempotency_key": "pay-1"},
        headers=headers,
    )
    assert duplicate.status_code == 409
    second = api.post(
        f"/ipd/insurance/claims/{claim_id}/payments/insurance",
        json={"amount": 500, "idempotency_key": "pay-2"},
        headers=headers,
    )
    assert second.status_code == 201, second.text
    over = api.post(
        f"/ipd/insurance/claims/{claim_id}/payments/insurance",
        json={"amount": 1, "idempotency_key": "pay-3"},
        headers=headers,
    )
    assert over.status_code == 400
    assert "exceeds the remaining" in over.json()["detail"]

    db = isolated["factory"]()
    try:
        stored = db.get(IpdInsuranceClaim, claim_id)
        received = sum(float(row["amount"]) for row in stored.insurance_payments)
        assert received == 800
        assert len(stored.insurance_payments) == 2
    finally:
        db.close()


def test_concurrent_patient_registration_keeps_one_email(isolated):
    import threading

    from Schemas.schemas import PatientSelfRegister
    from Services.auth_service import register_patient_account

    results = []
    barrier = threading.Barrier(2)

    def attempt():
        db = isolated["factory"]()
        data = PatientSelfRegister(
            first_name="Race",
            phone="7777777777",
            email="race@example.com",
            password="secret12",
            date_of_birth="1991-02-02",
            gender=1,
            aadhaar_number="555566667777",
            hospital_code="ISOA",
        )
        try:
            barrier.wait(timeout=5)
            register_patient_account(db, data)
            results.append(201)
        except Exception as exc:
            results.append(getattr(exc, "status_code", type(exc).__name__))
        finally:
            db.close()

    threads = [threading.Thread(target=attempt) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert results.count(201) == 1
    assert 409 in results
    db = isolated["factory"]()
    try:
        count = db.query(User).filter(User.email == "race@example.com").count()
        assert count == 1
    finally:
        db.close()


def test_forgot_password_otp_expiry_limit_and_reset(api, isolated, monkeypatch):
    from Services import password_otp_service

    password_otp_service._send_hits.clear()
    captured = {}

    def capture(db, user, otp, minutes):
        captured["otp"] = otp

    monkeypatch.setattr(
        "Services.hospital_admin_email_service.queue_password_otp_email",
        capture,
    )
    monkeypatch.setattr(
        "Services.hospital_admin_email_service.dispatch_admin_emails",
        lambda db: None,
    )
    email = "reset@example.com"
    db = isolated["factory"]()
    try:
        clerk = db.query(User).filter(User.email == "clerk-a@isolated.test").one()
        db.add(
            User(
                first_name="Reset",
                email=email,
                password=hash_password("secret12"),
                role_id=clerk.role_id,
                tenant_id=clerk.tenant_id,
                is_active=True,
                token_version=0,
            )
        )
        db.commit()
    finally:
        db.close()
    for _ in range(3):
        password_otp_service._send_hits.clear()
        response = api.post("/auth/forgot-password", json={"email": email})
        assert response.status_code == 200
        assert "code is on its way" in response.json()["message"]
    password_otp_service._send_hits.clear()
    blocked = api.post("/auth/forgot-password", json={"email": email})
    assert blocked.status_code == 200
    db = isolated["factory"]()
    try:
        user = db.query(User).filter(User.email == email).one()
        otp_rows = (
            db.query(PasswordResetToken)
            .filter(PasswordResetToken.user_id == user.id, PasswordResetToken.purpose == "otp")
            .count()
        )
        assert otp_rows == 3
    finally:
        db.close()

    expired = api.post(
        "/auth/forgot-password/verify",
        json={"email": email, "otp": "000000"},
    )
    assert expired.status_code == 400
    assert expired.json()["detail"] == "The code is invalid or has expired."

    password_otp_service._send_hits.clear()
    sent = api.post("/auth/forgot-password", json={"email": email})
    assert sent.status_code == 200
    db = isolated["factory"]()
    try:
        user = db.query(User).filter(User.email == email).one()
        old = (
            db.query(PasswordResetToken)
            .filter(PasswordResetToken.user_id == user.id, PasswordResetToken.purpose == "otp")
            .all()
        )
        for row in old[:-1]:
            row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()
    finally:
        db.close()

    verified = api.post(
        "/auth/forgot-password/verify",
        json={"email": email, "otp": captured["otp"]},
    )
    assert verified.status_code == 200, verified.text
    grant = verified.json()["verification_token"]
    confirmed = api.post(
        "/auth/forgot-password/confirm",
        json={
            "verification_token": grant,
            "password": "new-secret-12",
            "confirm_password": "new-secret-12",
        },
    )
    assert confirmed.status_code == 200, confirmed.text
    from hash import verify_password

    db = isolated["factory"]()
    try:
        user = db.query(User).filter(User.email == email).one()
        assert verify_password("new-secret-12", user.password)
    finally:
        db.close()


def test_admin_audit_and_settings_are_tenant_scoped(api, isolated):
    from datetime import datetime, timedelta, timezone

    from Models.audit_log import AuditLog
    from Models.hospital_settings import HospitalSettings
    from jwt_token import create_access_token

    db = isolated["factory"]()
    try:
        hospital_a = db.query(User).filter(User.email == "clerk-a@isolated.test").one().tenant_id
        hospital_b = db.query(User).filter(User.email == "clerk-b@isolated.test").one().tenant_id
        role = Role(name="admin", description="Admin")
        db.add(role)
        db.flush()
        view = Permission(name="audit:view", description="audit")
        manage = Permission(name="settings:manage", description="settings")
        db.add_all([view, manage])
        db.flush()
        db.add_all(
            [
                RolePermission(role_id=role.id, permission_id=view.id),
                RolePermission(role_id=role.id, permission_id=manage.id),
            ]
        )
        admin_a = User(
            first_name="AdminA",
            email="admin-a@example.com",
            password=hash_password("secret12"),
            role_id=role.id,
            tenant_id=hospital_a,
            is_active=True,
            token_version=0,
        )
        admin_b = User(
            first_name="AdminB",
            email="admin-b@example.com",
            password=hash_password("secret12"),
            role_id=role.id,
            tenant_id=hospital_b,
            is_active=True,
            token_version=0,
        )
        db.add_all([admin_a, admin_b])
        db.flush()
        db.add_all(
            [
                HospitalSettings(
                    tenant_id=hospital_a,
                    name="Hospital A",
                    default_registration_fee=10,
                    default_consultation_fee=20,
                    default_gst_percent=5,
                    currency="INR",
                    timezone="Asia/Kolkata",
                    updated_at=datetime.now(timezone.utc),
                ),
                HospitalSettings(
                    tenant_id=hospital_b,
                    name="Hospital B",
                    default_registration_fee=10,
                    default_consultation_fee=20,
                    default_gst_percent=5,
                    currency="INR",
                    timezone="Asia/Kolkata",
                    updated_at=datetime.now(timezone.utc),
                ),
                AuditLog(
                    tenant_id=hospital_a,
                    action="note",
                    resource_type="patient",
                    summary="visible-to-a",
                    created_at=datetime.now(timezone.utc),
                ),
                AuditLog(
                    tenant_id=hospital_b,
                    action="note",
                    resource_type="patient",
                    summary="secret-to-b",
                    created_at=datetime.now(timezone.utc),
                ),
            ]
        )
        db.commit()
        deadline = int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp())
        token_a = create_access_token({"sub": str(admin_a.id), "tv": 0}, deadline)
        token_b = create_access_token({"sub": str(admin_b.id), "tv": 0}, deadline)
    finally:
        db.close()

    bad_page = api.get("/admin/audit", params={"page": 0}, headers=_auth(token_a))
    assert bad_page.status_code == 422
    assert bad_page.json()["code"] == "VALIDATION_ERROR"

    denied = api.get("/admin/audit", headers=_auth(isolated["clerk"]))
    assert denied.status_code == 403

    listed = api.get("/admin/audit", headers=_auth(token_a))
    assert listed.status_code == 200, listed.text
    summaries = [row["summary"] for row in listed.json()["entries"]]
    assert "visible-to-a" in summaries
    assert "secret-to-b" not in summaries

    settings = api.get("/admin/settings", headers=_auth(token_a))
    assert settings.status_code == 200
    assert settings.json()["name"] == "Hospital A"
    other = api.get("/admin/settings", headers=_auth(token_b))
    assert other.json()["name"] == "Hospital B"

    empty = api.patch("/admin/settings", json={}, headers=_auth(token_a))
    assert empty.status_code == 400
    assert empty.json()["detail"] == "No fields to update"

    updated = api.patch("/admin/settings", json={"name": "Hospital A Renamed"}, headers=_auth(token_a))
    assert updated.status_code == 200, updated.text
    assert updated.json()["name"] == "Hospital A Renamed"
    letter = api.get("/admin/letterhead", headers=_auth(token_a))
    assert letter.status_code == 200
    assert letter.json()["name"] == "Hospital A Renamed"

    login = api.post("/auth/login", json={"email": "admin-a@example.com", "password": "wrong-pass"})
    assert login.status_code == 401
    assert login.json()["detail"] == "Invalid email or password"
    me = api.get("/auth/me", headers=_auth(token_a))
    assert me.status_code == 200, me.text
    assert me.json()["email"] == "admin-a@example.com"


def test_departments_reject_blank_names_and_duplicates(api, isolated):
    db = isolated["factory"]()
    try:
        role = db.query(Role).filter(Role.name == "admin").one()
        perm = Permission(name="users:list", description="users")
        db.add(perm)
        db.flush()
        db.add(RolePermission(role_id=role.id, permission_id=perm.id))
        db.commit()
        admin_a = db.query(User).filter(User.email == "admin-a@example.com").one()
        admin_b = db.query(User).filter(User.email == "admin-b@example.com").one()
        deadline = int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp())
        token_a = create_access_token({"sub": str(admin_a.id), "tv": 0}, deadline)
        token_b = create_access_token({"sub": str(admin_b.id), "tv": 0}, deadline)
    finally:
        db.close()

    blank = api.post("/departments/", json={"name": " "}, headers=_auth(token_a))
    assert blank.status_code == 422
    created = api.post(
        "/departments/",
        json={"name": "Cardiology", "code": "CARD"},
        headers=_auth(token_a),
    )
    assert created.status_code == 201, created.text
    duplicate = api.post(
        "/departments/",
        json={"name": "Cardiology", "code": "CARD2"},
        headers=_auth(token_a),
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"] == "Department name already exists"
    other = api.get("/departments/", headers=_auth(token_b))
    assert other.status_code == 200
    assert all(row["name"] != "Cardiology" for row in other.json()["departments"])


def test_change_password_staff_register_and_department_update(api, isolated):
    db = isolated["factory"]()
    try:
        role = db.query(Role).filter(Role.name == "admin").one()
        create_perm = Permission(name="users:create", description="create")
        db.add(create_perm)
        db.flush()
        db.add(RolePermission(role_id=role.id, permission_id=create_perm.id))
        nurse = Role(name="nurse", description="Nurse")
        platform = Role(name="platform_admin", description="Platform")
        db.add_all([nurse, platform])
        db.flush()
        view = db.query(Permission).filter(Permission.name == "audit:view").one()
        db.add(RolePermission(role_id=platform.id, permission_id=view.id))
        admin = db.query(User).filter(User.email == "admin-a@example.com").one()
        platform_user = User(
            first_name="Platform",
            email="platform@example.com",
            password=hash_password("secret12"),
            role_id=platform.id,
            tenant_id=None,
            is_active=True,
            token_version=0,
        )
        bare = User(
            first_name="Bare",
            email="bare-platform@example.com",
            password=hash_password("secret12"),
            role_id=role.id,
            tenant_id=None,
            is_active=True,
            token_version=0,
        )
        db.add_all([platform_user, bare])
        db.commit()
        admin_b = db.query(User).filter(User.email == "admin-b@example.com").one()
        deadline = int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp())
        admin_token = create_access_token({"sub": str(admin.id), "tv": 0}, deadline)
        other_admin = create_access_token({"sub": str(admin_b.id), "tv": 0}, deadline)
        platform_token = create_access_token({"sub": str(platform_user.id), "tv": 0}, deadline)
        bare_token = create_access_token({"sub": str(bare.id), "tv": 0}, deadline)
        nurse_role_id = nurse.id
        dept = db.query(Department).filter(Department.name == "Cardiology").one()
        dept_id = dept.id
    finally:
        db.close()

    changed = api.post(
        "/auth/change-password",
        json={"current_password": "secret12", "new_password": "changed-secret"},
        headers=_auth(admin_token),
    )
    assert changed.status_code == 200, changed.text
    stale = api.get("/auth/me", headers=_auth(admin_token))
    assert stale.status_code == 401
    fresh_login = api.post(
        "/auth/login",
        json={"email": "admin-a@example.com", "password": "changed-secret"},
    )
    assert fresh_login.status_code == 200, fresh_login.text
    fresh = fresh_login.json()["access_token"]

    missing = api.post(
        "/auth/register",
        json={
            "first_name": "Nia",
            "email": "nia@example.com",
            "password": "secret12",
            "role_id": nurse_role_id,
        },
        headers=_auth(fresh),
    )
    assert missing.status_code == 201, missing.text
    duplicate = api.post(
        "/auth/register",
        json={
            "first_name": "Nia",
            "email": "nia@example.com",
            "password": "secret12",
            "role_id": nurse_role_id,
        },
        headers=_auth(fresh),
    )
    assert duplicate.status_code == 409

    denied = api.get(f"/departments/{dept_id}", headers=_auth(other_admin))
    assert denied.status_code == 404
    own = api.get(f"/departments/{dept_id}", headers=_auth(fresh))
    assert own.status_code == 200, own.text
    assert own.json()["name"] == "Cardiology"
    renamed = api.patch(
        f"/departments/{dept_id}",
        json={"name": "Heart"},
        headers=_auth(fresh),
    )
    assert renamed.status_code == 200, renamed.text
    db = isolated["factory"]()
    try:
        stored = db.get(Department, dept_id)
        assert stored.name == "Heart"
    finally:
        db.close()

    unlinked = api.get("/admin/audit", headers=_auth(bare_token))
    assert unlinked.status_code == 403
    wide = api.get("/admin/audit", headers=_auth(platform_token))
    assert wide.status_code == 200, wide.text
    summaries = {row["summary"] for row in wide.json()["entries"]}
    assert "visible-to-a" in summaries
    assert "secret-to-b" in summaries


def test_logout_refresh_reuse_and_crm_password(api, isolated):
    login = api.post("/auth/login", json={"email": "nia@example.com", "password": "secret12"})
    assert login.status_code == 200, login.text
    access = login.json()["access_token"]
    refresh = login.json()["refresh_token"]
    logged_out = api.post("/auth/logout", headers=_auth(access))
    assert logged_out.status_code == 200
    assert logged_out.json()["message"] == "Logged out successfully"
    assert api.get("/auth/me", headers=_auth(access)).status_code == 401
    assert api.post("/auth/refresh", json={"refresh_token": refresh}).status_code == 401
    assert api.post("/auth/refresh", json={}).status_code == 422

    again = api.post("/auth/login", json={"email": "nia@example.com", "password": "secret12"})
    assert again.status_code == 200, again.text
    first_refresh = again.json()["refresh_token"]
    rotated = api.post("/auth/refresh", json={"refresh_token": first_refresh})
    assert rotated.status_code == 200, rotated.text
    assert rotated.json()["access_token"]
    reused = api.post("/auth/refresh", json={"refresh_token": first_refresh})
    assert reused.status_code == 401

    db = isolated["factory"]()
    try:
        role = Role(name="crm", description="CRM")
        db.add(role)
        db.flush()
        perm = Permission(name="crm_profile:update", description="crm")
        view = Permission(name="crm_profile:view", description="view")
        upload = Permission(name="crm_profile:upload_image", description="upload")
        delete = Permission(name="crm_profile:delete_image", description="delete")
        db.add_all([perm, view, upload, delete])
        db.flush()
        for item in (perm, view, upload, delete):
            db.add(RolePermission(role_id=role.id, permission_id=item.id))
        crm = User(
            first_name="Cara",
            email="cara@example.com",
            password=hash_password("secret12"),
            role_id=role.id,
            tenant_id=None,
            is_active=True,
            token_version=0,
        )
        db.add(crm)
        db.commit()
        deadline = int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp())
        token = create_access_token({"sub": str(crm.id), "tv": 0}, deadline)
    finally:
        db.close()

    short = api.post(
        "/crm/account/password",
        json={"current_password": "secret12", "new_password": "short"},
        headers=_auth(token),
    )
    assert short.status_code == 422
    wrong = api.post(
        "/crm/account/password",
        json={"current_password": "nope", "new_password": "new-secret1"},
        headers=_auth(token),
    )
    assert wrong.status_code == 401
    changed = api.post(
        "/crm/account/password",
        json={"current_password": "secret12", "new_password": "new-secret1"},
        headers=_auth(token),
    )
    assert changed.status_code == 200, changed.text
    assert api.get("/auth/me", headers=_auth(token)).status_code == 401
    signed_in = api.post(
        "/auth/login",
        json={"email": "cara@example.com", "password": "new-secret1"},
    )
    assert signed_in.status_code == 200, signed_in.text
    crm_token = signed_in.json()["access_token"]
    empty = api.patch("/crm/account/profile", json={}, headers=_auth(crm_token))
    assert empty.status_code == 400
    forbidden = api.patch(
        "/crm/account/profile",
        json={"email": "other@example.com"},
        headers=_auth(crm_token),
    )
    assert forbidden.status_code == 422
    updated = api.patch(
        "/crm/account/profile",
        json={"job_title": "Lead"},
        headers=_auth(crm_token),
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["job_title"] == "Lead"
    profile = api.get("/crm/account/profile", headers=_auth(crm_token))
    assert profile.status_code == 200
    assert profile.json()["job_title"] == "Lead"
    bad_file = api.post(
        "/crm/account/profile/photo",
        files={"file": ("face.png", b"not-an-image", "image/png")},
        headers=_auth(crm_token),
    )
    assert bad_file.status_code == 400
    assert bad_file.json()["detail"] == "File content is not a valid image"
