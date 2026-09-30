from __future__ import annotations

from starlette.testclient import TestClient

from app.main import create_app
from tests.conftest import make_settings


def test_healthz_is_open(client: TestClient) -> None:
    response = client.get("/healthz", headers={"host": "evil.example"})
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_required_without_keys_rejects_everything_but_healthz() -> None:
    settings = make_settings(mcp_api_keys="", mcp_tenant_key_secrets="", mcp_signer_key_id="")
    with TestClient(create_app(settings)) as client:
        assert client.get("/healthz").status_code == 200
        assert client.post("/mcp", json={}, headers={"x-api-key": ""}).status_code == 401
        assert client.get("/anything", headers={"x-api-key": "k"}).status_code == 401
