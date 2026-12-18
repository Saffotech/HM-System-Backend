"""Schema-derived contract checks. Not full business verification.

Cases come from docs/api-audit/generated/api_inventory.json scenario codes.
A passing case only proves the error contract for that input.
"""
import json
import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

os.environ.setdefault("DISABLE_BACKGROUND_WORKERS", "1")

from database import get_db
from main import app

INVENTORY = Path(__file__).resolve().parents[1] / "docs" / "api-audit" / "generated" / "api_inventory.json"
ISOLATED = "saffocare_pytest_isolated"


def _cases():
    rows = json.loads(INVENTORY.read_text(encoding="utf-8"))
    cases = []
    for row in rows:
        if not str(row["api_id"]).startswith("API-"):
            continue
        method = row["method"].lower()
        path = row["path"]
        api_id = row["api_id"]
        rules = set(row.get("shared_auth_rules") or [])
        if "AUTH-MISSING" in rules or row.get("security_declared"):
            cases.append((api_id, method, path, "missing-auth", None, None))
        if "AUTH-BAD" in rules or row.get("security_declared"):
            cases.append((api_id, method, path, "bad-auth", None, "not-a-token"))
        body_method = method in {"post", "put", "patch"}
        required_body = [
            field
            for field in row["fields"]
            if field["in"] == "body" and field["required"] and field["default"] is None
        ]
        if required_body and body_method:
            cases.append((api_id, method, path, "missing-body", {}, None))
        if body_method and any(field["in"] == "body" for field in row["fields"]):
            cases.append((api_id, method, path, "malformed-json", "{", None))
        seen = set()
        for field in row["fields"]:
            scenarios = set(field.get("scenarios") or [])
            name = field["field"]
            key = (field["in"], name)
            if key in seen:
                continue
            if field["in"] == "path" and "VR-WRONG-TYPE" in scenarios and field["type"] == "integer":
                seen.add(key)
                bad = path.replace("{" + name + "}", "abc")
                cases.append((api_id, method, bad, "bad-path-type", None, None))
                continue
            if field["in"] == "query":
                if "VR-BELOW-MIN" in scenarios and field["minimum"] is not None:
                    cases.append((api_id, method, path, "below-minimum", {name: field["minimum"] - 1}, None))
                if "VR-ABOVE-MAX" in scenarios and field["maximum"] is not None:
                    cases.append((api_id, method, path, "above-maximum", {name: field["maximum"] + 1}, None))
                if "VR-WRONG-TYPE" in scenarios and field["type"] in {"integer", "number"}:
                    cases.append((api_id, method, path, "wrong-query-type", {name: "abc"}, None))
                if "VR-ENUM" in scenarios and field.get("enum"):
                    cases.append((api_id, method, path, "bad-enum", {name: "not-a-declared-value"}, None))
            if field["in"] == "body" and body_method:
                if "VR-EMPTY" in scenarios and field["type"] == "string":
                    cases.append((api_id, method, path, "blank", {name: ""}, None))
                if "VR-WHITESPACE" in scenarios and field["type"] == "string":
                    cases.append((api_id, method, path, "whitespace", {name: "   "}, None))
                if "VR-ENUM" in scenarios and field.get("enum"):
                    cases.append((api_id, method, path, "bad-enum", {name: "not-a-declared-value"}, None))
                if "VR-NULL-DECLARED" in scenarios and field["required"]:
                    cases.append((api_id, method, path, "null", {name: None}, None))
                if "VR-WRONG-TYPE" in scenarios and field["type"] in {"integer", "number"}:
                    cases.append((api_id, method, path, "wrong-body-type", {name: "abc"}, None))
                if "VR-ABOVE-MAX" in scenarios and field["maximum"] is not None:
                    cases.append((api_id, method, path, "above-maximum", {name: field["maximum"] + 1}, None))
                if "VR-BELOW-MIN" in scenarios and field["minimum"] is not None:
                    cases.append((api_id, method, path, "below-minimum", {name: field["minimum"] - 1}, None))
    return cases


CASES = _cases()


def _isolated_url() -> str:
    from config import settings

    return settings.DATABASE_URL.rsplit("/", 1)[0] + "/" + ISOLATED


@pytest.fixture(scope="module")
def client():
    url = _isolated_url()
    engine = create_engine(url)
    with engine.connect() as connection:
        name = connection.execute(text("SELECT current_database()")).scalar()
    if name != ISOLATED:
        pytest.skip(f"refusing database {name}")
    factory = sessionmaker(bind=engine, autocommit=False, autoflush=False)

    def override():
        db = factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override
    try:
        yield TestClient(app, raise_server_exceptions=False)
    finally:
        app.dependency_overrides.pop(get_db, None)
        engine.dispose()


def _error_body(response, secret: str | None = None):
    body = response.json()
    assert isinstance(body.get("detail"), str) and body["detail"]
    assert isinstance(body.get("code"), str) and body["code"]
    assert isinstance(body.get("errors"), list)
    raw = response.text.lower()
    assert "traceback" not in raw
    assert "sqlalchemy.exc" not in raw
    if secret:
        assert secret not in response.text
    return body


@pytest.mark.parametrize(
    ("api_id", "method", "path", "kind", "payload", "token"),
    CASES,
    ids=[f"{item[0]}-{item[3]}-{index}" for index, item in enumerate(CASES)],
)
def test_schema_derived_error_contract(client, api_id, method, path, kind, payload, token):
    headers = {}
    kwargs = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if kind == "malformed-json":
        headers["Content-Type"] = "application/json"
        kwargs["content"] = payload
    elif kind in {"below-minimum", "above-maximum", "wrong-query-type", "bad-enum"} and not isinstance(payload, dict):
        pass
    elif kind in {"below-minimum", "above-maximum", "wrong-query-type"} or (
        kind == "bad-enum" and method == "get"
    ):
        kwargs["params"] = payload
    elif isinstance(payload, dict):
        kwargs["json"] = payload
    if headers:
        kwargs["headers"] = headers
    response = getattr(client, method)(path, **kwargs)
    if response.status_code >= 500:
        pytest.fail(f"{api_id} {kind} {response.status_code} {response.text[:300]}")
    if kind == "missing-auth":
        assert response.status_code == 401, (api_id, response.status_code, response.text[:200])
        assert _error_body(response, secret=token)["code"] == "UNAUTHORIZED"
        return
    if kind == "bad-auth":
        # Multipart routes parse required form fields before the auth dependency.
        assert response.status_code in {401, 422}, (api_id, response.status_code, response.text[:200])
        _error_body(response, secret=token)
        return
    assert response.status_code in {400, 401, 403, 404, 409, 415, 422}, (
        api_id,
        kind,
        response.status_code,
        response.text[:200],
    )
    if response.headers.get("content-type", "").startswith("application/json"):
        _error_body(response, secret=token)
