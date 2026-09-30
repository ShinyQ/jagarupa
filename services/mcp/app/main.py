"""JagaRupa MCP server: stateless streamable HTTP at /mcp behind an API key (research R14).

No tools are registered yet; later features add them with flat input schemas.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Mount, Route
from starlette.types import ASGIApp

from app.auth import ApiKeyMiddleware
from app.settings import Settings, get_settings
from app.telemetry import configure_telemetry

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")

LOCAL_HOSTS = ["localhost:*", "127.0.0.1:*", "[::1]:*"]
LOCAL_ORIGINS = ["http://localhost:*", "http://127.0.0.1:*", "http://[::1]:*"]


def _transport_security(settings: Settings) -> TransportSecuritySettings:
    hosts = settings.allowed_hosts
    return TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=[*hosts, *LOCAL_HOSTS],
        allowed_origins=[*(f"https://{host}" for host in hosts), *LOCAL_ORIGINS],
    )


async def healthz(_: Request) -> JSONResponse:
    return JSONResponse({"status": "ok"})


def create_app(settings: Settings | None = None) -> ASGIApp:
    settings = settings or get_settings()
    server = MCPServer(name="jagarupa-mcp", version="0.1.0")
    mcp_app = server.streamable_http_app(
        streamable_http_path="/mcp",
        stateless_http=True,
        json_response=True,
        transport_security=_transport_security(settings),
    )

    @asynccontextmanager
    async def lifespan(_: Starlette) -> AsyncIterator[None]:
        configure_telemetry(settings)
        async with server.session_manager.run():
            yield

    app = Starlette(
        routes=[Route("/healthz", healthz, methods=["GET"]), Mount("/", app=mcp_app)],
        lifespan=lifespan,
    )
    return ApiKeyMiddleware(app, keys=settings.api_keys, require=settings.mcp_require_api_key)


app = create_app()
