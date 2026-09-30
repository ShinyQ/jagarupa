"""GET /api/v1/tenant and PATCH /api/v1/tenant/settings (FR-024 to FR-026)."""

from fastapi import APIRouter

from app.api.deps import ServicesDep
from app.api.v1.schemas import TenantOut, TenantSettingsPatch
from app.core.errors import JrError
from app.tenancy.context import TenantCtx

router = APIRouter(tags=["tenancy"])


@router.get("/tenant", operation_id="getTenant", response_model=TenantOut)
async def get_tenant(ctx: TenantCtx, services: ServicesDep) -> TenantOut:
    tenant = await services.tenants.get(ctx)
    return TenantOut.model_validate(tenant.public())


@router.patch(
    "/tenant/settings",
    operation_id="updateTenantSettings",
    response_model=TenantOut,
    summary="Owner only; audited.",
)
async def update_settings(
    body: TenantSettingsPatch, ctx: TenantCtx, services: ServicesDep
) -> TenantOut:
    changes = body.changes()
    if not changes:
        raise JrError("VALIDATION_ERROR", details={"fields": {"body": "no changes"}})
    tenant = await services.tenancy.update_settings(ctx, changes)
    return TenantOut.model_validate(tenant.public())
