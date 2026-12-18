from datetime import datetime, timedelta, timezone
from jose import JWTError, jwt

from config import settings

SECRET_KEY = settings.SECRET_KEY
ALGORITHM = settings.ALGORITHM
EXPIRE_MINUTES = settings.ACCESS_TOKEN_EXPIRE_MINUTES
REFRESH_EXPIRE_DAYS = settings.REFRESH_TOKEN_EXPIRE_DAYS

TOKEN_TYPE_ACCESS = "access"
TOKEN_TYPE_REFRESH = "refresh"


def new_session_expiration() -> int:
    deadline = datetime.now(timezone.utc) + timedelta(
        minutes=settings.SESSION_ABSOLUTE_EXPIRE_MINUTES
    )
    return int(deadline.timestamp())


def _token_expiration(lifetime: timedelta, session_exp: int) -> int:
    expires_at = datetime.now(timezone.utc) + lifetime
    return min(int(expires_at.timestamp()), session_exp)


def create_access_token(data: dict, *, session_exp: int) -> str:
    payload = data.copy()
    payload["type"] = TOKEN_TYPE_ACCESS
    payload["session_exp"] = session_exp
    payload["exp"] = _token_expiration(timedelta(minutes=EXPIRE_MINUTES), session_exp)
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def create_refresh_token(user_id: int, token_version: int = 0, *, session_exp: int) -> str:
    payload = {
        "sub": str(user_id),
        "type": TOKEN_TYPE_REFRESH,
        "tv": int(token_version or 0),
        "session_exp": session_exp,
        "exp": _token_expiration(timedelta(days=REFRESH_EXPIRE_DAYS), session_exp),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def _decode_session_token(token: str) -> dict:
    payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM], options={"require_exp": True})
    session_exp = payload.get("session_exp")
    if type(session_exp) is not int or session_exp <= int(datetime.now(timezone.utc).timestamp()):
        raise JWTError("Invalid or expired session")
    return payload


def decode_access_token(token: str) -> dict:
    payload = _decode_session_token(token)
    token_type = payload.get("type", TOKEN_TYPE_ACCESS)
    if token_type != TOKEN_TYPE_ACCESS:
        raise JWTError("Not an access token")
    return payload


def decode_refresh_token(token: str) -> dict:
    payload = _decode_session_token(token)
    if payload.get("type") != TOKEN_TYPE_REFRESH:
        raise JWTError("Not a refresh token")
    return payload
