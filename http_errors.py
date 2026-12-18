"""Central error responses for the Hospital Management API.

Handlers normalize framework and application errors into one JSON shape.
They do not change successful responses, status codes, or business rules.
"""

from __future__ import annotations

import logging
import re
import types
from typing import Annotated, Any, Optional, Union, get_args, get_origin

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
_DOCUMENT_EMAIL_UNAVAILABLE = "Document email could not be queued. Please try again later."

_SAFE_SERVER_DETAILS = {
    500: _GENERIC_SERVER_DETAIL,
    502: "The service received an invalid response. Please try again later.",
    503: "The service is temporarily unavailable. Please try again later.",
    504: "The service took too long to respond. Please try again later.",
}

# Exact public sentences already used by application code. Anything else on
# a 5xx response is replaced. Keyword scans are not the gate.
_REVIEWED_SERVER_MESSAGES = {
    500: frozenset({
        _GENERIC_SERVER_DETAIL,
        "Failed to save file",
        "Failed to add patients to handover",
        "Failed to delete patient handover",
        "Failed to submit handover",
        "Admin role is not seeded",
    }),
    502: frozenset({_SAFE_SERVER_DETAILS[502]}),
    503: frozenset({
        _SAFE_SERVER_DETAILS[503],
        _DOCUMENT_EMAIL_UNAVAILABLE,
        "Client document requests are disabled.",
        "Client uploads are disabled until a malware scanner is configured and enforced.",
    }),
    504: frozenset({_SAFE_SERVER_DETAILS[504]}),
}

_LAB_DEPARTMENT_MESSAGE = re.compile(
    r"^Lab department '([A-Za-z0-9_-]{1,32})' is not configured\. "
    r"Run seed to create Laboratory \(LAB\) and Radiology \(RAD\)\.$"
)

_REVIEWED_VALIDATION_MESSAGES = frozenset({
    "Invalid blood group",
    "Invalid value",
    "claim_type must be cashless or pay_and_claim",
    "Estimate amount cannot exceed claimed amount",
    "payment_mode must be self or insurance",
    "insurance details are required when payment_mode is insurance",
    "self_pay_method must be cash, card, or upi",
    "Provide admission_id or from_bed_id",
    "Choose a subscription plan.",
    "Choose a billing cycle.",
    "Choose a trial period.",
    "Choose a tenant status.",
    "This field cannot be empty.",
    "Choose a renewal date within the next five years.",
    "Blood group must be one of: A+, A-, AB+, AB-, B+, B-, O+, O-",
    "Enter a plan name.",
    "Include at least one letter and one number.",
    "Use 3–12 letters, numbers, or hyphens.",
    "This field is required.",
    "Bill item name is required",
    "Ward name is required",
    "Payment mode code is required",
    "Duplicate payment mode codes",
    "Duplicate insurance provider codes",
    "Provide appointment_id or patient_id",
    "Future doctor visits are not allowed",
    "Enter a valid phone number (10–15 digits).",
    "Choose a hospital type.",
    "Choose a source.",
    "Choose a priority.",
    "Choose how you contacted them.",
    "Choose the outcome of this contact.",
    "Choose the next follow-up date.",
    "Choose a reason.",
    "Write a note first.",
    "Enter the reason.",
    "Provide exactly one of appointment_id or admission_id",
    "Choose a payment method.",
    "Department name cannot be empty",
    "Department name must start with a letter and contain only letters, numbers, and spaces",
    "Department code must start with a letter and contain only letters and numbers",
})

_LEAD_MATCH_FIELDS = ("kind", "id", "visibility", "name", "status", "reasons")
_HOSPITAL_MATCH_FIELDS = ("kind", "id", "name", "city", "reasons")
_REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,64}$")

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


class ServerErrorGuard:
    """Catch uncaught errors inside CORS, before Starlette's outer server handler.

    ``Exception`` handlers run in ``ServerErrorMiddleware``, which is outside
    user middleware, so those responses never receive CORS headers. This
    middleware turns the same failures into a normal response while the CORS
    middleware can still see it. ``get_db`` has already rolled back by then.
    """

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return
        try:
            await self.app(scope, receive, send)
        except Exception as exc:
            request = Request(scope, receive)
            if isinstance(exc, StarletteHTTPException):
                response = await http_exception_handler(request, exc)
            else:
                response = await unhandled_exception_handler(request, exc)
            await response(scope, receive, send)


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
        meta = explicit_meta

    if status_code >= 500:
        detail = _public_server_detail(status_code, detail)
        errors = []
        meta = None
        code = code_for_status(status_code)
    else:
        if _looks_internal(detail):
            detail = "Request could not be completed."
        meta = _authorize_meta(code, meta)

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
    field_errors = [_field_error(item, request) for item in raw_errors]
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
    request_id = request.headers.get("x-request-id", "")
    if not _REQUEST_ID_PATTERN.fullmatch(request_id or ""):
        request_id = "-"
    logger.error(
        "Unhandled API error method=%s path=%s type=%s request_id=%s",
        request.method,
        request.url.path,
        type(exc).__name__,
        request_id,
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


def _field_error(item: Any, request: Request) -> Optional[dict[str, str]]:
    if not isinstance(item, dict):
        return {"field": "request", "message": "Invalid value"}
    loc = item.get("loc") or ()
    error_type = str(item.get("type") or "")
    field = _field_from_loc(loc if isinstance(loc, (list, tuple)) else (), request)
    if error_type in {"json_invalid", "json_type"}:
        field = "body"
    message = _validation_message(item, field, error_type)
    return {"field": field, "message": message}


def _field_from_loc(loc: list | tuple, request: Request) -> str:
    """Keep schema field names and list indexes. Hide client-supplied keys."""
    parts = list(loc)
    source = parts[0] if parts and parts[0] in _LOCATION_PREFIXES else None
    if source is not None:
        parts = parts[1:]
    if not parts:
        return source or "request"

    current, names = _validation_context(request, source)
    safe: list[str] = []
    for piece in parts:
        if isinstance(piece, str) and current is None and piece in names:
            safe.append(piece)
            current = _annotation_for_name(request, source, piece)
            names = set()
            continue
        current = _unwrap_annotation(current)
        origin = get_origin(current)
        if isinstance(piece, int) and not isinstance(piece, bool) and origin in (list, tuple, set, frozenset):
            if 0 <= piece <= 10000:
                safe.append(str(piece))
            else:
                safe.append("index")
            args = get_args(current)
            current = args[0] if args else None
            continue
        if origin is dict:
            safe.append("value")
            args = get_args(current)
            current = args[1] if len(args) > 1 else None
            continue
        if isinstance(piece, str) and _is_model(current) and piece in current.model_fields:
            safe.append(piece)
            current = current.model_fields[piece].annotation
            continue
        safe.append("value")
        current = None
    return ".".join(safe)[:200] or "value"


def _validation_message(item: dict, field: str, error_type: str) -> str:
    if error_type in {"json_invalid", "json_type"}:
        return "Request body is not valid JSON"
    if _field_is_sensitive(field):
        return _sensitive_field_message(field)
    raw = item.get("msg") if isinstance(item.get("msg"), str) else ""
    message = _strip_value_error_prefix(raw)
    short = error_type.split(".")[-1]
    if error_type == "missing" and field not in {"body", "request", "query", "path", "header", "value"}:
        label = field.split(".")[-1].replace("_", " ")
        if label.isidentifier() or " " in label:
            return f"{label[:1].upper()}{label[1:]} is required" if label else "This field is required"
    if message in _REVIEWED_VALIDATION_MESSAGES:
        return message
    fallback = _VALIDATION_FALLBACK.get(short) or _VALIDATION_FALLBACK.get(error_type, "")
    return fallback or "Invalid value"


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


def _strip_value_error_prefix(message: str) -> str:
    text = message.strip()
    prefix = "Value error, "
    while text.startswith(prefix):
        text = text[len(prefix):].strip()
    return text


def _public_server_detail(status_code: int, detail: str) -> str:
    """Default-deny for 5xx. Only reviewed sentences and one seeded template pass."""
    fallback = _SAFE_SERVER_DETAILS.get(status_code, _GENERIC_SERVER_DETAIL)
    text = " ".join(detail.split()) if isinstance(detail, str) else ""
    allowed = _REVIEWED_SERVER_MESSAGES.get(status_code, frozenset())
    if text in allowed:
        return text
    if status_code == 500 and _LAB_DEPARTMENT_MESSAGE.fullmatch(text):
        return text
    return fallback


def _authorize_meta(code: Optional[str], meta: Any) -> Optional[dict]:
    """Keep metadata only for an explicit, reviewed business code."""
    if code != "DUPLICATE_HOSPITAL" or not isinstance(meta, dict):
        return None
    matches = meta.get("matches")
    if not isinstance(matches, list):
        return None
    cleaned = []
    for item in matches:
        if not isinstance(item, dict):
            continue
        kind = item.get("kind")
        if kind == "lead":
            fields = _LEAD_MATCH_FIELDS
        elif kind == "hospital":
            fields = _HOSPITAL_MATCH_FIELDS
        else:
            continue
        cleaned.append({name: _match_value(name, item.get(name)) for name in fields})
    return {"matches": cleaned}


def _match_value(name: str, value: Any) -> Any:
    if name == "reasons":
        if not isinstance(value, list):
            return []
        return [item for item in value if isinstance(item, str)][:20]
    if name == "id":
        if value is None or isinstance(value, int) and not isinstance(value, bool):
            return value
        return None
    if value is None or isinstance(value, str):
        return value
    return None


def _validation_context(request: Request, source: Optional[str]) -> tuple[Any, set[str]]:
    route = request.scope.get("route")
    dependant = getattr(route, "dependant", None)
    if dependant is None or source is None:
        return None, set()
    groups = {
        "body": getattr(dependant, "body_params", []),
        "query": getattr(dependant, "query_params", []),
        "path": getattr(dependant, "path_params", []),
        "header": getattr(dependant, "header_params", []),
        "cookie": getattr(dependant, "cookie_params", []),
    }
    params = list(groups.get(source) or [])
    names = {getattr(param, "name", "") for param in params}
    if source == "body" and len(params) == 1:
        return _param_annotation(params[0]), names
    return None, names


def _annotation_for_name(request: Request, source: Optional[str], name: str) -> Any:
    route = request.scope.get("route")
    dependant = getattr(route, "dependant", None)
    if dependant is None or source is None:
        return None
    groups = {
        "body": getattr(dependant, "body_params", []),
        "query": getattr(dependant, "query_params", []),
        "path": getattr(dependant, "path_params", []),
        "header": getattr(dependant, "header_params", []),
    }
    for param in groups.get(source) or []:
        if getattr(param, "name", None) == name:
            return _param_annotation(param)
    return None


def _param_annotation(param: Any) -> Any:
    if getattr(param, "type_", None) is not None:
        return param.type_
    field = getattr(param, "field_info", None)
    return getattr(field, "annotation", None)


def _unwrap_annotation(annotation: Any) -> Any:
    origin = get_origin(annotation)
    if origin in (Union, types.UnionType):
        args = [arg for arg in get_args(annotation) if arg is not type(None)]
        if len(args) == 1:
            return _unwrap_annotation(args[0])
    if origin is Annotated:
        args = get_args(annotation)
        if args:
            return _unwrap_annotation(args[0])
    return annotation


def _is_model(annotation: Any) -> bool:
    return isinstance(annotation, type) and hasattr(annotation, "model_fields")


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
