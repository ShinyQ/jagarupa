"""001 FR-005a: `POST /api/v1/auth/password` request and response shape in the frozen snapshot."""

from __future__ import annotations

import json

from app.core.errors import ERROR_STATUS
from scripts.export_openapi import SNAPSHOT

PATH = "/api/v1/auth/password"


def _spec() -> dict:
    return json.loads(SNAPSHOT.read_text(encoding="utf-8"))


def _schema(spec: dict, ref: str) -> dict:
    return spec["components"]["schemas"][ref.rsplit("/", 1)[-1]]


def test_password_login_operation_is_frozen():
    spec = _spec()
    op = spec["paths"][PATH]["post"]
    assert op["operationId"] == "passwordLogin"
    assert set(spec["paths"][PATH]) == {"post"}
    headers = {p["name"] for p in op["parameters"] if p["in"] == "header"}
    assert {"X-JR-User-Id", "X-JR-Tenant-Id", "X-JR-Demo"} <= headers


def test_request_schema_is_closed_and_bounded():
    spec = _spec()
    ref = spec["paths"][PATH]["post"]["requestBody"]["content"]["application/json"]["schema"]
    req = _schema(spec, ref["$ref"])
    assert req["additionalProperties"] is False
    assert set(req["properties"]) == {"email", "password", "clientIp"}
    assert set(req["required"]) == {"email", "password"}
    assert req["properties"]["password"]["maxLength"] == 256
    assert req["properties"]["email"]["maxLength"] == 320


def test_response_schema_never_carries_secrets():
    spec = _spec()
    ref = spec["paths"][PATH]["post"]["responses"]["200"]["content"]["application/json"]["schema"]
    res = _schema(spec, ref["$ref"])
    assert set(res["properties"]) == {"userId", "activeTenantId", "email", "displayName"}
    names = [name.lower() for name in res["properties"]]
    assert not any("password" in name or "hash" in name for name in names)


def test_error_codes_are_registered():
    assert ERROR_STATUS["INVALID_CREDENTIALS"] == 401
    assert ERROR_STATUS["PASSWORD_LOGIN_DISABLED"] == 403
    assert ERROR_STATUS["RATE_LIMITED"] == 429
