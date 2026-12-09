from datetime import datetime, timedelta, timezone
from jose import JWTError, jwt

from config import settings

SECRET_KEY = settings.SECRET_KEY
ALGORITHM = settings.ALGORITHM
EXPIRE_MINUTES = settings.ACCESS_TOKEN_EXPIRE_MINUTES
REFRESH_EXPIRE_DAYS = settings.REFRESH_TOKEN_EXPIRE_DAYS

TOKEN_TYPE_ACCESS = "access"
TOKEN_TYPE_REFRESH = "refresh"


def _apply_session_deadline(payload: dict, session_exp: int, lifetime: timedelta) -> None:
    if type(session_exp) is not int:
        raise JWTError("Session deadline is missing")
    now = datetime.now(timezone.utc)
    payload["session_exp"] = session_exp
    payload["exp"] = min(int((now + lifetime).timestamp()), session_exp)


def _require_open_session(payload: dict) -> None:
    raw = payload.get("session_exp")
    if type(raw) is not int:
        raise JWTError("Session deadline is missing")
    if raw <= int(datetime.now(timezone.utc).timestamp()):
        raise JWTError("Session has ended")


def create_access_token(data: dict, session_exp: int) -> str:
    payload = data.copy()
    payload["type"] = TOKEN_TYPE_ACCESS
    _apply_session_deadline(payload, session_exp, timedelta(minutes=EXPIRE_MINUTES))
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def create_refresh_token(user_id: int, token_version: int, jti: str | None, session_exp: int) -> str:
    payload = {
        "sub": str(user_id),
        "type": TOKEN_TYPE_REFRESH,
        "tv": int(token_version or 0),
        "jti": jti,
    }
    _apply_session_deadline(payload, session_exp, timedelta(days=REFRESH_EXPIRE_DAYS))
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def decode_access_token(token: str) -> dict:
    payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    token_type = payload.get("type", TOKEN_TYPE_ACCESS)
    if token_type != TOKEN_TYPE_ACCESS:
        raise JWTError("Not an access token")
    _require_open_session(payload)
    return payload


def decode_refresh_token(token: str) -> dict:
    payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    if payload.get("type") != TOKEN_TYPE_REFRESH:
        raise JWTError("Not a refresh token")
    _require_open_session(payload)
    return payload
