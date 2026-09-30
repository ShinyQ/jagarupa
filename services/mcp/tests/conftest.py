from __future__ import annotations

import json
import time
import uuid
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from starlette.testclient import TestClient

from app.config import Limits
from app.main import create_app
from app.settings import Settings

REPO_ROOT = Path(__file__).resolve().parents[3]
EXAMPLES = REPO_ROOT / "contracts" / "campaign-library" / "examples"
KEY_ID = "https://kv-jr-test.vault.azure.net/keys/mcp-tenant-context-signer"
WORKFLOW_KEYS = "wf-new,wf-old"
TENANT_A = "t-umkm-busari"
TENANT_B = "t-tenant-b"
TENANT_KEY_A = "a" * 64
TENANT_KEY_A_OLD = "b" * 64
TENANT_KEY_B = "c" * 64
RUN_ID = "r-01JRUN0000000000000001"


def example(name: str) -> dict[str, Any]:
    return json.loads((EXAMPLES / name).read_text(encoding="utf-8"))


VALIDATE_OUTPUT = {
    "channelId": "shopee_main",
    "catalogVersion": 3,
    "packVerified": True,
    "summary": "pass",
    "results": [
        {"ruleId": "CH-001", "status": "pass", "severity": "BLOCKER", "messageKey": "ch.size.ok"}
    ],
}


def api_outputs() -> dict[str, dict[str, Any]]:
    return {
        "find_similar_assets": example("find_similar_assets.output.json"),
        "list_campaigns": example("list_campaigns.output.json"),
        "save_asset": example("save_asset.output.json"),
        "validate_channel_spec": VALIDATE_OUTPUT,
    }


class SignerKeys:
    """Current version v2 and previous v1, as Key Vault would return them."""

    def __init__(self) -> None:
        self.private = {v: ec.generate_private_key(ec.SECP256R1()) for v in ("v1", "v2")}
        self.loads = 0

    def load(self) -> dict[str, ec.EllipticCurvePublicKey]:
        self.loads += 1
        return {version: key.public_key() for version, key in self.private.items()}


class TenantKeys:
    def load(self, tenant_ids: list[str]) -> dict[str, str]:
        values = {TENANT_A: f"{TENANT_KEY_A},{TENANT_KEY_A_OLD}", TENANT_B: TENANT_KEY_B}
        return {tid: values[tid] for tid in tenant_ids if tid in values}


class FakeApi:
    """The api internal tool service; records every forwarded request."""

    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []
        self.outputs = api_outputs()
        self.status = 200
        self.error_code = ""
        self.timeout = False

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self.timeout:
            raise httpx.ReadTimeout("slow", request=request)
        tool = request.url.path.rsplit("/", 1)[-1]
        if self.status != 200:
            return httpx.Response(
                self.status, json={"error": {"code": self.error_code, "message": "x"}}
            )
        return httpx.Response(200, json=self.outputs[tool])


@pytest.fixture
def signer() -> SignerKeys:
    return SignerKeys()


@pytest.fixture
def fake_api() -> FakeApi:
    return FakeApi()


@pytest.fixture
def make_token(signer: SignerKeys) -> Callable[..., str]:
    def make(
        tid: str = TENANT_A,
        *,
        run: str | None = RUN_ID,
        version: str = "v2",
        kid: str | None = None,
        private: ec.EllipticCurvePrivateKey | None = None,
        typ: str = "jr-tct+jwt",
        **overrides: Any,
    ) -> str:
        now = int(time.time())
        claims: dict[str, Any] = {
            "iss": "jr-api",
            "aud": "jr-mcp",
            "cls": "workflow",
            "tid": tid,
            "iat": now,
            "nbf": now,
            "exp": now + 300,
            "jti": uuid.uuid4().hex,
        }
        if run is not None:
            claims["run"] = run
        claims.update(overrides)
        claims = {key: value for key, value in claims.items() if value is not None}
        return jwt.encode(
            claims,
            private or signer.private[version],
            algorithm="ES256",
            headers={"kid": kid or f"{KEY_ID}/{version}", "typ": typ},
        )

    return make


def make_settings(**overrides: Any) -> Settings:
    values: dict[str, Any] = {
        "mcp_api_keys": WORKFLOW_KEYS,
        "mcp_require_api_key": True,
        "mcp_allowed_hosts": "testserver",
        "mcp_tenant_key_secrets": f"{TENANT_A},{TENANT_B}",
        "mcp_signer_key_id": KEY_ID,
        "internal_api_url": "http://api.internal",
        **overrides,
    }
    return Settings(_env_file=None, **values)


async def _token() -> str:
    return "entra-test-token"


@pytest.fixture
def build_client(signer: SignerKeys, fake_api: FakeApi) -> Iterator[Callable[..., TestClient]]:
    clients: list[TestClient] = []

    def build(limits: Limits | None = None, **overrides: Any) -> TestClient:
        app = create_app(
            make_settings(**overrides),
            limits=limits,
            signer_keys=signer,
            tenant_key_source=TenantKeys(),
            token_provider=_token,
            api_transport=httpx.MockTransport(fake_api.handler),
        )
        client = TestClient(app)
        client.__enter__()
        clients.append(client)
        return client

    yield build
    for client in clients:
        client.__exit__(None, None, None)


@pytest.fixture
def client(build_client: Callable[..., TestClient]) -> TestClient:
    return build_client()


@pytest.fixture
def workflow_headers(make_token: Callable[..., str]) -> dict[str, str]:
    return {"x-api-key": "wf-new", "x-jr-tenant-context": make_token()}


@pytest.fixture
def tenant_headers() -> dict[str, str]:
    return {"x-api-key": TENANT_KEY_A}


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"
