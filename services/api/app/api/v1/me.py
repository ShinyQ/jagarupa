"""GET /api/v1/me: current person and active tenant context."""

from fastapi import APIRouter

from app.api.deps import ServicesDep
from app.api.v1.schemas import MeResponse, TenantOut
from app.tenancy.context import TenantCtx

router = APIRouter(tags=["tenancy"])


@router.get(
    "/me",
    operation_id="getMe",
    response_model=MeResponse,
    summary="Current person and active tenant context (roles, permissions, settings).",
)
async def get_me(ctx: TenantCtx, services: ServicesDep) -> MeResponse:
    found = await services.users.system_get(ctx.user_id)
    user = found[0] if found else None
    return MeResponse(
        userId=ctx.user_id,
        displayName=(user.display_name if user else "") or ctx.user_id,
        email=user.email if user else None,
        demo=ctx.demo,
        activeTenant=TenantOut.model_validate(ctx.tenant.public()),
        roles=list(ctx.roles),  # type: ignore[arg-type]
        permissions=sorted(ctx.permissions),  # type: ignore[arg-type]
    )
