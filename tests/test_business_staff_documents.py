"""Staff, roles, and enabled client-document upload on the isolated database."""
import hashlib
import importlib
import os
import pkgutil
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

os.environ.setdefault("DISABLE_BACKGROUND_WORKERS", "1")

import Models

for module in pkgutil.iter_modules(Models.__path__):
    importlib.import_module("Models." + module.name)

from Models.lead import Lead
from Models.legal_case import LegalCase
from Models.role import Permission, Role, RolePermission
from Models.tenant import Tenant
from Models.user import User
from client_documents.Models.models import DocumentUploadRequest, DocumentUploadRequestItem, TemporaryDocumentUpload
from config import settings
from database import get_db
from hash import hash_password
from jwt_token import create_access_token
from main import app

ISOLATED_NAME = "saffocare_pytest_isolated"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16


def _token(user_id: int) -> str:
    deadline = int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp())
    return create_access_token({"sub": str(user_id), "tv": 0}, deadline)


@pytest.fixture(scope="module")
def world():
    url = settings.DATABASE_URL.rsplit("/", 1)[0] + "/" + ISOLATED_NAME
    engine = create_engine(url)
    with engine.connect() as connection:
        name = connection.execute(text("SELECT current_database()")).scalar()
    if name != ISOLATED_NAME:
        pytest.skip(f"refusing database {name}")
    factory = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    db = factory()
    db.execute(
        text(
            "TRUNCATE TABLE temporary_document_uploads, document_upload_request_items, "
            "document_upload_requests, legal_cases, leads, users, role_permissions, "
            "permissions, roles, tenants RESTART IDENTITY CASCADE"
        )
    )
    db.commit()
    today = datetime.now(timezone.utc).date()
    hospital_a = Tenant(
        name="Staff A",
        code="STFA",
        hospital_type="General",
        plan="Standard",
        billing_cycle="Monthly",
        subscription_started_on=today,
        subscription_renews_on=today,
        is_active=True,
    )
    hospital_b = Tenant(
        name="Staff B",
        code="STFB",
        hospital_type="General",
        plan="Standard",
        billing_cycle="Monthly",
        subscription_started_on=today,
        subscription_renews_on=today,
        is_active=True,
    )
    db.add_all([hospital_a, hospital_b])
    db.flush()
    admin_role = Role(name="admin", description="Admin")
    nurse_role = Role(name="nurse", description="Nurse")
    db.add_all([admin_role, nurse_role])
    db.flush()
    names = ["users:list", "users:activate", "users:create", "users:delete", "roles:create", "roles:view"]
    perms = {name: Permission(name=name, description=name) for name in names}
    db.add_all(perms.values())
    db.flush()
    for perm in perms.values():
        db.add(RolePermission(role_id=admin_role.id, permission_id=perm.id))
    admin = User(
        first_name="Admin",
        email="staff-admin@example.com",
        password=hash_password("secret12"),
        role_id=admin_role.id,
        tenant_id=hospital_a.id,
        is_active=True,
    )
    nurse = User(
        first_name="Nia",
        email="staff-nurse@example.com",
        password=hash_password("secret12"),
        role_id=nurse_role.id,
        tenant_id=hospital_a.id,
        is_active=True,
    )
    outsider = User(
        first_name="Out",
        email="staff-out@example.com",
        password=hash_password("secret12"),
        role_id=nurse_role.id,
        tenant_id=hospital_b.id,
        is_active=True,
    )
    db.add_all([admin, nurse, outsider])
    db.flush()
    lead = Lead(
        hospital_name="Staff A",
        city="Pune",
        contact_person="Admin",
        contact_phone="9000000002",
        contact_email="docs@example.com",
        source="Walk-in",
        status="Agreed",
        assigned_to=admin.id,
        created_by=admin.id,
    )
    db.add(lead)
    db.flush()
    case = LegalCase(lead_id=lead.id, hospital_name="Staff A", status="New from CRM")
    db.add(case)
    db.flush()
    raw_token = "isolated-upload-token"
    request = DocumentUploadRequest(
        case_id=case.id,
        requested_by=admin.id,
        request_type="INITIAL",
        token_hash=hashlib.sha256(raw_token.encode("utf-8")).hexdigest(),
        recipient_email="docs@example.com",
        recipient_source="contact_email",
        hospital_name_snapshot="Staff A",
        status="ACTIVE",
        expires_at=datetime.now(timezone.utc) + timedelta(days=2),
    )
    db.add(request)
    db.flush()
    item = DocumentUploadRequestItem(
        request_id=request.id,
        document_code="ID",
        document_name="Identity",
        requirement_type="CLIENT_UPLOAD",
        is_required=True,
        allowed_file_types=".png",
        max_file_size_mb=5,
    )
    db.add(item)
    db.commit()
    ids = {
        "admin": admin.id,
        "nurse": nurse.id,
        "outsider": outsider.id,
        "item": item.id,
        "token": raw_token,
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


def _auth(user_id: int) -> dict:
    return {"Authorization": f"Bearer {_token(user_id)}"}


def test_staff_list_is_tenant_scoped_and_activation_persists(world, monkeypatch):
    monkeypatch.setattr(
        "Services.hospital_admin_email_service.queue_employee_status_email",
        lambda *_args, **_kwargs: None,
    )
    monkeypatch.setattr(
        "Services.hospital_admin_email_service.dispatch_admin_emails",
        lambda *_args, **_kwargs: None,
    )
    client = world["client"]
    ids = world["ids"]
    listed = client.get("/users/", headers=_auth(ids["admin"]))
    assert listed.status_code == 200
    emails = {row["email"] for row in listed.json()["staff"]}
    assert "staff-nurse@example.com" in emails
    assert "staff-out@example.com" not in emails

    missing = client.get(f"/users/{ids['outsider']}", headers=_auth(ids["admin"]))
    assert missing.status_code == 404
    assert missing.json()["detail"] == "Staff member not found"

    self_off = client.patch(
        f"/users/{ids['admin']}/activate",
        json={"is_active": False},
        headers=_auth(ids["admin"]),
    )
    assert self_off.status_code == 400
    assert self_off.json()["detail"] == "You cannot deactivate your own account"

    off = client.patch(
        f"/users/{ids['nurse']}/activate",
        json={"is_active": False},
        headers=_auth(ids["admin"]),
    )
    assert off.status_code == 200
    session = world["factory"]()
    try:
        stored = session.get(User, ids["nurse"])
        assert stored.is_active is False
        assert stored.token_version == 1
    finally:
        session.close()


def test_staff_update_and_delete(world):
    client = world["client"]
    ids = world["ids"]
    admin = _auth(ids["admin"])
    empty = client.patch(f"/users/{ids['nurse']}", json={}, headers=admin)
    assert empty.status_code == 400
    assert empty.json()["detail"] == "No fields to update"

    renamed = client.patch(
        f"/users/{ids['nurse']}",
        json={"first_name": "Nina"},
        headers=admin,
    )
    assert renamed.status_code == 200
    assert renamed.json()["first_name"] == "Nina"
    session = world["factory"]()
    try:
        assert session.get(User, ids["nurse"]).first_name == "Nina"
    finally:
        session.close()

    self_delete = client.delete(f"/users/{ids['admin']}", headers=admin)
    assert self_delete.status_code == 400
    assert self_delete.json()["detail"] == "You cannot delete your own account"

    other = client.delete(f"/users/{ids['outsider']}", headers=admin)
    assert other.status_code == 404

    removed = client.delete(f"/users/{ids['nurse']}", headers=admin)
    assert removed.status_code == 200, removed.text
    assert removed.json()["message"] == "Staff deleted successfully"
    session = world["factory"]()
    try:
        stored = session.get(User, ids["nurse"])
        assert stored.deleted_at is not None
        assert stored.is_active is False
    finally:
        session.close()
    gone = client.get(f"/users/{ids['nurse']}", headers=admin)
    assert gone.status_code == 404


def test_role_create_duplicate_and_permission_catalog(world):
    client = world["client"]
    admin = _auth(world["ids"]["admin"])
    created = client.post("/roles/", json={"name": "ward", "description": "Ward"}, headers=admin)
    assert created.status_code == 201
    assert created.json()["name"] == "ward"
    duplicate = client.post("/roles/", json={"name": "ward"}, headers=admin)
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"] == "Role already exists"
    catalog = client.get("/roles/permissions", headers=admin)
    assert catalog.status_code == 200
    assert "users:list" in {row["name"] for row in catalog.json()}
    roles = client.get("/roles/", headers=admin)
    assert roles.status_code == 200
    assert "ward" in {row["name"] for row in roles.json()}
    created_perm = client.post(
        "/roles/permissions",
        json={"name": "beds:view", "description": "Beds"},
        headers=admin,
    )
    assert created_perm.status_code == 201
    permission_id = created_perm.json()["permission_id"]
    ward = next(row for row in roles.json() if row["name"] == "ward")
    assigned = client.post(
        f"/roles/{ward['id']}/permissions",
        json={"permission_ids": [permission_id]},
        headers=admin,
    )
    assert assigned.status_code == 200
    assert assigned.json()["message"] == "Permissions assigned successfully"
    refreshed = client.get("/roles/", headers=admin)
    ward_again = next(row for row in refreshed.json() if row["name"] == "ward")
    assert ward_again["permissions"] == ["beds:view"]
    missing_role = client.post(
        "/roles/999999/permissions",
        json={"permission_ids": []},
        headers=admin,
    )
    assert missing_role.status_code == 404

    denied = client.post(
        "/roles/",
        json={"name": "blocked"},
        headers=_auth(world["ids"]["outsider"]),
    )
    assert denied.status_code == 403


def test_enabled_document_upload_stages_png_and_rejects_bad_token(world, monkeypatch):
    monkeypatch.setattr(settings, "CLIENT_DOCUMENTS_ENABLED", True)
    monkeypatch.setattr(settings, "ENVIRONMENT", "test")
    client = world["client"]
    ids = world["ids"]
    secret = ids["token"]
    bad = client.post(
        "/public/document-requests/uploads",
        data={"item_id": str(ids["item"])},
        files={"file": ("card.png", PNG, "image/png")},
        headers={"Authorization": "Bearer wrong-token"},
    )
    assert bad.status_code == 401
    assert bad.json()["detail"] == "Invalid upload link"
    assert secret not in bad.text

    wrong_type = client.post(
        "/public/document-requests/uploads",
        data={"item_id": str(ids["item"])},
        files={"file": ("card.txt", b"hello", "text/plain")},
        headers={"Authorization": f"Bearer {secret}"},
    )
    assert wrong_type.status_code == 422
    assert wrong_type.json()["detail"] == "This file type is not allowed."

    staged = client.post(
        "/public/document-requests/uploads",
        data={"item_id": str(ids["item"])},
        files={"file": ("card.png", PNG, "image/png")},
        headers={"Authorization": f"Bearer {secret}"},
    )
    assert staged.status_code == 200, staged.text
    assert staged.json() == {"item_id": ids["item"], "status": "STAGED"}
    session = world["factory"]()
    try:
        row = session.query(TemporaryDocumentUpload).filter_by(request_item_id=ids["item"]).one()
        assert row.original_filename == "card.png"
        assert row.file_size_bytes == len(PNG)
        stored = row.stored_path
    finally:
        session.close()
    if stored and os.path.exists(stored):
        os.remove(stored)
