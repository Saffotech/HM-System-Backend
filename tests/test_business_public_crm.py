"""Public routes and CRM revenue against saffocare_pytest_isolated.

API-0403 is covered here as an authentication-order check, not a successful upload.
"""
import os
import importlib
import pkgutil
from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

os.environ.setdefault("DISABLE_BACKGROUND_WORKERS", "1")

import Models

for module in pkgutil.iter_modules(Models.__path__):
    importlib.import_module("Models." + module.name)

from Models.lead import Lead
from Models.role import Permission, Role, RolePermission
from Models.subscription_invoice import SubscriptionInvoice
from Models.tenant import Tenant
from Models.user import User
from config import settings
from database import get_db
from hash import hash_password
from jwt_token import create_access_token
from main import app

ISOLATED_NAME = "saffocare_pytest_isolated"


def _isolated_url() -> str:
    return settings.DATABASE_URL.rsplit("/", 1)[0] + "/" + ISOLATED_NAME


def _token(user_id: int) -> str:
    deadline = int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp())
    return create_access_token({"sub": str(user_id), "tv": 0}, deadline)


@pytest.fixture(scope="module")
def world():
    url = _isolated_url()
    engine = create_engine(url)
    with engine.connect() as connection:
        name = connection.execute(text("SELECT current_database()")).scalar()
    if name != ISOLATED_NAME:
        pytest.skip(f"refusing database {name}")
    factory = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    db = factory()
    db.execute(
        text(
            "TRUNCATE TABLE subscription_invoices, leads, users, role_permissions, "
            "permissions, roles, tenants RESTART IDENTITY CASCADE"
        )
    )
    db.commit()
    today = date.today()
    active_a = Tenant(
        name="Alpha Hospital",
        code="ISOA",
        hospital_type="General",
        plan="Standard",
        billing_cycle="Monthly",
        subscription_started_on=today,
        subscription_renews_on=today,
        is_active=True,
    )
    active_b = Tenant(
        name="Beta Hospital",
        code="ISOB",
        hospital_type="General",
        plan="Standard",
        billing_cycle="Monthly",
        subscription_started_on=today,
        subscription_renews_on=today,
        is_active=True,
    )
    inactive = Tenant(
        name="Closed Hospital",
        code="ISOC",
        hospital_type="General",
        plan="Standard",
        billing_cycle="Monthly",
        subscription_started_on=today,
        subscription_renews_on=today,
        is_active=False,
    )
    db.add_all([active_a, active_b, inactive])
    db.flush()
    crm_role = Role(name="crm", description="CRM")
    hospital_role = Role(name="admin", description="Hospital admin")
    db.add_all([crm_role, hospital_role])
    db.flush()
    perm = Permission(name="leads:manage", description="leads")
    db.add(perm)
    db.flush()
    db.add(RolePermission(role_id=crm_role.id, permission_id=perm.id))
    db.add(RolePermission(role_id=hospital_role.id, permission_id=perm.id))
    crm = User(
        first_name="Cara",
        email="cara-revenue@example.com",
        password=hash_password("secret12"),
        role_id=crm_role.id,
        tenant_id=None,
        is_active=True,
    )
    other_crm = User(
        first_name="Owen",
        email="owen-revenue@example.com",
        password=hash_password("secret12"),
        role_id=crm_role.id,
        tenant_id=None,
        is_active=True,
    )
    hospital_user = User(
        first_name="Ada",
        email="ada-revenue@example.com",
        password=hash_password("secret12"),
        role_id=hospital_role.id,
        tenant_id=active_a.id,
        is_active=True,
    )
    db.add_all([crm, other_crm, hospital_user])
    db.flush()
    lead = Lead(
        hospital_name=active_a.name,
        city="Pune",
        contact_person="Ada",
        contact_phone="9000000000",
        source="Walk-in",
        status="Registered",
        assigned_to=crm.id,
        created_by=crm.id,
        hospital_id=active_a.id,
    )
    other_lead = Lead(
        hospital_name=active_b.name,
        city="Pune",
        contact_person="Owen",
        contact_phone="9000000001",
        source="Walk-in",
        status="Registered",
        assigned_to=other_crm.id,
        created_by=other_crm.id,
        hospital_id=active_b.id,
    )
    db.add_all([lead, other_lead])
    db.add(
        SubscriptionInvoice(
            number="INV-ISO-1",
            tenant_id=active_a.id,
            plan="Standard",
            billing_cycle="Monthly",
            amount=5000,
            payment_amount=4500,
            invoice_date=today,
            due_date=today,
            status="Paid",
            recorded_by=crm.id,
        )
    )
    pending_day = today.replace(day=1)
    if pending_day == today:
        pending_day = today
    db.add(
        SubscriptionInvoice(
            number="INV-ISO-2",
            tenant_id=active_a.id,
            plan="Standard",
            billing_cycle="Monthly",
            amount=1000,
            invoice_date=pending_day,
            due_date=today,
            status="Pending",
            recorded_by=crm.id,
        )
    )
    db.commit()
    ids = {
        "crm": crm.id,
        "other": other_crm.id,
        "hospital": hospital_user.id,
        "alpha": active_a.id,
    }

    def override():
        session = factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override
    client = TestClient(app, raise_server_exceptions=False)
    try:
        yield {"client": client, "factory": factory, "ids": ids}
    finally:
        app.dependency_overrides.pop(get_db, None)
        db.close()
        engine.dispose()


def test_home_and_health_do_not_leak_database_errors(world, monkeypatch):
    client = world["client"]
    home = client.get("/")
    assert home.status_code == 200
    assert home.json() == {"message": "Hospital api running.."}

    monkeypatch.setattr("main.SessionLocal", world["factory"])
    monkeypatch.setattr("main.redis_client.ping", lambda: True)
    healthy = client.get("/health")
    assert healthy.status_code == 200
    assert healthy.json() == {"api": "ok", "database": "ok", "redis": "ok"}

    class Broken:
        def __call__(self):
            return self

        def execute(self, *_args, **_kwargs):
            raise RuntimeError("postgres password=super-secret")

        def close(self):
            return None

    monkeypatch.setattr("main.SessionLocal", Broken)
    monkeypatch.setattr("main.redis_client.ping", lambda: False)
    down = client.get("/health")
    assert down.status_code == 200
    assert down.json()["database"] == "down"
    assert down.json()["redis"] == "down"
    assert "super-secret" not in down.text
    assert "traceback" not in down.text.lower()


def test_public_hospitals_lists_only_active_rows(world, monkeypatch):
    monkeypatch.setattr(
        "Services.tenant_service.read_through",
        lambda _key, _ttl, load, _valid: load(),
    )
    response = world["client"].get("/public/hospitals")
    assert response.status_code == 200
    body = response.json()
    codes = {row["code"] for row in body}
    assert codes == {"ISOA", "ISOB"}
    assert all(set(row) == {"id", "name", "code"} for row in body)
    assert [row["name"] for row in body] == ["Alpha Hospital", "Beta Hospital"]


def test_document_upload_validates_form_before_token(world, monkeypatch):
    client = world["client"]
    secret = "upload-secret-value"
    missing_form = client.post(
        "/public/document-requests/uploads",
        headers={"Authorization": f"Bearer {secret}"},
    )
    assert missing_form.status_code == 422
    assert secret not in missing_form.text

    monkeypatch.setattr(settings, "CLIENT_DOCUMENTS_ENABLED", False)
    disabled = client.post(
        "/public/document-requests/uploads",
        data={"item_id": "1"},
        files={"file": ("note.txt", b"hello", "text/plain")},
        headers={"Authorization": f"Bearer {secret}"},
    )
    assert disabled.status_code == 503
    assert disabled.json()["detail"] == "Client document requests are disabled."
    assert secret not in disabled.text

    monkeypatch.setattr(settings, "CLIENT_DOCUMENTS_ENABLED", True)
    rejected = client.post(
        "/public/document-requests/uploads",
        data={"item_id": "1"},
        files={"file": ("note.txt", b"hello", "text/plain")},
        headers={"Authorization": "Bearer "},
    )
    assert rejected.status_code == 401
    assert rejected.json()["detail"] == "Upload token required"


def test_crm_revenue_is_attributed_and_tenant_denied(world):
    client = world["client"]
    ids = world["ids"]
    denied = client.get(
        "/crm/revenue",
        headers={"Authorization": f"Bearer {_token(ids['hospital'])}"},
    )
    assert denied.status_code == 403
    assert denied.json()["detail"] == "Only a CRM user can view attributed revenue"

    own = client.get(
        "/crm/revenue",
        headers={"Authorization": f"Bearer {_token(ids['crm'])}"},
    )
    assert own.status_code == 200
    body = own.json()
    assert body["collected_amount"] == 4500
    assert body["collected_count"] == 1
    assert body["hospitals"] == [
        {
            "tenant_id": ids["alpha"],
            "hospital_name": "Alpha Hospital",
            "plan": "Standard",
            "paid_amount": 4500,
            "paid_count": 1,
        }
    ]
    assert len(body["months"]) == 6
    assert body["months"][-1]["amount"] == 4500

    other = client.get(
        "/crm/revenue",
        headers={"Authorization": f"Bearer {_token(ids['other'])}"},
    )
    assert other.status_code == 200
    other_body = other.json()
    assert other_body["collected_amount"] == 0
    assert [row["hospital_name"] for row in other_body["hospitals"]] == ["Beta Hospital"]
    assert other_body["hospitals"][0]["paid_amount"] == 0
    assert "Alpha Hospital" not in other.text
