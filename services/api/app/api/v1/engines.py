"""GET /api/v1/image-engines: one platform catalog with the active tenant's flags."""

from fastapi import APIRouter

from app.api.deps import ServicesDep
from app.api.v1.schemas import ImageEngine, ImageEngineList
from app.tenancy.context import TenantCtx

router = APIRouter(tags=["tenancy"])


@router.get(
    "/image-engines",
    operation_id="listImageEngines",
    response_model=ImageEngineList,
    summary="Platform engine catalog (one for every tenant), with allowed/default flags for the "
    "active tenant.",
)
async def list_engines(ctx: TenantCtx, services: ServicesDep) -> ImageEngineList:
    items = services.catalog.listing(ctx.tenant.settings)
    return ImageEngineList(items=[ImageEngine.model_validate(i) for i in items])
