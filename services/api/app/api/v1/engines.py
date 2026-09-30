"""Image engine catalog, estimate and probe scenes (feature 005, thin; logic in app/images)."""

from fastapi import APIRouter

from app.api.deps import ServicesDep
from app.api.v1.schemas import (
    EstimateList,
    ImageEngineList,
    ProbeSceneList,
    RenderPlanInput,
)
from app.core.errors import JrError, error_body
from app.images.capabilities import RenderPlan
from app.tenancy.context import TenantCtx

router = APIRouter(tags=["images"])
ERROR = {
    "description": "Error",
    "content": {"application/json": {"example": error_body("CODE", "")}},
}


def _images(services):
    if services.images is None:
        raise JrError("ENGINE_UNAVAILABLE", details={"engine": "", "availability": "not_deployed"})
    return services.images


@router.get(
    "/image-engines",
    operation_id="listImageEngines",
    response_model=ImageEngineList,
    summary="Engines offered to the active tenant with allowed/default flags, badges, "
    "availability, parity status and the estimate for the default render plan.",
)
async def list_engines(ctx: TenantCtx, services: ServicesDep) -> ImageEngineList:
    return ImageEngineList.model_validate(_images(services).catalog_view(ctx))


@router.post(
    "/image-engines/estimate",
    operation_id="estimateRenderPlan",
    response_model=EstimateList,
    summary="Price a render plan for every offered engine (read-like; on the demo allowlist).",
    responses={422: ERROR},
)
async def estimate(body: RenderPlanInput, ctx: TenantCtx, services: ServicesDep) -> EstimateList:
    images = _images(services)
    plan = RenderPlan.model_validate(body.model_dump(exclude_none=True))
    items = [e.model_dump(by_alias=True) for e in images.estimate(ctx, plan)]
    return EstimateList.model_validate(
        {"items": items, "fxIdrPerUsd": images.pricing.table.fx_idr_per_usd}
    )


@router.get(
    "/image-engines/probe-scenes",
    operation_id="listProbeScenes",
    response_model=ProbeSceneList,
    summary="Fixed, text-free and people-free probe scenes for the engine probe run kind.",
)
async def probe_scenes(ctx: TenantCtx, services: ServicesDep) -> ProbeSceneList:  # noqa: ARG001
    scenes = _images(services).scenes.scenes.values()
    return ProbeSceneList.model_validate({"items": [s.public() for s in scenes]})
