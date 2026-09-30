"""Shared fixtures: an api wired to in-process repository doubles, two UMKM tenants A and B and
the demo tenant, plus `client_for(...)` that sends the headers the web tier would build."""

from __future__ import annotations

import asyncio
import os
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass

import httpx
import pytest

from app.core.config import DEMO_TENANT_ID, DEMO_USER_ID, Settings
from app.services import Services
from app.tenancy.context import TenantContext
from app.tenancy.models import Membership, Tenant
from main import create_app
from tests.doubles import (
    FakeCallerVerifier,
    FakeContentSafety,
    MemApprovalRepository,
    MemAuditRepository,
    MemEventRepository,
    MemGenerationRepository,
    MemImageBlobStore,
    MemLedgerRepository,
    MemRunRepository,
    MemTenantRepository,
    MemUsageRepository,
    MemUserRepository,
    ScriptedAdapter,
)

TENANT_A = "t-umkm-alpha"
TENANT_B = "t-umkm-bravo"
USER_A = "u-alpha"
USER_B = "u-bravo"


def pytest_collection_modifyitems(config, items):  # noqa: ARG001
    if os.environ.get("JR_LIVE_TESTS") == "1":
        return
    skip = pytest.mark.skip(reason="live test: set JR_LIVE_TESTS=1 against dev")
    for item in items:
        if "live" in item.keywords:
            item.add_marker(skip)


async def _no_token() -> str:
    return "test-token"


async def fast_sleep(_: float) -> None:
    await asyncio.sleep(0)


def make_settings(**overrides) -> Settings:
    base = {
        "demo_login_enabled": True,
        "seller_allowlist": "sari@example.com,@umkm.example",
        "run_global_concurrency": 2,
        "run_stream_max_seconds": 5,
        "run_stream_ping_seconds": 15,
        # Image engines at a test-friendly pace (the limiter itself is tested with a clock).
        "image_rate_limits_rpm": '{"gpt-image-2":1000,"gpt-image-2.5-flare":1000,'
        '"flux-2-pro":1000,"mai-image-2.6-flash":1000}',
    }
    base.update(overrides)
    return Settings(_env_file=None, **base)


@dataclass
class Env:
    services: Services
    app: object
    tenants: MemTenantRepository
    users: MemUserRepository
    runs: MemRunRepository
    events: MemEventRepository
    ledger: MemLedgerRepository
    audit: MemAuditRepository
    client_for: Callable[..., httpx.AsyncClient]

    def ctx(self, tenant_id: str) -> TenantContext:
        doc = self.tenants.tenants[tenant_id]
        return TenantContext.system_for(Tenant.model_validate(doc))


async def build_env(settings: Settings | None = None, gate=None, **extra_services) -> Env:
    settings = settings or make_settings()
    repos = {
        "tenants": MemTenantRepository(),
        "users": MemUserRepository(),
        "run_repo": MemRunRepository(),
        "event_repo": MemEventRepository(),
        "ledger_repo": MemLedgerRepository(),
        "audit_repo": MemAuditRepository(),
    }
    kwargs = dict(
        settings=settings, caller_verifier=FakeCallerVerifier(), sleep=fast_sleep, **repos
    )
    kwargs.update(
        approval_repo=MemApprovalRepository(),
        image_generations=MemGenerationRepository(),
        image_usage=MemUsageRepository(),
        image_blobs=MemImageBlobStore(),
        content_safety=FakeContentSafety(),
        image_registry_options={
            "adapters": {k: ScriptedAdapter for k in ("aoai", "bfl", "mai")},
            "token": _no_token,
        },
    )
    if gate is not None:
        kwargs["gate"] = gate
    kwargs.update(extra_services)
    services = Services(**kwargs)
    app = create_app(services=services)

    for tenant_id, user_id, credits in ((TENANT_A, USER_A, 20), (TENANT_B, USER_B, 20)):
        tenant = Tenant(
            tenant_id=tenant_id,
            display_name=tenant_id,
            settings=services.catalog.default_settings(),
        )
        await repos["tenants"].system_create_tenant(
            tenant, Membership(tenant_id=tenant_id, user_id=user_id)
        )
        await services.ledger.grant(TenantContext.system_for(tenant), credits, "test_grant")
    await services.tenancy.ensure_demo_tenant()

    def client_for(
        tenant_id: str | None = TENANT_A,
        user_id: str = USER_A,
        demo: bool = False,
        token: str | None = FakeCallerVerifier.TOKEN,
        extra: dict[str, str] | None = None,
    ) -> httpx.AsyncClient:
        headers = {"X-JR-User-Id": user_id, "X-JR-Demo": "1" if demo else "0"}
        if tenant_id:
            headers["X-JR-Tenant-Id"] = tenant_id
        if token:
            headers["Authorization"] = f"Bearer {token}"
        headers.update(extra or {})
        return httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://api", headers=headers
        )

    return Env(
        services=services,
        app=app,
        tenants=repos["tenants"],
        users=repos["users"],
        runs=repos["run_repo"],
        events=repos["event_repo"],
        ledger=repos["ledger_repo"],
        audit=repos["audit_repo"],
        client_for=client_for,
    )


@pytest.fixture
async def env() -> AsyncIterator[Env]:
    built = await build_env()
    yield built
    await built.services.runs.shutdown()


def demo_client(env: Env) -> httpx.AsyncClient:
    return env.client_for(DEMO_TENANT_ID, DEMO_USER_ID, demo=True)


async def wait_terminal(env: Env, tenant_id: str, run_id: str, timeout: float = 5.0) -> dict:
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while loop.time() < deadline:
        doc = env.runs.runs.get((tenant_id, run_id))
        if doc and doc["state"] in ("succeeded", "failed", "cancelled", "blocked"):
            return doc
        await asyncio.sleep(0.01)
    raise AssertionError(f"run {run_id} did not finish")


def parse_sse(body: str) -> list[dict]:
    import json

    events = []
    for block in body.replace("\r\n", "\n").split("\n\n"):
        data = [line[5:].strip() for line in block.split("\n") if line.startswith("data:")]
        if data:
            events.append(json.loads("\n".join(data)))
    return events
