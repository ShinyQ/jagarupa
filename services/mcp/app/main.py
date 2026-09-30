"""JagaRupa MCP server "jagarupa": stateless streamable HTTP at /mcp (feature 011).

Four tools published from the frozen contracts in contracts/mcp/. The server authenticates and
resolves the tenant, rate limits, validates arguments, forwards to the api internal tool service,
sanitizes and validates outputs. It holds no data access of its own (research R2).
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import anyio
import httpx
from mcp.server.lowlevel import Server
from mcp.server.transport_security import TransportSecuritySettings
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Mount, Route
from starlette.types import ASGIApp

from app.api_client import ApiClient, EntraTokenProvider, TokenProvider
from app.auth.caller import CallerResolver
from app.auth.keys import KeyRing
from app.auth.tenant_keys import KeyVaultTenantKeySource, TenantKeyMap, TenantKeySource
from app.auth.token import KeyVaultSignerKeySource, SignerKeySource, TokenVerifier
from app.config import DEFAULT_CONFIG_DIR, Limits, load_limits, load_tool_policy
from app.contracts import contracts_dir, load_contracts
from app.gateway import GatewayMiddleware
from app.limits import RateLimiter
from app.settings import Settings, get_settings
from app.telemetry import configure_telemetry
from app.tools import ToolService

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger(__name__)

SERVER_NAME = "jagarupa"
SERVER_VERSION = "0.11.0"
LOCAL_HOSTS = ["localhost:*", "127.0.0.1:*", "[::1]:*", "localhost", "127.0.0.1"]


def _transport_security(settings: Settings) -> TransportSecuritySettings:
    # No browser origin is ever allowed: callers are the api and Foundry, never a browser.
    return TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=[*settings.allowed_hosts, *LOCAL_HOSTS],
        allowed_origins=[],
    )


async def healthz(_: Request) -> JSONResponse:
    return JSONResponse({"status": "ok"})


def _credential(settings: Settings) -> Any:
    from azure.identity import DefaultAzureCredential

    return DefaultAzureCredential(managed_identity_client_id=settings.azure_client_id or None)


def create_app(
    settings: Settings | None = None,
    *,
    signer_keys: SignerKeySource | None = None,
    tenant_key_source: TenantKeySource | None = None,
    token_provider: TokenProvider | None = None,
    api_transport: httpx.AsyncBaseTransport | None = None,
    limits: Limits | None = None,
) -> ASGIApp:
    """Build the app; key sources, token provider, api transport and limits are injectable."""
    settings = settings or get_settings()
    config_dir = Path(settings.mcp_config_dir) if settings.mcp_config_dir else DEFAULT_CONFIG_DIR
    contracts = load_contracts(contracts_dir(settings.mcp_contracts_dir))
    policy = load_tool_policy(config_dir)
    limiter = RateLimiter(limits or load_limits(config_dir))

    credential: Any = None

    def shared_credential() -> Any:
        nonlocal credential
        if credential is None:
            credential = _credential(settings)
        return credential

    if signer_keys is None and settings.mcp_signer_key_id:
        signer_keys = KeyVaultSignerKeySource(settings.mcp_signer_key_id, shared_credential())
    verifier = (
        TokenVerifier(settings.mcp_signer_key_id, signer_keys)
        if signer_keys is not None and settings.mcp_signer_key_id
        else None
    )
    vault = settings.azure_key_vault_endpoint
    if tenant_key_source is None and vault and settings.tenant_key_tenants:
        tenant_key_source = KeyVaultTenantKeySource(vault, shared_credential())
    workflow_keys = KeyRing(settings.api_keys)
    tenant_keys = TenantKeyMap(
        tenant_key_source, settings.tenant_key_tenants, workflow_digests=workflow_keys.digests
    )
    resolver = CallerResolver(workflow_keys, tenant_keys, verifier)

    if token_provider is None and settings.api_audience:
        token_provider = EntraTokenProvider(
            settings.api_audience, settings.azure_client_id, shared_credential()
        )
    api_client = ApiClient(
        settings.internal_api_url,
        token_provider,
        timeout=policy.timeout_seconds,
        transport=api_transport,
    )
    tools = ToolService(contracts, policy, api_client)
    server = Server(
        SERVER_NAME,
        version=SERVER_VERSION,
        on_list_tools=tools.list_tools,
        on_call_tool=tools.call_tool,
    )
    mcp_app = server.streamable_http_app(
        streamable_http_path="/mcp",
        stateless_http=True,
        json_response=True,
        transport_security=_transport_security(settings),
    )

    async def refresh_tenant_keys() -> None:
        while True:
            await anyio.sleep(tenant_keys.refresh_seconds)
            await tenant_keys.refresh()

    @asynccontextmanager
    async def lifespan(_: Starlette) -> AsyncIterator[None]:
        configure_telemetry(settings)
        await tenant_keys.refresh()
        if verifier is not None:
            await verifier.refresh()
        async with anyio.create_task_group() as group, server.session_manager.run():
            if tenant_keys.enabled:
                group.start_soon(refresh_tenant_keys)
            try:
                yield
            finally:
                group.cancel_scope.cancel()
                await api_client.aclose()

    app = Starlette(
        routes=[Route("/healthz", healthz, methods=["GET"]), Mount("/", app=mcp_app)],
        lifespan=lifespan,
    )
    return GatewayMiddleware(
        app,
        resolver=resolver,
        limiter=limiter,
        policy=policy,
        security=_transport_security(settings),
        require_key=settings.mcp_require_api_key,
    )


app = create_app()
