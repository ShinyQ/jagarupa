"""Generation summaries and per-blob read links (feature 005, thin; FR-051, FR-053)."""

from typing import Annotated, Literal

from fastapi import APIRouter, Path, Query

from app.api.deps import ServicesDep
from app.api.v1.engines import ERROR, _images
from app.api.v1.schemas import GenerationList, ReadLink
from app.brand.storage import links_expire_at
from app.tenancy.context import TenantCtx

router = APIRouter(tags=["images"])

RunIdPath = Annotated[str, Path(pattern=r"^r-[0-9A-Za-z]{10,40}$")]
GenerationIdPath = Annotated[str, Path(pattern=r"^g-[0-9A-Za-z]{10,40}$")]


@router.get(
    "/runs/{runId}/generations",
    operation_id="listRunGenerations",
    response_model=GenerationList,
    summary="Generation summaries of a run owned by the active tenant (other tenants get 404).",
    responses={404: ERROR},
)
async def list_generations(
    runId: RunIdPath,  # noqa: N803
    ctx: TenantCtx,
    services: ServicesDep,
) -> GenerationList:
    await services.runs.get(ctx, runId)  # 404 for runs of other tenants
    items = await _images(services).list_generations(ctx, runId)
    return GenerationList.model_validate({"items": items})


@router.get(
    "/generations/{generationId}/link",
    operation_id="getGenerationLink",
    response_model=ReadLink,
    summary="Per-blob read link (15 minutes) for the raw, fitted or partial image after a tenant "
    "check; discarded generations have none.",
    responses={404: ERROR},
)
async def generation_link(
    generationId: GenerationIdPath,  # noqa: N803
    ctx: TenantCtx,
    services: ServicesDep,
    variant: Annotated[Literal["fit", "raw", "partial"], Query()] = "fit",
    index: Annotated[int | None, Query(ge=0, le=2)] = None,
) -> ReadLink:
    url = await _images(services).generation_link(ctx, generationId, variant, index)
    return ReadLink(url=url, expiresAt=links_expire_at())
