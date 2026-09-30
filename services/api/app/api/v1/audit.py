"""POST /api/v1/audit/demo-refusal: records web-tier demo refusals (FR-063, research R17)."""

from fastapi import APIRouter, Response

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
