"""Absolute session deadline survives refresh and ends both tokens together."""
from datetime import datetime, timedelta, timezone

import pytest
from jose import JWTError, jwt

from config import settings
from jwt_token import create_access_token, create_refresh_token, decode_access_token, decode_refresh_token


def test_refresh_keeps_the_login_deadline_and_both_tokens_end_there():
    deadline = int((datetime.now(timezone.utc) + timedelta(minutes=1)).timestamp())
    access = create_access_token({"sub": "1", "tv": 0}, deadline)
    refresh = create_refresh_token(1, 0, "jti-1", deadline)

    access_claims = decode_access_token(access)
    refresh_claims = decode_refresh_token(refresh)
    assert access_claims["session_exp"] == deadline
    assert refresh_claims["session_exp"] == deadline
    assert access_claims["exp"] == deadline
    assert refresh_claims["exp"] == deadline

    refreshed_access = create_access_token({"sub": "1", "tv": 0}, refresh_claims["session_exp"])
    refreshed = create_refresh_token(1, 0, "jti-2", refresh_claims["session_exp"])
    assert decode_access_token(refreshed_access)["session_exp"] == deadline
    assert decode_refresh_token(refreshed)["session_exp"] == deadline

    ended = int(datetime.now(timezone.utc).timestamp()) - 5
    with pytest.raises(JWTError):
        decode_access_token(create_access_token({"sub": "1"}, ended))
    with pytest.raises(JWTError):
        decode_refresh_token(create_refresh_token(1, 0, "jti-old", ended))

    unsigned_deadline = jwt.encode(
        {
            "sub": "1",
            "type": "access",
            "exp": int((datetime.now(timezone.utc) + timedelta(minutes=5)).timestamp()),
        },
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
    )
    with pytest.raises(JWTError):
        decode_access_token(unsigned_deadline)
