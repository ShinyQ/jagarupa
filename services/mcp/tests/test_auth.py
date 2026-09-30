from __future__ import annotations

import pytest
from starlette.testclient import TestClient

from app.main import create_app
from app.settings import Settings
from tests.mcp_helpers import initialize


def test_healthz_is_open(client: TestClient) -> None:
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.parametrize("headers", [{}, {"x-api-key": "wrong"}, {"x-api-key": ""}])
def test_mcp_rejects_missing_or_wrong_key(client: TestClient, headers: dict[str, str]) -> None:
    response = client.post("/mcp", json={}, headers=headers)
    assert response.status_code == 401
    assert response.json() == {"error": "unauthorized"}


@pytest.mark.parametrize("key", ["new", "old"])
def test_either_key_is_accepted_during_rotation(client: TestClient, key: str) -> None:
    response = initialize(client, key)
    assert 200 <= response.status_code < 300


def test_required_without_keys_rejects_everything_but_healthz() -> None:
    settings = Settings(_env_file=None, mcp_api_keys="", mcp_allowed_hosts="testserver")
    with TestClient(create_app(settings)) as client:
        assert client.get("/healthz").status_code == 200
        assert client.post("/mcp", json={}, headers={"x-api-key": ""}).status_code == 401
        assert client.get("/anything", headers={"x-api-key": "k"}).status_code == 401
