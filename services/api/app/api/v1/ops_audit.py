"""Operator audit access (T084, FR-042, FR-050): read-only audit records, record detail, export
and chain verification of one tenant for platform operators (013 allowlist).

Documented operator exception: the tenant id comes from the path (the 013 operator tenant
list), authorized only by `X-JR-Platform-Ops: 1` set by the web tier from the signed session and
the caller's user id on `PLATFORM_OPS_ALLOWLIST`. Tenant and demo sessions get `ROLE_FORBIDDEN`
and every refusal appends `audit.ops_refused` (after `{reason}` only) to the `_platform` chain;
unknown tenants `NOT_FOUND`. Every call appends `audit.ops_accessed` to that tenant's chain.
"""

from __future__ import annotations

import re
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Header, Path, Query

from app.api.deps import ServicesDep
from app.core.caller_auth import CallerIdentity, get_caller
from app.core.errors import JrError
from app.health.ops import platform_context
from app.tenancy.context import TenantContext

router = APIRouter(tags=["ops-audit"])

TENANT_ID = re.compile(r"^t-[a-z0-9-]{3,60}$")
TenantPath = Annotated[str, Path(max_length=60)]
RecordIdPath = Annotated[str, Path(pattern=r"^aar-[0-9A-Za-z]{10,40}$")]
ApprovalIdPath = Annotated[str, Path(pattern=r"^ap-[0-9A-Za-z]{10,40}$")]
DATE = r"^\d{4}-\d{2}-\d{2}$"


async def operator_context(
    services: ServicesDep,
    caller: Annotated[CallerIdentity, Depends(get_caller)],
    tenantId: TenantPath,  # noqa: N803 - contract name
    x_jr_platform_ops: Annotated[str | None, Header(alias="X-JR-Platform-Ops")] = None,
) -> TenantContext:
    reason = None
    if caller.demo:
        reason = "demo_session"
    elif x_jr_platform_ops != "1":
        reason = "missing_flag"
    elif caller.user_id.lower() not in services.settings.platform_ops_ids:
        reason = "not_allowlisted"
    if reason is not None:
        await services.audit.record(
            platform_context(caller.user_id, caller.request_id, caller.demo),
            "audit.ops_refused",
            target="ops_audit",
            after={"reason": reason},
        )
        raise JrError("ROLE_FORBIDDEN", details={"required": ["platform_ops"]})
    if not TENANT_ID.match(tenantId):
        raise JrError("NOT_FOUND")
    tenant = await services.tenants.system_get_tenant(tenantId)
    if tenant is None:
        raise JrError("NOT_FOUND")
    return TenantContext(
        tenant_id=tenant.tenant_id,
        user_id=caller.user_id,
        tenant=tenant,
        roles=("platform_ops",),
        request_id=caller.request_id,
    )


OpsCtx = Annotated[TenantContext, Depends(operator_context)]


async def _accessed(services: Any, ctx: TenantContext, operation: str, target: str) -> None:
    await services.audit.record(
        ctx,
        "audit.ops_accessed",
        target,
        after={"operation": operation, "operatorId": ctx.user_id},
        actor_provider="platform_ops",
    )


@router.get(
    "/ops/audit/{tenantId}/records",
    operation_id="listOperatorAuditRecords",
    summary="Platform operators only. Asset audit records of one tenant, read-only.",
)
async def list_operator_records(
    ctx: OpsCtx,
    services: ServicesDep,
    from_: Annotated[str | None, Query(alias="from", pattern=DATE)] = None,
    to: Annotated[str | None, Query(pattern=DATE)] = None,
    channelId: Annotated[str | None, Query(max_length=60)] = None,  # noqa: N803
    ruleId: Annotated[str | None, Query(max_length=40)] = None,  # noqa: N803
    page: Annotated[int, Query(ge=1)] = 1,
) -> dict[str, Any]:
    await _accessed(services, ctx, "list_records", f"tenant:{ctx.tenant_id}")
    return await services.approval.viewer.list_records(
        ctx, date_from=from_, date_to=to, channel_id=channelId, rule_id=ruleId, page=page
    )


@router.get(
    "/ops/audit/{tenantId}/records/{recordId}",
    operation_id="getOperatorAuditRecord",
    summary="Platform operators only. One asset audit record of the tenant, read-only.",
)
async def get_operator_record(
    recordId: RecordIdPath,  # noqa: N803
    ctx: OpsCtx,
    services: ServicesDep,
) -> dict[str, Any]:
    record = await services.approval.viewer.get_record(ctx, recordId)
    await _accessed(services, ctx, "get_record", f"record:{recordId}")
    return record


@router.get(
    "/ops/audit/{tenantId}/approvals/{approvalId}/audit-export",
    operation_id="exportOperatorApprovalAudit",
    summary="Platform operators only. JSON audit export of one tenant request.",
)
async def export_operator_audit(
    approvalId: ApprovalIdPath,  # noqa: N803
    ctx: OpsCtx,
    services: ServicesDep,
    format: Literal["json", "pdf"] = Query(default="json"),  # noqa: A002
    locale: Literal["id", "en"] = Query(default="id"),
) -> dict[str, Any]:
    await _accessed(services, ctx, "export", f"approval:{approvalId}")
    return await services.approval.viewer.export(ctx, approvalId, format, locale)


@router.get(
    "/ops/audit/{tenantId}/chain/verify",
    operation_id="verifyOperatorAuditChain",
    summary="Platform operators only. Verify one tenant's audit chain.",
)
async def verify_operator_chain(
    ctx: OpsCtx,
    services: ServicesDep,
    mode: Literal["full", "incremental"] = Query(default="incremental"),
) -> dict[str, Any]:
    await _accessed(services, ctx, "verify", f"tenant:{ctx.tenant_id}")
    return await services.approval.viewer.verify(ctx, mode)
