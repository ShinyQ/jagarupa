"""Eval tenant context (feature 016 T016, research R5).

`EvalContext.build` is the only way to act for the eval tenant: the tenant id comes from the
`EVAL_TENANT_ID` setting (never from a request) and the actor is the system user `svc-eval`
(`system=True`). The 001 request path can never produce a system context (asserted in
`app.tenancy.context.resolve_tenant_context`). `platform_context` is the actor context of platform
audit entries in the `_platform` partition.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from app.core.errors import JrError
from app.tenancy.context import TenantContext
from app.tenancy.models import ROLE_PERMISSIONS, Tenant

if TYPE_CHECKING:
    from app.core.config import Settings
    from app.tenancy.repository import TenantRepository

EVAL_USER_ID = "svc-eval"
SCHEDULER_ACTOR = "svc-eval-scheduler"
DEPLOY_ACTOR = "svc-eval-deploy"
PLATFORM_TENANT_ID = "_platform"


def _owner_permissions() -> frozenset[str]:
    return frozenset(ROLE_PERMISSIONS["owner"])


class EvalContext:
    @staticmethod
    def for_tenant(tenant: Tenant, request_id: str = "eval") -> TenantContext:
        return TenantContext(
            tenant_id=tenant.tenant_id,
            user_id=EVAL_USER_ID,
            tenant=tenant,
            roles=("owner",),
            demo=False,
            request_id=request_id,
            system=True,
            permissions=_owner_permissions(),
        )

    @staticmethod
    async def build(
        settings: Settings, tenants: TenantRepository, request_id: str = "eval"
    ) -> TenantContext:
        tenant = await tenants.system_get_tenant(settings.eval_tenant_id)
        if tenant is None:
            raise JrError("EVAL_DATASET_NOT_RUNNABLE", details={"reason": "tenant_missing"})
        return EvalContext.for_tenant(tenant, request_id)


def platform_context(user_id: str, request_id: str = "") -> TenantContext:
    """Actor context of `_platform` audit entries (never used for tenant data)."""
    tenant = Tenant(tenant_id=PLATFORM_TENANT_ID, display_name="JagaRupa platform")
    return TenantContext(
        tenant_id=PLATFORM_TENANT_ID,
        user_id=user_id,
        tenant=tenant,
        roles=(),
        request_id=request_id,
        system=user_id.startswith("svc-"),
        permissions=frozenset(),
    )
