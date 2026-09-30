"""Tool context for the internal tool channel (feature 011, FR-014, internal-tools.openapi.yaml).

Only the MCP server's identity (`API_TOOL_CALLER_OIDS`) may call `/internal/v1/tools/*`; the web
identity is refused there (and the MCP identity is refused on every public route by
`caller_auth.refuse_tool_caller`). The tenant comes from `X-JR-Tool-Tenant`, set by the MCP server
after it resolved the caller; for caller class `workflow` the api re-verifies the forwarded
tenant context token and requires its `tid` to equal the header. The tenant must be active. The
resulting `TenantContext` acts as the system actor `mcp:<class>`.
"""

from __future__ import annotations

import asyncio
import dataclasses
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Annotated, Literal

from fastapi import Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials

from app.core.caller_auth import TENANT_ID_RE, bearer
from app.core.errors import JrError
from app.mcp_client.token_issuer import verify_token
from app.tenancy.context import TenantContext
from app.tenancy.models import Tenant

if TYPE_CHECKING:
    from app.services import Services

RUN_ID_RE = re.compile(r"^r-[0-9A-Za-z]{10,40}$")
CallerClass = Literal["workflow", "connection"]


@dataclass(frozen=True)
class ToolCall:
    ctx: TenantContext
    caller_class: CallerClass
    run_id: str | None
    request_id: str


def tool_tenant_context(tenant: Tenant, caller_class: str, request_id: str) -> TenantContext:
    return dataclasses.replace(
        TenantContext.system_for(tenant), user_id=f"mcp:{caller_class}", request_id=request_id
    )


async def resolve_tool_call(
    services: Services,
    claims_oid: str,
    *,
    tenant_id: str,
    caller_class: str,
    run_id: str | None,
    token: str | None,
    request_id: str,
) -> ToolCall:
    settings = services.settings
    if claims_oid.lower() not in settings.tool_caller_oids:
        raise JrError("TOOL_CALLER_FORBIDDEN")
    if not TENANT_ID_RE.match(tenant_id or ""):
        raise JrError("UNAUTHENTICATED", "Missing or invalid X-JR-Tool-Tenant.")
    if caller_class not in ("workflow", "connection"):
        raise JrError("UNAUTHENTICATED", "Missing or invalid X-JR-Tool-Caller-Class.")
    if run_id is not None and not RUN_ID_RE.match(run_id):
        raise JrError("UNAUTHENTICATED", "Invalid X-JR-Run-Id.")
    if caller_class == "workflow":
        keys = getattr(services, "mcp_public_keys", None)
        if not token or keys is None:
            raise JrError("TENANT_CONTEXT_INVALID")
        verified = await verify_token(token, keys)
        if verified.tenant_id != tenant_id:
            raise JrError("TENANT_CONTEXT_INVALID")
        if run_id and verified.run_id and run_id != verified.run_id:
            raise JrError("TENANT_CONTEXT_INVALID")
        run_id = run_id or verified.run_id
    elif token:
        # A tenant-key caller never carries a token (ambiguous caller, FR-011).
        raise JrError("TENANT_CONTEXT_INVALID")
    tenant = await services.tenants.system_get_tenant(tenant_id)
    if tenant is None or tenant.status == "suspended":
        raise JrError("TENANT_FORBIDDEN")
    return ToolCall(
        ctx=tool_tenant_context(tenant, caller_class, request_id),
        caller_class=caller_class,  # type: ignore[arg-type]
        run_id=run_id,
        request_id=request_id,
    )


async def get_tool_call(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    x_jr_tool_tenant: Annotated[str, Header(alias="X-JR-Tool-Tenant")] = "",
    x_jr_tool_caller_class: Annotated[str, Header(alias="X-JR-Tool-Caller-Class")] = "",
    x_jr_run_id: Annotated[str | None, Header(alias="X-JR-Run-Id")] = None,
    x_jr_tenant_context: Annotated[
        str | None, Header(alias="X-JR-Tenant-Context", max_length=2048)
    ] = None,
) -> ToolCall:
    if credentials is None or not credentials.credentials:
        raise JrError("UNAUTHENTICATED")
    services: Services = request.app.state.services
    claims = await asyncio.to_thread(
        request.app.state.caller_verifier.verify, credentials.credentials
    )
    return await resolve_tool_call(
        services,
        str(claims.get("oid", "")),
        tenant_id=(x_jr_tool_tenant or "").strip(),
        caller_class=(x_jr_tool_caller_class or "").strip(),
        run_id=(x_jr_run_id or "").strip() or None,
        token=(x_jr_tenant_context or "").strip() or None,
        request_id=getattr(request.state, "request_id", ""),
    )


ToolCallDep = Annotated[ToolCall, Depends(get_tool_call)]
