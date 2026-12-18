from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi import HTTPException
from jose import JWTError, jwt

import jwt_token
from Routers import auth
from Schemas.schemas import RefreshTokenRequest


def test_refresh_keeps_login_deadline_and_both_tokens_expire_at_it(monkeypatch):
    now = datetime.now(timezone.utc)
    deadline = int((now + timedelta(minutes=2)).timestamp())
    user = SimpleNamespace(
        id=1, role_obj=None, role_id=2, tenant_id=3, tenant=None,
        token_version=0, first_name="Test", is_active=True,
    )
    db = Mock()
    db.query.return_value.options.return_value.filter.return_value.first.return_value = user
    monkeypatch.setattr(auth, "joinedload", Mock())
    monkeypatch.setattr(auth, "_permissions_for_user", lambda user, db: [])
    monkeypatch.setattr(auth, "_module_access_payload", lambda user, db: {})
    monkeypatch.setattr(auth, "_hospital_blocked", lambda user: False)

    initial = auth._issue_token_pair(user, db, session_exp=deadline)
    clock = Mock()
    clock.now.return_value = datetime.fromtimestamp(deadline - 1, timezone.utc)
    monkeypatch.setattr(jwt_token, "datetime", clock)
    refreshed = auth.refresh_tokens(RefreshTokenRequest(refresh_token=initial["refresh_token"]), db)

    access = jwt_token.decode_access_token(refreshed["access_token"])
    refresh = jwt_token.decode_refresh_token(refreshed["refresh_token"])
    assert access["exp"] == access["session_exp"] == deadline
    assert refresh["exp"] == refresh["session_exp"] == deadline

    clock.now.return_value = datetime.fromtimestamp(deadline, timezone.utc)
    with pytest.raises(JWTError, match="expired session"):
        jwt_token.decode_access_token(refreshed["access_token"])
    with pytest.raises(HTTPException) as error:
        auth.refresh_tokens(RefreshTokenRequest(refresh_token=refreshed["refresh_token"]), db)
    assert error.value.status_code == 401


@pytest.mark.parametrize("token_type", ["access", "refresh"])
def test_existing_token_without_session_deadline_requires_login(token_type):
    token = jwt.encode(
        {"sub": "1", "type": token_type, "exp": datetime.now(timezone.utc) + timedelta(minutes=5)},
        jwt_token.SECRET_KEY,
        algorithm=jwt_token.ALGORITHM,
    )
    decoder = jwt_token.decode_access_token if token_type == "access" else jwt_token.decode_refresh_token
    with pytest.raises(JWTError, match="Invalid or expired session"):
        decoder(token)
