"""Regression tests for the confirmed defects and the targeted audit checks."""
import io
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException, UploadFile
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from Schemas.schemas import PatientSelfRegister
from Services.appointment_service import doctor_availability
from Services.auth_service import _email_unique_violation, register_patient_account
from Services.image_content import assert_image_matches_extension
from Services.password_otp_service import confirm_password_otp
from Services.patient_service import _ensure_aadhaar_unique
from hash import hash_password


def test_duplicate_aadhaar_does_not_return_the_other_uhid():
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = SimpleNamespace(
        patient_uid="UHID-SECRET",
        id=9,
    )
    with pytest.raises(HTTPException) as raised:
        _ensure_aadhaar_unique(db, "123412341234")
    assert raised.value.status_code == 409
    assert raised.value.detail == "A patient with this Aadhaar already exists."
    assert "UHID-SECRET" not in raised.value.detail


def test_email_unique_violation_is_409_and_rolls_back(monkeypatch):
    db = MagicMock()
    user_query = MagicMock()
    user_query.execution_options.return_value.filter.return_value.first.return_value = None
    tenant_query = MagicMock()
    tenant_query.filter.return_value.first.return_value = SimpleNamespace(id=1, code="H1")
    db.query.side_effect = [user_query, tenant_query]
    monkeypatch.setattr(
        "Services.auth_service._patient_role",
        lambda _db: SimpleNamespace(id=2),
    )
    monkeypatch.setattr("Services.auth_service.hash_password", lambda _password: "hashed")
    monkeypatch.setattr("Services.auth_service.func", SimpleNamespace(lower=lambda column: column))

    class FakeUser:
        email = object()

        def __init__(self, **kwargs):
            self.id = 7
            self.__dict__.update(kwargs)

    monkeypatch.setattr("Services.auth_service.User", FakeUser)
    monkeypatch.setattr(
        "Services.patient_service.create_patient_record",
        lambda *args, **kwargs: SimpleNamespace(id=3, patient_uid="P1"),
    )

    class EmailOrig(Exception):
        pass

    db.commit.side_effect = IntegrityError("insert", {}, EmailOrig("UNIQUE constraint failed: users.email"))

    data = PatientSelfRegister(
        first_name="Asha",
        phone="9999999999",
        email="asha@example.com",
        password="secret12",
        date_of_birth="1990-01-01",
        gender=1,
        aadhaar_number="123412341234",
        hospital_code="H1",
    )
    with pytest.raises(HTTPException) as raised:
        register_patient_account(db, data)
    assert raised.value.status_code == 409
    assert raised.value.detail == "Email already registered"
    db.rollback.assert_called_once()


def test_other_integrity_errors_are_not_turned_into_409():
    exc = IntegrityError("insert", {}, Exception("UNIQUE constraint failed: users.username"))
    assert _email_unique_violation(exc) is False


def test_png_name_with_non_image_bytes_is_rejected():
    upload = UploadFile(filename="photo.png", file=io.BytesIO(b"this is not a png"))
    with pytest.raises(HTTPException) as raised:
        assert_image_matches_extension(upload, ".png")
    assert raised.value.status_code == 400
    assert raised.value.detail == "File content is not a valid image"


def test_real_png_bytes_are_accepted():
    from PIL import Image

    buffer = io.BytesIO()
    Image.new("RGB", (2, 2), "red").save(buffer, format="PNG")
    buffer.seek(0)
    upload = UploadFile(filename="photo.png", file=buffer)
    assert_image_matches_extension(upload, ".png")
    assert upload.file.read(8) == b"\x89PNG\r\n\x1a\n"


def test_malformed_slot_date_is_422():
    with pytest.raises(HTTPException) as raised:
        doctor_availability(MagicMock(), 1, 1, "not-a-date")
    assert raised.value.status_code == 422
    assert raised.value.detail == "Invalid date. Use YYYY-MM-DD."


def test_whitespace_name_and_unknown_blood_group_are_rejected():
    payload = dict(
        first_name="   ",
        phone="9999999999",
        email="asha@example.com",
        password="secret12",
        date_of_birth="1990-01-01",
        gender=1,
        aadhaar_number="123412341234",
        hospital_code="H1",
        blood_group="X",
    )
    with pytest.raises(ValidationError):
        PatientSelfRegister(**payload)
    payload["first_name"] = "Asha"
    with pytest.raises(ValidationError):
        PatientSelfRegister(**payload)
    payload["blood_group"] = "o+"
    created = PatientSelfRegister(**payload)
    assert created.blood_group == "O+"
    assert created.first_name == "Asha"


def test_forgot_password_rejects_email_and_current_password(monkeypatch):
    current = hash_password("current-secret")
    user = SimpleNamespace(
        id=1,
        email="Patient@Example.com",
        password=current,
        is_active=True,
        deleted_at=None,
        token_version=0,
    )
    now = datetime.now(timezone.utc)
    token = SimpleNamespace(user_id=1, used_at=None, expires_at=now + timedelta(minutes=5))
    token_query = MagicMock()
    token_query.filter.return_value.first.return_value = token
    user_query = MagicMock()
    user_query.execution_options.return_value.filter.return_value.first.return_value = user
    db = MagicMock()
    db.query.side_effect = [token_query, user_query, token_query, user_query]
    monkeypatch.setattr("Services.password_otp_service._digest", lambda _token: "digest")
    monkeypatch.setattr("Services.password_otp_service._now", lambda: now)
    monkeypatch.setattr("Services.password_otp_service._aware", lambda value: value)

    with pytest.raises(HTTPException) as email_error:
        confirm_password_otp(db, "token", "patient@example.com", "patient@example.com")
    assert email_error.value.status_code == 422
    assert email_error.value.detail == "New password cannot be your email address."

    with pytest.raises(HTTPException) as same_password:
        confirm_password_otp(db, "token", "current-secret", "current-secret")
    assert same_password.value.status_code == 422
    assert same_password.value.detail == "Choose a different password."
