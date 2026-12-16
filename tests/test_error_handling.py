"""Central error contract. Uses a throwaway app so hospital data is never touched."""

import os
from types import SimpleNamespace

import pytest
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordBearer
from fastapi.testclient import TestClient
from jose import JWTError, jwt
from pydantic import BaseModel, EmailStr, field_validator

os.environ.setdefault("DISABLE_BACKGROUND_WORKERS", "1")

from http_errors import (  # noqa: E402
    APIError,
    install_openapi,
    module_access_denied_response,
    register_exception_handlers,
)
from jwt_token import ALGORITHM, SECRET_KEY, decode_access_token  # noqa: E402


def _app() -> FastAPI:
    application = FastAPI()
    register_exception_handlers(application)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.get("/ok")
    def ok():
        return {"message": "Hospital api running.."}

    @application.get("/bulk-like")
    def bulk_like():
        return {
            "success": True,
            "created": 1,
            "skipped": [{"nurse_id": 9, "reason": "overlap"}],
            "errors": [{"nurse_id": 4, "message": "already assigned"}],
            "ids": [3],
        }

    @application.get("/boom")
    def boom(status_code: int = 400, detail: str = "Patient not found"):
        headers = None
        if status_code == 401:
            headers = {"WWW-Authenticate": "Bearer", "Content-Length": "999", "Content-Type": "text/plain"}
        if status_code == 429:
            headers = {"Retry-After": "12"}
        raise HTTPException(status_code=status_code, detail=detail, headers=headers)

    @application.get("/coded")
    def coded():
        raise APIError(
            409,
            "This hospital matches an existing lead or a hospital that is already registered.",
            code="DUPLICATE_HOSPITAL",
            meta={
                "matches": [
                    {
                        "kind": "lead",
                        "id": 7,
                        "visibility": "mine",
                        "name": "City Hospital",
                        "status": "New",
                        "reasons": ["Same hospital name"],
                    }
                ]
            },
        )

    @application.get("/odd-detail")
    def odd_detail():
        raise HTTPException(status_code=400, detail=object())

    @application.get("/dict-detail")
    def dict_detail():
        raise HTTPException(
            status_code=409,
            detail={
                "message": "This hospital matches an existing lead or a hospital that is already registered.",
                "matches": [{"kind": "hospital", "id": 2, "name": "City Hospital", "city": "Pune", "reasons": ["Same email"]}],
            },
        )

    @application.get("/sql")
    def sql():
        raise HTTPException(
            status_code=500,
            detail='(psycopg2.errors.SyntaxError) SELECT secret FROM patients',
        )

    @application.get("/crash")
    def crash():
        raise RuntimeError("SELECT password FROM users WHERE aadhaar = '123412341234'")

    @application.get("/empty")
    def empty():
        raise HTTPException(status_code=204)

    @application.post("/validate")
    def validate(payload: "SampleIn"):
        return payload

    @application.get("/secure")
    def secure(token: str = Depends(OAuth2PasswordBearer(tokenUrl="/auth/login"))):
        try:
            decode_access_token(token)
        except JWTError:
            raise HTTPException(
                status_code=401,
                detail="Could not validate credentials",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return {"ok": True}

    @application.get("/bad-response", response_model=StrictOut)
    def bad_response():
        return {"nope": "x"}

    install_openapi(application)
    return application


class SampleIn(BaseModel):
    phone: str
    blood_group: str
    email: EmailStr | None = None
    password: str | None = None
    otp: str | None = None
    aadhaar_number: str | None = None
    access_token: str | None = None
    nested: "NestedIn | None" = None
    items: list["NestedIn"] = []

    @field_validator("blood_group")
    @classmethod
    def known_group(cls, value: str) -> str:
        if value not in {"A+", "O+"}:
            raise ValueError("Invalid blood group")
        return value

    @field_validator("password")
    @classmethod
    def password_rule(cls, value: str | None) -> str | None:
        if value is not None and len(value) < 20:
            raise ValueError(f"Password {value} is too short")
        return value

    @field_validator("otp")
    @classmethod
    def otp_rule(cls, value: str | None) -> str | None:
        if value is not None and value != "000000":
            raise ValueError(f"OTP {value} is wrong")
        return value

    @field_validator("aadhaar_number")
    @classmethod
    def aadhaar_rule(cls, value: str | None) -> str | None:
        if value is not None and len(value) != 12:
            raise ValueError(f"Aadhaar {value} is invalid")
        return value

    @field_validator("access_token")
    @classmethod
    def token_rule(cls, value: str | None) -> str | None:
        if value is not None and value != "ok":
            raise ValueError(f"Token {value} is invalid")
        return value


class NestedIn(BaseModel):
    blood_group: str

    @field_validator("blood_group")
    @classmethod
    def known_group(cls, value: str) -> str:
        if value not in {"A+", "O+"}:
            raise ValueError("Invalid blood group")
        return value


class StrictOut(BaseModel):
    name: str


SampleIn.model_rebuild()


@pytest.fixture()
def client():
    return TestClient(_app(), raise_server_exceptions=False)


def _assert_contract(body: dict):
    assert isinstance(body["detail"], str) and body["detail"]
    assert isinstance(body["code"], str) and body["code"]
    assert isinstance(body["errors"], list)


@pytest.mark.parametrize(
    ("status_code", "code"),
    [
        (400, "BAD_REQUEST"),
        (401, "UNAUTHORIZED"),
        (403, "PERMISSION_DENIED"),
        (404, "NOT_FOUND"),
        (409, "CONFLICT"),
        (422, "VALIDATION_ERROR"),
        (429, "RATE_LIMIT_EXCEEDED"),
        (500, "INTERNAL_SERVER_ERROR"),
        (503, "SERVICE_UNAVAILABLE"),
    ],
)
def test_manual_http_errors_keep_status_and_message(client, status_code, code):
    response = client.get("/boom", params={"status_code": status_code, "detail": "Patient not found"})
    assert response.status_code == status_code
    body = response.json()
    _assert_contract(body)
    if status_code >= 500:
        assert "psycopg" not in body["detail"].lower()
        assert body["errors"] == []
    else:
        assert body["detail"] == "Patient not found"
        assert body["code"] == code
        assert body["errors"] == []
        assert "meta" not in body


def test_auth_headers_are_kept_and_stale_body_headers_are_not(client):
    response = client.get("/boom", params={"status_code": 401, "detail": "Could not validate credentials"})
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    assert response.headers["content-type"].startswith("application/json")
    assert response.headers.get("content-length") != "999"
    assert response.json()["code"] == "UNAUTHORIZED"


def test_retry_after_is_preserved(client):
    response = client.get("/boom", params={"status_code": 429, "detail": "Too many requests"})
    assert response.headers["retry-after"] == "12"
    assert response.json()["code"] == "RATE_LIMIT_EXCEEDED"


def test_missing_token(client):
    response = client.get("/secure")
    assert response.status_code == 401
    body = response.json()
    assert body["code"] == "UNAUTHORIZED"
    assert isinstance(body["detail"], str)
    assert response.headers["www-authenticate"].lower().startswith("bearer")


def test_invalid_and_expired_tokens(client):
    invalid = client.get("/secure", headers={"Authorization": "Bearer not-a-token"})
    assert invalid.status_code == 401
    assert invalid.json()["code"] == "UNAUTHORIZED"
    assert "not-a-token" not in invalid.text

    expired = jwt.encode(
        {"sub": "1", "type": "access", "session_exp": 1, "exp": 1},
        SECRET_KEY,
        algorithm=ALGORITHM,
    )
    rejected = client.get("/secure", headers={"Authorization": f"Bearer {expired}"})
    assert rejected.status_code == 401
    assert rejected.json()["detail"] == "Could not validate credentials"
    assert expired not in rejected.text


def test_middleware_module_denial_shape():
    import json

    response = module_access_denied_response("Module access denied: opd")
    assert response.status_code == 403
    body = json.loads(response.body)
    assert body == {
        "detail": "Module access denied: opd",
        "code": "PERMISSION_DENIED",
        "errors": [],
    }


def test_framework_404_and_405(client):
    missing = client.get("/does-not-exist")
    assert missing.status_code == 404
    assert missing.json()["code"] == "NOT_FOUND"
    _assert_contract(missing.json())

    method = client.post("/ok")
    assert method.status_code == 405
    assert method.json()["code"] == "METHOD_NOT_ALLOWED"
    assert "allow" in {key.lower() for key in method.headers}


def test_single_and_multiple_validation_errors(client):
    one = client.post("/validate", json={"phone": "9999999999", "blood_group": "Z"})
    assert one.status_code == 422
    body = one.json()
    assert body["code"] == "VALIDATION_ERROR"
    assert body["detail"] == "Invalid blood group"
    assert body["errors"] == [{"field": "blood_group", "message": "Invalid blood group"}]
    assert "ctx" not in one.text
    assert "Value error" not in body["detail"]

    many = client.post("/validate", json={"blood_group": "Z"})
    assert many.status_code == 422
    many_body = many.json()
    assert many_body["detail"] == "Request validation failed"
    fields = {item["field"] for item in many_body["errors"]}
    assert "phone" in fields
    assert "blood_group" in fields
    phone = next(item for item in many_body["errors"] if item["field"] == "phone")
    assert phone["message"] == "Phone is required"


def test_nested_fields_email_and_malformed_json(client):
    nested = client.post(
        "/validate",
        json={
            "phone": "9999999999",
            "blood_group": "A+",
            "email": "not-an-email",
            "nested": {"blood_group": "nope"},
            "items": [{"blood_group": "nope"}],
        },
    )
    assert nested.status_code == 422
    fields = {item["field"]: item["message"] for item in nested.json()["errors"]}
    assert "email" in fields
    assert fields["nested.blood_group"] == "Invalid blood group"
    assert fields["items.0.blood_group"] == "Invalid blood group"
    assert "not-an-email" not in nested.text

    broken = client.post("/validate", content=b"{", headers={"Content-Type": "application/json"})
    assert broken.status_code == 422
    broken_body = broken.json()
    assert broken_body["errors"][0]["field"] == "body"
    assert broken_body["errors"][0]["message"] == "Request body is not valid JSON"
    assert "{" not in broken_body["detail"]


def test_sensitive_validation_values_are_not_returned(client):
    secret_password = "SuperSecretPassword"
    secret_otp = "948231"
    secret_aadhaar = "1234123412345"
    secret_token = "header.payload.signature"
    response = client.post(
        "/validate",
        json={
            "phone": "9999999999",
            "blood_group": "A+",
            "password": secret_password,
            "otp": secret_otp,
            "aadhaar_number": secret_aadhaar,
            "access_token": secret_token,
        },
    )
    assert response.status_code == 422
    text = response.text
    for secret in (secret_password, secret_otp, secret_aadhaar, secret_token):
        assert secret not in text
    messages = {item["field"]: item["message"] for item in response.json()["errors"]}
    assert messages["password"] == "Password is invalid"
    assert messages["otp"] == "OTP is invalid"
    assert messages["aadhaar_number"] == "Aadhaar number is invalid"
    assert messages["access_token"] == "Token is invalid"


def test_unknown_detail_type_does_not_crash(client):
    response = client.get("/odd-detail")
    assert response.status_code == 400
    body = response.json()
    _assert_contract(body)
    assert body["code"] == "BAD_REQUEST"
    assert "object at" not in body["detail"]


def test_unexpected_exception_is_generic(client):
    response = client.get("/crash")
    assert response.status_code == 500
    body = response.json()
    assert body == {
        "detail": "Something went wrong. Please try again later.",
        "code": "INTERNAL_SERVER_ERROR",
        "errors": [],
    }
    assert "password" not in response.text
    assert "aadhaar" not in response.text
    assert "Traceback" not in response.text


def test_explicit_500_hides_sql(client):
    response = client.get("/sql")
    assert response.status_code == 500
    assert response.json()["detail"] == "Something went wrong. Please try again later."
    assert "SELECT" not in response.text
    assert "psycopg" not in response.text


def test_response_validation_stays_a_server_error(client):
    response = client.get("/bad-response")
    assert response.status_code == 500
    assert response.json()["code"] == "INTERNAL_SERVER_ERROR"


def test_cors_header_on_error(client):
    response = client.get("/missing", headers={"Origin": "http://localhost:5173"})
    assert response.status_code == 404
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert response.json()["code"] == "NOT_FOUND"


def test_duplicate_hospital_meta_matches(client):
    response = client.get("/coded")
    assert response.status_code == 409
    body = response.json()
    assert body["code"] == "DUPLICATE_HOSPITAL"
    assert body["detail"].startswith("This hospital matches")
    assert body["errors"] == []
    assert body["meta"]["matches"][0]["id"] == 7
    assert body["meta"]["matches"][0]["reasons"] == ["Same hospital name"]

    legacy = client.get("/dict-detail")
    assert legacy.status_code == 409
    assert legacy.json()["code"] == "DUPLICATE_HOSPITAL"
    assert legacy.json()["meta"]["matches"][0]["city"] == "Pune"


def test_bodyless_status_stays_empty(client):
    response = client.get("/empty")
    assert response.status_code == 204
    assert response.content == b""


def test_success_and_partial_success_are_not_rewritten(client):
    ok = client.get("/ok")
    assert ok.status_code == 200
    assert ok.json() == {"message": "Hospital api running.."}

    bulk = client.get("/bulk-like")
    assert bulk.status_code == 200
    body = bulk.json()
    assert body["success"] is True
    assert "code" not in body
    assert body["errors"][0]["nurse_id"] == 4
    assert body["skipped"][0]["reason"] == "overlap"


def test_openapi_documents_error_schema(client):
    schema = client.get("/openapi.json").json()
    components = schema["components"]["schemas"]
    assert "ErrorResponse" in components
    assert "FieldError" in components
    validation = schema["paths"]["/validate"]["post"]["responses"]["422"]
    assert validation["content"]["application/json"]["schema"]["$ref"] == "#/components/schemas/ErrorResponse"
    assert "401" not in schema["paths"]["/ok"]["get"]["responses"]


def test_create_lead_preserves_duplicate_matches():
    from Models.lead import Lead
    from Models.tenant import Tenant
    from Schemas.lead_schema import LeadCreate
    from Services.lead_service import create_lead

    existing = SimpleNamespace(
        id=11,
        hospital_name="City Hospital",
        contact_email="desk@city.example",
        hospital_email=None,
        contact_phone="9999999999",
        assigned_to=5,
        status="New",
    )
    hospital = SimpleNamespace(
        id=22,
        name="City Hospital",
        email="desk@city.example",
        phone="9999999999",
        city="Pune",
    )

    class _Query:
        def __init__(self, rows):
            self._rows = rows

        def all(self):
            return self._rows

    class _Db:
        def query(self, model):
            if model is Lead:
                return _Query([existing])
            if model is Tenant:
                return _Query([hospital])
            return _Query([])

    actor = SimpleNamespace(id=5, tenant_id=None)
    data = LeadCreate(
        hospital_name="City Hospital",
        hospital_type="General",
        source="Website",
        priority="Medium",
        contact_person="Ada",
        contact_phone="9999999999",
        contact_email="desk@city.example",
        city="Pune",
    )
    with pytest.raises(APIError) as caught:
        create_lead(_Db(), data, actor)
    error = caught.value
    assert error.status_code == 409
    assert error.error_code == "DUPLICATE_HOSPITAL"
    kinds = {item["kind"] for item in error.error_meta["matches"]}
    assert kinds == {"lead", "hospital"}
    lead_match = next(item for item in error.error_meta["matches"] if item["kind"] == "lead")
    assert lead_match["id"] == 11
    assert lead_match["name"] == "City Hospital"
    assert "Same hospital name" in lead_match["reasons"]
    hospital_match = next(item for item in error.error_meta["matches"] if item["kind"] == "hospital")
    assert hospital_match["city"] == "Pune"
    assert hospital_match["id"] == 22


def test_authorization_message_is_preserved(client):
    response = client.get(
        "/boom",
        params={"status_code": 403, "detail": "This account is not linked to a hospital"},
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "This account is not linked to a hospital"
    assert response.json()["code"] == "PERMISSION_DENIED"


def test_live_app_health_uploads_and_openapi():
    from main import app

    live = TestClient(app, raise_server_exceptions=False)
    health = live.get("/health")
    assert health.status_code == 200
    payload = health.json()
    assert payload["api"] == "ok"
    assert "database" in payload
    assert "code" not in payload

    home = live.get("/")
    assert home.status_code == 200
    assert home.json() == {"message": "Hospital api running.."}

    blocked = live.get("/uploads/legal_documents/secret.pdf")
    assert blocked.status_code == 404
    assert blocked.content == b""

    missing = live.get("/no-such-api")
    assert missing.status_code == 404
    assert missing.json()["code"] == "NOT_FOUND"

    schema = live.get("/openapi.json").json()
    lead = schema["paths"]["/crm/leads"]["post"]["responses"]["409"]
    assert lead["content"]["application/json"]["schema"]["$ref"].endswith("DuplicateHospitalErrorResponse")
    assert "ErrorResponse" in schema["components"]["schemas"]
