"""Runtime checks for auth, billing inputs, and protected clinical routes.

Uses the application as started for tests. No emails, OTPs, or payments are sent.
Missing-token checks stop in the bearer dependency and do not write data.
"""
import os

os.environ.setdefault("DISABLE_BACKGROUND_WORKERS", "1")

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from Schemas.opd_schema import CollectPayment, GenerateBillRequest
from Schemas.schemas import PatientSelfRegister, UserLogin
from Services.opd_helpers import validate_payment_mode
from main import app

client = TestClient(app, raise_server_exceptions=False)

PROTECTED = [
    ("GET", "/auth/me"),
    ("POST", "/auth/change-password"),
    ("GET", "/opd/dashboard"),
    ("GET", "/opd/patients"),
    ("GET", "/opd/beds"),
    ("GET", "/opd/bills"),
    ("GET", "/opd/payments/history"),
    ("POST", "/opd/patient/register"),
    ("POST", "/opd/appointments"),
    ("POST", "/opd/visit/1/pay"),
    ("GET", "/ipd/admissions"),
    ("GET", "/ipd/beds"),
    ("GET", "/ipd/billing/running"),
    ("POST", "/ipd/admissions"),
    ("GET", "/ipd/insurance/patients"),
    ("GET", "/ipd/insurance/bills"),
    ("POST", "/ipd/insurance/claims/1/payments/patient"),
    ("GET", "/patient/appointments"),
    ("GET", "/patient/departments"),
    ("POST", "/patient/appointments"),
    ("GET", "/admin/audit"),
    ("GET", "/admin/settings"),
    ("GET", "/pharmacy/prescriptions"),
    ("GET", "/pharmacy/history"),
    ("GET", "/roles"),
    ("GET", "/roles/permissions"),
    ("GET", "/departments"),
    ("GET", "/users"),
    ("GET", "/modules/me"),
    ("GET", "/modules/catalog"),
    ("GET", "/receptionist/pricing"),
    ("GET", "/crm/leads"),
    ("GET", "/lab-catalog"),
    ("GET", "/nurse/notifications/unread-count"),
    ("GET", "/doctor/notifications/unread-count"),
    ("GET", "/platform/plans"),
]


def _contract(body: dict) -> None:
    assert isinstance(body.get("detail"), str) and body["detail"]
    assert isinstance(body.get("code"), str) and body["code"]
    assert isinstance(body.get("errors"), list)


@pytest.mark.parametrize(("method", "path"), PROTECTED)
def test_protected_routes_reject_missing_token(method, path):
    response = client.request(method, path)
    assert response.status_code == 401, (method, path, response.status_code, response.text)
    body = response.json()
    _contract(body)
    assert body["code"] == "UNAUTHORIZED"


@pytest.mark.parametrize(
    ("path", "payload"),
    [
        ("/auth/login", {}),
        ("/auth/login", {"email": "not-an-email", "password": "x"}),
        ("/auth/refresh", {}),
        ("/auth/patient/register", {"first_name": " ", "email": "a@b.com"}),
    ],
)
def test_public_auth_payloads_are_validation_errors(path, payload):
    response = client.post(path, json=payload)
    assert response.status_code == 422, (path, response.status_code, response.text)
    body = response.json()
    _contract(body)
    assert body["code"] == "VALIDATION_ERROR"
    assert body["errors"]


@pytest.mark.parametrize(
    ("amount",),
    [(0,), (-1,), (-0.01,)],
)
def test_collect_payment_rejects_non_positive_amounts(amount):
    with pytest.raises(ValidationError):
        CollectPayment(payment_mode="cash", paid_amount=amount)


def test_generate_bill_rejects_negative_fees_and_gst_over_100():
    base = dict(patient_id=1, department_id=1, doctor_id=1)
    with pytest.raises(ValidationError):
        GenerateBillRequest(**base, consultation_fee=-1)
    with pytest.raises(ValidationError):
        GenerateBillRequest(**base, gst_percent=101)


@pytest.mark.parametrize("mode", ["", "   ", "bitcoin"])
def test_payment_mode_helper_rejects_blank_and_unknown(mode):
    with pytest.raises(Exception) as raised:
        validate_payment_mode(mode)
    assert getattr(raised.value, "status_code", None) == 400


def test_registration_schema_rejects_blank_name_and_bad_blood_group():
    base = dict(
        first_name="Asha",
        phone="9999999999",
        email="asha@example.com",
        password="secret12",
        date_of_birth="1990-01-01",
        gender=1,
        aadhaar_number="123412341234",
        hospital_code="H1",
    )
    with pytest.raises(ValidationError):
        PatientSelfRegister(**{**base, "first_name": " "})
    with pytest.raises(ValidationError):
        PatientSelfRegister(**{**base, "blood_group": "XX"})
    with pytest.raises(ValidationError):
        UserLogin(email="not-an-email", password="secret")
