"""Central error responses for the Hospital Management API.

Handlers normalize framework and application errors into one JSON shape.
They do not change successful responses, status codes, or business rules.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Optional

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.openapi.utils import get_openapi
from fastapi.responses import JSONResponse, Response
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("saffocare.errors")

# Status codes that must not carry a body.
_BODYLESS_STATUSES = frozenset({204, 205, 304})

_STATUS_CODES = {
    400: "BAD_REQUEST",
    401: "UNAUTHORIZED",
    403: "PERMISSION_DENIED",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    409: "CONFLICT",
    422: "VALIDATION_ERROR",
    429: "RATE_LIMIT_EXCEEDED",
    500: "INTERNAL_SERVER_ERROR",
    502: "BAD_GATEWAY",
    503: "SERVICE_UNAVAILABLE",
    504: "GATEWAY_TIMEOUT",
}

_GENERIC_SERVER_DETAIL = "Something went wrong. Please try again later."

_SAFE_SERVER_DETAILS = {
    500: _GENERIC_SERVER_DETAIL,
    502: "The service received an invalid response. Please try again later.",
    503: "The service is temporarily unavailable. Please try again later.",
    504: "The service took too long to respond. Please try again later.",
}

_CODE_PATTERN = re.compile(r"^[A-Z][A-Z0-9_]{1,63}$")

# Dropped when copying exception headers onto a JSON body.
_SKIP_HEADERS = frozenset({"content-length", "content-type"})

_LOCATION_PREFIXES = frozenset({"body", "query", "path", "header", "cookie"})

_SENSITIVE_FIELD_PARTS = (
    "password",
    "passwd",
    "otp",
    "aadhaar",
    "aadhar",
    "token",
    "secret",
    "authorization",
)

_INTERNAL_MARKERS = (
    "traceback",
    "psycopg",
    "sqlalchemy",
    "sqlite3.",
    "operationalerror",
    "programmingerror",
    "integrityerror",
    "syntax error",
    "insert into ",
    "delete from ",
    "duplicate key value",
    ".py\",",
)

_VALIDATION_FALLBACK = {
    "missing": "This field is required",
    "missing_argument": "This field is required",
    "string_type": "Enter text",
    "int_type": "Enter a whole number",
    "int_parsing": "Enter a whole number",
    "float_type": "Enter a number",
    "float_parsing": "Enter a number",
    "bool_type": "Enter true or false",
    "bool_parsing": "Enter true or false",
    "date_type": "Enter a valid date",
    "date_parsing": "Enter a valid date",
    "datetime_type": "Enter a valid date and time",
    "datetime_parsing": "Enter a valid date and time",
    "time_type": "Enter a valid time",
    "time_parsing": "Enter a valid time",
    "enum": "Choose a valid option",
    "literal_error": "Choose a valid option",
    "string_too_short": "This value is too short",
    "string_too_long": "This value is too long",
    "value_error": "Invalid value",
    "json_invalid": "Request body is not valid JSON",
    "json_type": "Request body is not valid JSON",
}


class APIError(StarletteHTTPException):
    """HTTP error with an explicit machine code and optional safe metadata.

    Existing ``HTTPException`` sites keep working. Use this only when a
    response needs a business code or a reviewed ``meta`` object.
    """

    def __init__(
        self,
        status_code: int,
        detail: str,
        *,
        code: Optional[str] = None,
        errors: Optional[list[dict[str, str]]] = None,
        meta: Optional[dict[str, Any]] = None,
        headers: Optional[dict[str, str]] = None,
    ) -> None:
        super().__init__(status_code=status_code, detail=detail, headers=headers)
        self.error_code = code
        self.field_errors = errors or []
        self.error_meta = meta


def code_for_status(status_code: int) -> str:
    """Machine code for an HTTP status, with a stable fallback."""
    try:
        status_code = int(status_code)
    except (TypeError, ValueError):
        return "HTTP_ERROR"
    mapped = _STATUS_CODES.get(status_code)
    if mapped:
        return mapped
    if 100 <= status_code <= 599:
        return f"HTTP_{status_code}"
    return "HTTP_ERROR"


def error_payload(
    detail: str,
    status_code: int,
    *,
    code: Optional[str] = None,
    errors: Optional[list[dict[str, str]]] = None,
    meta: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Build the common error object. ``meta`` is omitted when empty."""
    text = " ".join(detail.split())[:500] if isinstance(detail, str) else ""
    body: dict[str, Any] = {
        "detail": text or "Request could not be completed.",
        "code": code if code and _CODE_PATTERN.match(code) else code_for_status(status_code),
        "errors": errors or [],
    }
    if meta:
        body["meta"] = meta
    return body


def module_access_denied_response(detail: str) -> JSONResponse:
    """403 used by path-module middleware. Status and message stay the same."""
    return JSONResponse(
        status_code=403,
        content=error_payload(detail, 403),
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Attach the three API exception handlers. Call once at startup."""
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, request_validation_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)


async def http_exception_handler(request: Request, exc: Exception) -> Response:
    """Normalize HTTPException, including framework 404 and 405 responses."""
    status_code = int(getattr(exc, "status_code", 500) or 500)
    headers = _public_headers(getattr(exc, "headers", None))

    if status_code < 200 or status_code in _BODYLESS_STATUSES:
        return Response(status_code=status_code, headers=headers)

    explicit_code = getattr(exc, "error_code", None)
    explicit_errors = getattr(exc, "field_errors", None)
    explicit_meta = getattr(exc, "error_meta", None)

    detail, errors, meta, code = _normalize_detail(
        getattr(exc, "detail", None),
        status_code,
    )
    if isinstance(explicit_code, str) and _CODE_PATTERN.match(explicit_code):
        code = explicit_code
    if explicit_errors:
        errors = _clean_field_errors(explicit_errors)
    if isinstance(explicit_meta, dict) and explicit_meta:
        meta = _plain_data(explicit_meta)

    if status_code >= 500:
        detail = _safe_server_detail(status_code, detail)
    elif _looks_internal(detail):
        detail = "Request could not be completed."

    return JSONResponse(
        status_code=status_code,
        content=error_payload(detail, status_code, code=code, errors=errors, meta=meta),
        headers=headers,
    )


async def request_validation_handler(request: Request, exc: Exception) -> JSONResponse:
    """Turn request parsing and model validation into the shared 422 body.

    Response validation and bare ValueError stay outside this handler so
    programming mistakes remain server errors.
    """
    raw_errors = getattr(exc, "errors", lambda: [])()
    field_errors = [_field_error(item) for item in raw_errors]
    field_errors = [item for item in field_errors if item]
    if len(field_errors) == 1:
        detail = field_errors[0]["message"]
    elif field_errors:
        detail = "Request validation failed"
    else:
        detail = "Request validation failed"
    return JSONResponse(
        status_code=422,
        content=error_payload(detail, 422, errors=field_errors),
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Hide unexpected failures. Dependency rollback still runs before this."""
    logger.exception(
        "Unhandled API error on %s %s (%s)",
        request.method,
        request.url.path,
        type(exc).__name__,
    )
    return JSONResponse(
        status_code=500,
        content=error_payload(_GENERIC_SERVER_DETAIL, 500),
    )


def install_openapi(app: FastAPI) -> None:
    """Describe the real error body in Swagger without inventing new statuses."""

    def custom_openapi():
        if app.openapi_schema:
            return app.openapi_schema
        schema = get_openapi(
            title=app.title,
            version=app.version,
            openapi_version=app.openapi_version,
            description=app.description,
            routes=app.routes,
            tags=app.openapi_tags,
            servers=app.servers,
        )
        components = schema.setdefault("components", {}).setdefault("schemas", {})
        components["FieldError"] = {
            "type": "object",
            "required": ["field", "message"],
            "properties": {
                "field": {"type": "string"},
                "message": {"type": "string"},
            },
            "additionalProperties": False,
        }
        components["ErrorResponse"] = _error_schema(meta_required=False)
        components["DuplicateHospitalErrorResponse"] = _error_schema(
            meta_required=True,
            meta_schema={
                "type": "object",
                "required": ["matches"],
                "properties": {
                    "matches": {
                        "type": "array",
                        "items": {"type": "object", "additionalProperties": True},
                    }
                },
                "additionalProperties": True,
            },
        )
        http_methods = {"get", "put", "post", "delete", "patch", "options", "head", "trace"}
        for path, path_item in schema.get("paths", {}).items():
            if not isinstance(path_item, dict):
                continue
            for method, operation in path_item.items():
                if method not in http_methods or not isinstance(operation, dict):
                    continue
                responses = operation.get("responses") or {}
                if "422" in responses:
                    responses["422"] = _documented_error("Validation failed")
                if path == "/crm/leads" and method == "post":
                    responses["409"] = {
                        "description": "Duplicate hospital or lead",
                        "content": {
                            "application/json": {
                                "schema": {
                                    "$ref": "#/components/schemas/DuplicateHospitalErrorResponse"
                                }
                            }
                        },
                    }
                operation["responses"] = responses
        app.openapi_schema = schema
        return schema

    app.openapi = custom_openapi


def _error_schema(*, meta_required: bool, meta_schema: Optional[dict] = None) -> dict:
    meta = meta_schema or {
        "type": "object",
        "additionalProperties": True,
        "description": "Optional authorized business information.",
    }
    required = ["detail", "code", "errors"]
    if meta_required:
        required.append("meta")
    return {
        "type": "object",
        "required": required,
        "properties": {
            "detail": {"type": "string"},
            "code": {"type": "string"},
            "errors": {
                "type": "array",
                "items": {"$ref": "#/components/schemas/FieldError"},
            },
            "meta": meta,
        },
    }


def _documented_error(description: str) -> dict:
    return {
        "description": description,
        "content": {
            "application/json": {
                "schema": {"$ref": "#/components/schemas/ErrorResponse"}
            }
        },
    }


def _normalize_detail(detail: Any, status_code: int) -> tuple[str, list[dict[str, str]], Optional[dict], Optional[str]]:
    """Return message, field errors, meta, and an optional explicit code."""
    if isinstance(detail, str):
        text = " ".join(detail.split())[:500]
        return text or "Request could not be completed.", [], None, None

    if isinstance(detail, dict):
        return _from_mapping(detail, status_code)

    if isinstance(detail, (list, tuple)):
        return _from_sequence(detail)

    if isinstance(detail, (int, float, bool)):
        return _as_public_text(str(detail)) or "Request could not be completed.", [], None, None

    return "Request could not be completed.", [], None, None


def _from_mapping(detail: dict, status_code: int) -> tuple[str, list[dict[str, str]], Optional[dict], Optional[str]]:
    code = detail.get("code") if isinstance(detail.get("code"), str) else None
    if code and not _CODE_PATTERN.match(code):
        code = None

    matches = detail.get("matches")
    meta = detail.get("meta") if isinstance(detail.get("meta"), dict) else None
    if matches is not None:
        safe_matches = _plain_data(matches)
        if not isinstance(safe_matches, list):
            safe_matches = []
        meta = {"matches": safe_matches}
        code = code or "DUPLICATE_HOSPITAL"

    message = _first_text(detail, ("message", "detail", "msg"))
    errors = _errors_from_value(detail.get("errors"))

    if message is None and errors:
        message = errors[0]["message"] if len(errors) == 1 else "Request validation failed"
    if message is None:
        message = "Request could not be completed." if status_code != 422 else "Request validation failed"
    return message, errors, _plain_data(meta) if isinstance(meta, dict) and meta else None, code


def _from_sequence(detail: list | tuple) -> tuple[str, list[dict[str, str]], Optional[dict], Optional[str]]:
    errors = _errors_from_value(list(detail))
    texts = []
    for item in detail:
        if isinstance(item, str):
            text = _as_public_text(item)
            if text:
                texts.append(text)
    if errors:
        message = errors[0]["message"] if len(errors) == 1 else "Request validation failed"
        return message, errors, None, None
    if len(texts) == 1:
        return texts[0], [], None, None
    if texts:
        return "Request could not be completed.", [], None, None
    return "Request could not be completed.", [], None, None


def _errors_from_value(value: Any) -> list[dict[str, str]]:
    if not isinstance(value, list):
        return []
    cleaned = []
    for item in value:
        if isinstance(item, str):
            text = _as_public_text(item)
            if text:
                cleaned.append({"field": "request", "message": text})
            continue
        if not isinstance(item, dict):
            continue
        field = item.get("field")
        if not isinstance(field, str) or not field.strip():
            loc = item.get("loc")
            field = _field_from_loc(loc) if isinstance(loc, (list, tuple)) else "request"
        message = item.get("message")
        if not isinstance(message, str):
            message = item.get("msg") if isinstance(item.get("msg"), str) else ""
        message = _strip_value_error_prefix(message)
        message = _as_public_text(message)
        if message:
            cleaned.append({"field": field[:200], "message": message})
    return cleaned


def _clean_field_errors(errors: Any) -> list[dict[str, str]]:
    return _errors_from_value(errors if isinstance(errors, list) else [])


def _field_error(item: Any) -> Optional[dict[str, str]]:
    if not isinstance(item, dict):
        return {"field": "request", "message": "Invalid value"}
    loc = item.get("loc") or ()
    error_type = str(item.get("type") or "")
    field = _field_from_loc(loc if isinstance(loc, (list, tuple)) else ())
    if error_type in {"json_invalid", "json_type"}:
        field = "body"
    message = _validation_message(item, field, error_type)
    return {"field": field, "message": message}


def _field_from_loc(loc: list | tuple) -> str:
    parts: list[str] = []
    for piece in loc:
        if isinstance(piece, str) and piece in _LOCATION_PREFIXES and not parts:
            continue
        parts.append(str(piece))
    if not parts:
        if loc and loc[0] == "header":
            return "header"
        if loc and loc[0] == "query":
            return "query"
        if loc and loc[0] == "path":
            return "path"
        return "body" if loc and loc[0] == "body" else "request"
    return ".".join(parts)[:200]


def _validation_message(item: dict, field: str, error_type: str) -> str:
    if error_type in {"json_invalid", "json_type"}:
        return "Request body is not valid JSON"
    if _field_is_sensitive(field):
        return _sensitive_field_message(field)
    raw = item.get("msg") if isinstance(item.get("msg"), str) else ""
    message = _strip_value_error_prefix(raw)
    submitted = item.get("input")
    if _message_echoes_input(message, submitted):
        message = ""
    if not message or _looks_internal(message):
        message = _VALIDATION_FALLBACK.get(error_type.split(".")[-1], "")
        if not message:
            short = error_type.split(".")[-1]
            message = _VALIDATION_FALLBACK.get(short, "Invalid value")
    if error_type == "missing" and field not in {"body", "request", "query", "path", "header"}:
        label = field.split(".")[-1].replace("_", " ")
        message = f"{label[:1].upper()}{label[1:]} is required" if label else "This field is required"
    return _as_public_text(message) or "Invalid value"


def _sensitive_field_message(field: str) -> str:
    lowered = field.lower()
    if "password" in lowered or "passwd" in lowered:
        return "Password is invalid"
    if "otp" in lowered:
        return "OTP is invalid"
    if "aadhaar" in lowered or "aadhar" in lowered:
        return "Aadhaar number is invalid"
    if "token" in lowered or "authorization" in lowered or "secret" in lowered:
        return "Token is invalid"
    return "Invalid value"


def _field_is_sensitive(field: str) -> bool:
    lowered = field.lower()
    return any(part in lowered for part in _SENSITIVE_FIELD_PARTS)


def _message_echoes_input(message: str, submitted: Any) -> bool:
    if not message or submitted is None:
        return False
    if not isinstance(submitted, (str, int, float)):
        return False
    text = str(submitted).strip()
    if len(text) < 4:
        return False
    return text in message


def _strip_value_error_prefix(message: str) -> str:
    text = message.strip()
    prefix = "Value error, "
    while text.startswith(prefix):
        text = text[len(prefix):].strip()
    return text


def _safe_server_detail(status_code: int, detail: str) -> str:
    fallback = _SAFE_SERVER_DETAILS.get(status_code, _GENERIC_SERVER_DETAIL)
    if not detail or detail == "Request could not be completed." or _looks_internal(detail):
        return fallback
    return detail


def _looks_internal(text: str) -> bool:
    lowered = text.lower()
    return any(marker in lowered for marker in _INTERNAL_MARKERS)


def _as_public_text(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    text = " ".join(value.split())
    if not text or _looks_internal(text):
        return ""
    return text[:500]


def _first_text(mapping: dict, keys: tuple[str, ...]) -> Optional[str]:
    for key in keys:
        value = mapping.get(key)
        if isinstance(value, str):
            text = _as_public_text(value)
            if text:
                return text
    return None


def _plain_data(value: Any, depth: int = 0) -> Any:
    """Keep JSON-safe structures. Drop objects that cannot be serialized."""
    if depth > 8:
        return None
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        if value != value or value in (float("inf"), float("-inf")):
            return None
        return value
    if isinstance(value, list):
        return [_plain_data(item, depth + 1) for item in value]
    if isinstance(value, dict):
        cleaned = {}
        for key, item in value.items():
            if isinstance(key, str):
                cleaned[key] = _plain_data(item, depth + 1)
        return cleaned
    encoded = _try_encode(value)
    return encoded


def _try_encode(value: Any) -> Any:
    if isinstance(value, (bytes, bytearray)):
        return None
    try:
        encoded = jsonable_encoder(value)
    except Exception:
        return None
    if isinstance(encoded, (str, int, float, bool)) or encoded is None:
        return encoded
    if isinstance(encoded, (list, dict)):
        return encoded
    return None


def _public_headers(headers: Any) -> dict[str, str]:
    if not headers:
        return {}
    try:
        pairs = headers.items()
    except Exception:
        return {}
    kept: dict[str, str] = {}
    for key, value in pairs:
        if not isinstance(key, str) or key.lower() in _SKIP_HEADERS:
            continue
        if value is None:
            continue
        kept[key] = value if isinstance(value, str) else str(value)
    return kept
