"""Change-password rejects a new password that is the account email."""
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from Schemas.schemas import ChangePasswordRequest
from Services import auth_service


def test_new_password_equal_to_email_is_422(monkeypatch):
    monkeypatch.setattr(auth_service, "verify_password", lambda plain, hashed: True)
    user = SimpleNamespace(email="Patient@Example.com", password="hashed")
    data = ChangePasswordRequest(
        current_password="current-secret",
        new_password="patient@example.com",
    )
    with pytest.raises(HTTPException) as raised:
        auth_service.change_password(None, user, data)
    assert raised.value.status_code == 422
    assert raised.value.detail == "New password cannot be your email address."


def test_wrong_current_password_stays_401(monkeypatch):
    monkeypatch.setattr(auth_service, "verify_password", lambda plain, hashed: False)
    user = SimpleNamespace(email="patient@example.com", password="hashed")
    data = ChangePasswordRequest(
        current_password="wrong-secret",
        new_password="patient@example.com",
    )
    with pytest.raises(HTTPException) as raised:
        auth_service.change_password(None, user, data)
    assert raised.value.status_code == 401
    assert raised.value.detail == "Current password is incorrect"
