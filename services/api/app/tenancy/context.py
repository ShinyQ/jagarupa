"""Tenant context: the only source of tenant identity inside the api (FR-016 to FR-018).

Built per request from the verified caller headers (never from bodies, queries or tool args). The
membership is re-read on every request so removal or suspension takes effect immediately.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Annotated

from fastapi import Depends, Request

from app.core.caller_auth import CallerIdentity, get_caller
from app.core.config import DEMO_TENANT_ID, DEMO_USER_ID
from app.core.errors import JrError
from app.tenancy.models import ROLE_PERMISSIONS, Permission, Tenant

if TYPE_CHECKING:
    from app.services import Services

logger = logging.getLogger(__name__)

_LB = r"lb-[0-9A-Za-z]{10,40}"
_LA = r"la-[0-9A-Za-z]{10,40}"
_SKU = r"sku-[0-9A-Za-z]{10,40}"
_RUN = r"r-[0-9A-Za-z]{10,40}"
_VB = r"vb-[0-9A-Za-z]{10,40}"
_PL = r"pl-[0-9A-Za-z]{10,40}"
_PI = r"pi-[0-9A-Za-z]{10,40}"

# Writes a demo session may perform (research R17). Mirrors lib/demo/demo.config.ts.
DEMO_WRITE_ALLOWLIST: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("POST", re.compile(r"^/api/v1/runs$")),
    ("POST", re.compile(r"^/api/v1/runs/r-[0-9A-Za-z]{10,40}/cancel$")),
    ("POST", re.compile(r"^/api/v1/audit/demo-refusal$")),
    # 005 image engines: the estimate is read-like (probes start through POST /api/v1/runs).
    ("POST", re.compile(r"^/api/v1/image-engines/estimate$")),
    # 003 smart asset library (research R13, FR-048). DELETE stays refused.
    ("POST", re.compile(r"^/api/v1/library/batches$")),
    ("PUT", re.compile(rf"^/api/v1/library/batches/{_LB}/files/{_LA}$")),
    ("POST", re.compile(rf"^/api/v1/library/batches/{_LB}/commit$")),
    ("POST", re.compile(rf"^/api/v1/library/assets/{_LA}/reingest$")),
    ("PATCH", re.compile(rf"^/api/v1/library/assets/{_LA}$")),
    ("PUT", re.compile(rf"^/api/v1/library/assets/{_LA}/consent$")),
    ("POST", re.compile(rf"^/api/v1/library/assets/{_LA}/duplicate-override$")),
    ("POST", re.compile(rf"^/api/v1/library/assets/{_LA}/safety-confirm$")),
    ("POST", re.compile(r"^/api/v1/library/skus/merge$")),
    ("POST", re.compile(rf"^/api/v1/library/skus/{_SKU}/split$")),
    ("PATCH", re.compile(rf"^/api/v1/library/skus/{_SKU}$")),
    # 004 auto brand kit (research R15). PUT /api/v1/brand/regulated stays refused.
    ("POST", re.compile(r"^/api/v1/brand/kit/draft$")),
    ("PATCH", re.compile(r"^/api/v1/brand/kit/draft$")),
    ("DELETE", re.compile(r"^/api/v1/brand/kit/draft$")),
    ("POST", re.compile(r"^/api/v1/brand/kit/draft/confirm$")),
    ("POST", re.compile(r"^/api/v1/brand/kit/versions/[1-9][0-9]{0,5}/rollback$")),
    # 006 campaign engine (FR-072): estimate and pre-check are read-like; campaign and replay
    # starts go through POST /api/v1/runs; picks are allowed (chips sent with a pick are dropped).
    # Reason chips (POST /runs/{id}/chips) and replay pins (POST, DELETE) stay refused.
    ("POST", re.compile(r"^/api/v1/campaigns/estimate$")),
    ("POST", re.compile(r"^/api/v1/campaigns/precheck$")),
    ("POST", re.compile(rf"^/api/v1/runs/{_RUN}/pick$")),
    # 011 campaign library: "Mirip ini" is read-equivalent (research R18).
    ("POST", re.compile(r"^/api/v1/campaign-library/similar$")),
    # 010 approval (FR-053): seller decisions, approval-time confirmations and notification reads.
    # Retention and purge have no api path (operator script only).
    ("POST", re.compile(r"^/api/v1/approvals/ap-[0-9A-Za-z]{10,40}/decisions$")),
    ("POST", re.compile(r"^/api/v1/approvals/ap-[0-9A-Za-z]{10,40}/clearances$")),
    ("POST", re.compile(r"^/api/v1/notifications/read$")),
    # 015 voice brief (FR-047). DELETE /api/v1/voice/consent (withdrawal) stays refused.
    ("POST", re.compile(r"^/api/v1/voice/consent$")),
    ("POST", re.compile(r"^/api/v1/voice-briefs$")),
    ("POST", re.compile(rf"^/api/v1/voice-briefs/{_VB}/transcript$")),
    ("POST", re.compile(rf"^/api/v1/voice-briefs/{_VB}/mapping$")),
    ("POST", re.compile(rf"^/api/v1/voice-briefs/{_VB}/confirmations$")),
    ("DELETE", re.compile(rf"^/api/v1/voice-briefs/{_VB}$")),
    # 008 "Tanya aturan" (FR-066, FR-077): read-like streamed question; the standalone
    # confirmation (POST /runs/{id}/rules/confirmations) stays refused.
    ("POST", re.compile(r"^/api/v1/playbook/ask$")),
    # 014 campaign planner (research R15): plans within DEMO_PLAN_LIMIT; settings and custom
    # moment writes stay refused.
    ("POST", re.compile(r"^/api/v1/planner/plans$")),
    ("PATCH", re.compile(rf"^/api/v1/planner/plans/{_PL}$")),
    ("DELETE", re.compile(rf"^/api/v1/planner/plans/{_PL}$")),
    ("POST", re.compile(rf"^/api/v1/planner/plans/{_PL}/(estimate|precheck|confirm|cancel)$")),
    ("POST", re.compile(rf"^/api/v1/planner/plans/{_PL}/items/{_PI}/(start-now|cancel|retry)$")),
)
READ_METHODS = {"GET", "HEAD", "OPTIONS"}


@dataclass(frozen=True)
class TenantContext:
    tenant_id: str
    user_id: str
    tenant: Tenant
    roles: tuple[str, ...] = ("owner",)
    demo: bool = False
    request_id: str = ""
    system: bool = False
    permissions: frozenset[str] = field(default=frozenset())

    @classmethod
    def for_member(
        cls, tenant: Tenant, user_id: str, roles: list[str], demo: bool, request_id: str
    ) -> TenantContext:
        perms = frozenset(p for role in roles for p in ROLE_PERMISSIONS.get(role, ()))
        return cls(
            tenant_id=tenant.tenant_id,
            user_id=user_id,
            tenant=tenant,
            roles=tuple(roles),
            demo=demo,
            request_id=request_id,
            permissions=perms,
        )

    @classmethod
    def system_for(cls, tenant: Tenant) -> TenantContext:
        """Context for platform jobs (restart recovery, provisioning); actor `system`."""
        return cls(
            tenant_id=tenant.tenant_id,
            user_id="system",
            tenant=tenant,
            roles=(),
            system=True,
            permissions=frozenset(p for perms in ROLE_PERMISSIONS.values() for p in perms),
        )

    def require(self, permission: Permission) -> None:
        if permission not in self.permissions:
            raise JrError("ROLE_FORBIDDEN", details={"required": [permission]})


def demo_may_write(method: str, path: str) -> bool:
    return any(method == m and pattern.match(path) for m, pattern in DEMO_WRITE_ALLOWLIST)


async def resolve_tenant_context(
    services: Services, caller: CallerIdentity, method: str, route: str
) -> TenantContext:
    settings = services.settings
    if caller.demo:
        if not settings.demo_login_enabled:
            raise JrError("UNAUTHENTICATED", "Demo login is disabled.")
        if caller.user_id != DEMO_USER_ID or caller.tenant_id != DEMO_TENANT_ID:
            raise JrError("TENANT_FORBIDDEN")
    if caller.tenant_id is None:
        raise JrError("NO_ACCESS")

    tenant = await services.tenants.system_get_tenant(caller.tenant_id)
    membership = await services.tenants.system_get_membership(caller.tenant_id, caller.user_id)
    if tenant is None or membership is None or membership.status != "active":
        raise JrError("TENANT_FORBIDDEN")
    if tenant.status == "suspended":
        raise JrError("TENANT_FORBIDDEN", "Tenant suspended.", {"reason": "suspended"})
    if caller.demo and not tenant.demo:
        raise JrError("TENANT_FORBIDDEN")

    ctx = TenantContext.for_member(
        tenant, caller.user_id, list(membership.roles), caller.demo, caller.request_id
    )
    if ctx.demo and method not in READ_METHODS and not demo_may_write(method, route):
        await services.audit.record(
            ctx, "demo.refused", target=f"{method} {route}", after={"layer": "api"}
        )
        raise JrError("DEMO_READ_ONLY")
    return ctx


async def get_tenant_context(
    request: Request, caller: Annotated[CallerIdentity, Depends(get_caller)]
) -> TenantContext:
    services: Services = request.app.state.services
    return await resolve_tenant_context(services, caller, request.method.upper(), request.url.path)


TenantCtx = Annotated[TenantContext, Depends(get_tenant_context)]
