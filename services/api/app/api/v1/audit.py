"""POST /api/v1/audit/demo-refusal: records web-tier demo refusals (FR-063, research R17).
010: asset audit records, record detail and chain verification for the tenant owner."""

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Path, Query, Response

from app.api.deps import ServicesDep
from app.api.v1.schemas import DemoRefusal
from app.core.errors import JrError
from app.core.telemetry import span
from app.tenancy.context import TenantCtx

router = APIRouter(tags=["audit"])


@router.post(
    "/audit/demo-refusal",
    operation_id="recordDemoRefusal",
    status_code=204,
    response_class=Response,
    summary="Demo sessions only. Records a web-tier demo-policy refusal in the audit record of "
    "the active demo tenant. Never blocks.",
)
async def record_demo_refusal(body: DemoRefusal, ctx: TenantCtx, services: ServicesDep) -> Response:
    if not ctx.demo:
        raise JrError("ROLE_FORBIDDEN", details={"required": ["demo"]})
    with span("jagarupa.demo_refused", tenant=ctx.tenant_id, demo=True):
        await services.audit.record(
            ctx,
            "demo.refused",
            target=f"{body.method} {body.path}",
            after={"layer": "web"},
        )
    return Response(status_code=204)


RecordIdPath = Annotated[str, Path(pattern=r"^aar-[0-9A-Za-z]{10,40}$")]
DATE = r"^\d{4}-\d{2}-\d{2}$"


def _owner(ctx: TenantCtx) -> None:
    if "owner" not in ctx.roles:
        raise JrError("ROLE_FORBIDDEN", details={"required": ["owner"]})


@router.get(
    "/audit/records",
    operation_id="listAuditRecords",
    summary="Asset audit records of the caller's tenant with filters and paging (owner).",
)
async def list_audit_records(
    ctx: TenantCtx,
    services: ServicesDep,
    from_: Annotated[str | None, Query(alias="from", pattern=DATE)] = None,
    to: Annotated[str | None, Query(pattern=DATE)] = None,
    brandId: Annotated[str | None, Query(max_length=60)] = None,  # noqa: N803
    channelId: Annotated[str | None, Query(max_length=60)] = None,  # noqa: N803
    ruleId: Annotated[str | None, Query(max_length=40)] = None,  # noqa: N803
    page: Annotated[int, Query(ge=1)] = 1,
) -> dict[str, Any]:
    _owner(ctx)
    return await services.approval.viewer.list_records(
        ctx,
        date_from=from_,
        date_to=to,
        brand_id=brandId,
        channel_id=channelId,
        rule_id=ruleId,
        page=page,
    )


@router.get(
    "/audit/records/{recordId}",
    operation_id="getAuditRecord",
    summary="One asset audit record (owner).",
)
async def get_audit_record(
    recordId: RecordIdPath,  # noqa: N803
    ctx: TenantCtx,
    services: ServicesDep,
) -> dict[str, Any]:
    _owner(ctx)
    return await services.approval.viewer.get_record(ctx, recordId)


@router.get(
    "/audit/chain/verify",
    operation_id="verifyAuditChain",
    summary="Verify the caller tenant's audit chain (full or incremental); writes audit.verified.",
)
async def verify_audit_chain(
    ctx: TenantCtx,
    services: ServicesDep,
    mode: Literal["full", "incremental"] = Query(default="incremental"),
) -> dict[str, Any]:
    _owner(ctx)
    return await services.approval.viewer.verify(ctx, mode)
