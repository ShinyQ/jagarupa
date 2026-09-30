"""Listing pack view, per-file read links and ZIP (feature 009, openapi.composer.yaml). Thin: every
operation calls `ListingPackService`; tenant only from the verified caller context. All are GET so
demo sessions keep working without changing the demo allowlist."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Path, Query

from app.api.deps import ServicesDep
from app.composer.schemas import ListingPack, ListingPackLink
from app.core.errors import JrError, error_body
from app.tenancy.context import TenantCtx

router = APIRouter(tags=["listing-pack"])

RunIdPath = Annotated[str, Path(pattern=r"^r-[0-9A-Za-z]{10,40}$")]
AssetIdPath = Annotated[str, Path(pattern=r"^ca-[0-9A-Za-z]{10,40}$")]
ERRORS = {
    code: {
        "description": "Error",
        "content": {"application/json": {"example": error_body("CODE", "")}},
    }
    for code in (403, 404, 409)
}


def _service(services: Any):
    slice_ = getattr(services, "composer", None)
    if slice_ is None:
        raise JrError("NOT_FOUND")
    return slice_.listing_pack


@router.get(
    "/runs/{runId}/listing-pack",
    operation_id="getListingPack",
    response_model=ListingPack,
    response_model_exclude_none=True,
    responses={404: ERRORS[404]},
)
async def get_listing_pack(
    runId: RunIdPath,  # noqa: N803 - path name from the contract
    ctx: TenantCtx,
    services: ServicesDep,
    lang: Literal["id", "en"] | None = Query(default=None),
) -> dict:
    del lang  # the view carries i18n keys; captions are returned for every language
    return await _service(services).view(ctx, runId)


@router.get(
    "/runs/{runId}/listing-pack/assets/{composedAssetId}/link",
    operation_id="getListingPackAssetLink",
    response_model=ListingPackLink,
    responses={403: ERRORS[403], 404: ERRORS[404]},
)
async def get_asset_link(
    runId: RunIdPath,  # noqa: N803
    composedAssetId: AssetIdPath,  # noqa: N803
    ctx: TenantCtx,
    services: ServicesDep,
    purpose: Literal["preview", "download", "share"] = Query(),
) -> dict:
    return await _service(services).asset_link(ctx, runId, composedAssetId, purpose)


@router.get(
    "/runs/{runId}/listing-pack/zip",
    operation_id="getListingPackZip",
    response_model=ListingPackLink,
    responses={403: ERRORS[403], 404: ERRORS[404], 409: ERRORS[409]},
)
async def get_zip(
    runId: RunIdPath,  # noqa: N803
    ctx: TenantCtx,
    services: ServicesDep,
    purpose: Literal["download", "share"] = Query(),
) -> dict:
    return await _service(services).zip_link(ctx, runId, purpose)
