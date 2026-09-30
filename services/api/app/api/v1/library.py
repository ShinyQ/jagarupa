"""Smart Asset Library endpoints (feature 003, contracts/openapi.library.yaml). Thin: every
operation calls `LibraryService` with the tenant context; tenant never comes from the request."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, Path, Query, Request, Response

from app.api.deps import ServicesDep
from app.core.errors import JrError, error_body
from app.library.models import (
    ACCEPTED_MIMES,
    ASSET_ID,
    BATCH_ID,
    SKU_ID,
    AssetPage,
    BatchView,
    Category,
    ConsentRequest,
    CreateBatchRequest,
    DuplicateGroup,
    DuplicateOverrideRequest,
    IngestAccepted,
    LibraryAssetView,
    LibraryLimits,
    MergeRequest,
    SimilarResult,
    SkuCluster,
    SkuList,
    SplitRequest,
    UpdateAssetRequest,
    UpdateSkuRequest,
)
from app.library.ports import AssetFilter
from app.library.service import LibraryService
from app.tenancy.context import TenantCtx

router = APIRouter(prefix="/library", tags=["library"])

AssetIdPath = Annotated[str, Path(pattern=ASSET_ID)]
BatchIdPath = Annotated[str, Path(pattern=BATCH_ID)]
SkuIdPath = Annotated[str, Path(pattern=SKU_ID)]
IfMatch = Annotated[str, Header(alias="If-Match")]
ERRORS = {
    code: {
        "description": "Error",
        "content": {"application/json": {"example": error_body("CODE", "")}},
    }
    for code in (403, 404, 409, 412, 413, 415, 422, 429, 503)
}


def _errors(*codes: int) -> dict:
    return {code: ERRORS[code] for code in codes}


def get_library(services: ServicesDep) -> LibraryService:
    library = getattr(services, "library", None)
    if library is None:
        raise JrError("INTERNAL_ERROR", "Library services are not configured.")
    return library


LibraryDep = Annotated[LibraryService, Depends(get_library)]


def _etag(response: Response, etag: str) -> None:
    response.headers["ETag"] = etag


# Upload batches --------------------------------------------------------------------------------


@router.post(
    "/batches",
    operation_id="createLibraryBatch",
    status_code=201,
    response_model=BatchView,
    summary="Declare an upload batch (1 to 30 files). Checks permission, demo policy, sizes, "
    "types and caps before any bytes move; skips files whose sha256 already exists in the tenant.",
    responses=_errors(403, 409, 413, 415, 422),
)
async def create_batch(body: CreateBatchRequest, ctx: TenantCtx, lib: LibraryDep) -> BatchView:
    return await lib.create_batch(ctx, body)


@router.put(
    "/batches/{batchId}/files/{assetId}",
    operation_id="putLibraryFile",
    status_code=204,
    response_class=Response,
    summary="Upload one declared file (raw bytes, streamed through the BFF Route Handler). "
    "Re-hashes and stores the original.",
    responses={204: {"description": "Stored"}, **_errors(404, 409, 413, 415, 422)},
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                m: {"schema": {"type": "string", "format": "binary"}} for m in ACCEPTED_MIMES
            },
        }
    },
)
async def put_file(
    batchId: BatchIdPath,  # noqa: N803
    assetId: AssetIdPath,  # noqa: N803
    request: Request,
    content_type: Annotated[str, Header(alias="Content-Type")],
    ctx: TenantCtx,
    lib: LibraryDep,
) -> Response:
    item = await lib.prepare_put(ctx, batchId, assetId)
    cap = lib.config.caps.maxFileBytes
    too_large = JrError("LIBRARY_FILE_TOO_LARGE", details={"fileName": item.fileName, "max": cap})
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > cap:
        raise too_large
    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > cap:
            raise too_large
    await lib.put_file(ctx, batchId, assetId, bytes(body), content_type)
    return Response(status_code=204)


@router.post(
    "/batches/{batchId}/commit",
    operation_id="commitLibraryBatch",
    status_code=202,
    response_model=IngestAccepted,
    summary="Close the batch and start run kind library_ingest (0 credits). Missing files become "
    "failed (upload_incomplete).",
    responses=_errors(404, 409, 429),
)
async def commit_batch(
    batchId: BatchIdPath,  # noqa: N803
    ctx: TenantCtx,
    lib: LibraryDep,
) -> IngestAccepted:
    return await lib.commit_batch(ctx, batchId)


# Assets ----------------------------------------------------------------------------------------


@router.get(
    "/assets",
    operation_id="listLibraryAssets",
    response_model=AssetPage,
    summary="Paged list or hybrid semantic search of the active tenant's library. With q, "
    "results come from the index (tenant filter injected); without q, from the record store "
    "ordered by createdAt desc.",
    responses=_errors(503),
)
async def list_assets(
    ctx: TenantCtx,
    lib: LibraryDep,
    q: Annotated[str | None, Query(max_length=200)] = None,
    category: Annotated[list[Category] | None, Query()] = None,
    sku_cluster_id: Annotated[str | None, Query(alias="skuClusterId", max_length=64)] = None,
    quality_band: Annotated[
        Literal["good", "fair", "poor"] | None, Query(alias="qualityBand")
    ] = None,
    cutout_status: Annotated[
        Literal["none", "ready", "needs_review", "failed"] | None, Query(alias="cutoutStatus")
    ] = None,
    people: Annotated[bool | None, Query()] = None,
    consent: Annotated[
        Literal["not_applicable", "unknown", "granted", "declined"] | None, Query()
    ] = None,
    status: Annotated[
        Literal["processing", "ready", "needs_review", "duplicate", "quarantined", "failed"] | None,
        Query(),
    ] = None,
    include_duplicates: Annotated[bool, Query(alias="includeDuplicates")] = False,
    group_by: Annotated[Literal["none", "category", "sku"], Query(alias="groupBy")] = "none",
    cursor: Annotated[str | None, Query(max_length=4096)] = None,
    limit: Annotated[int, Query(ge=1, le=60)] = 30,
) -> AssetPage:
    flt = AssetFilter(
        categories=tuple(category or ()),
        sku_cluster_id=sku_cluster_id,
        quality_band=quality_band,
        cutout_status=cutout_status,
        people=people,
        consent=consent,
        status=status,
        include_duplicates=include_duplicates,
    )
    return await lib.list_assets(ctx, q=q, flt=flt, group_by=group_by, cursor=cursor, limit=limit)


@router.get(
    "/assets/{assetId}",
    operation_id="getLibraryAsset",
    response_model=LibraryAssetView,
    responses={
        200: {"description": "Asset detail with read links (15 min)"},
        **_errors(404),
    },
)
async def get_asset(
    assetId: AssetIdPath,  # noqa: N803
    ctx: TenantCtx,
    lib: LibraryDep,
    response: Response,
) -> LibraryAssetView:
    view = await lib.get_asset(ctx, assetId)
    _etag(response, view.etag)
    return view


@router.patch(
    "/assets/{assetId}",
    operation_id="updateLibraryAsset",
    response_model=LibraryAssetView,
    summary="Edit category, productName, variant, tags or skuClusterId (moves to an existing "
    "product). Marks fields user-edited. Requires If-Match.",
    responses=_errors(403, 404, 412, 422),
)
async def update_asset(
    assetId: AssetIdPath,  # noqa: N803
    body: UpdateAssetRequest,
    if_match: IfMatch,
    ctx: TenantCtx,
    lib: LibraryDep,
    response: Response,
) -> LibraryAssetView:
    view = await lib.update_asset(ctx, assetId, body, if_match)
    _etag(response, view.etag)
    return view


@router.delete(
    "/assets/{assetId}",
    operation_id="deleteLibraryAsset",
    status_code=204,
    response_class=Response,
    summary="Hard delete files and index entry (within 1 minute), keep a tombstone, write "
    "audit. Refused for demo sessions.",
    responses={204: {"description": "Deleted"}, **_errors(403, 404, 412)},
)
async def delete_asset(
    assetId: AssetIdPath,  # noqa: N803
    if_match: IfMatch,
    ctx: TenantCtx,
    lib: LibraryDep,
) -> Response:
    await lib.delete_asset(ctx, assetId, if_match)
    return Response(status_code=204)


@router.post(
    "/assets/{assetId}/reingest",
    operation_id="reingestLibraryAsset",
    status_code=202,
    response_model=IngestAccepted,
    responses=_errors(404, 409),
)
async def reingest_asset(
    assetId: AssetIdPath,  # noqa: N803
    ctx: TenantCtx,
    lib: LibraryDep,
) -> IngestAccepted:
    return await lib.reingest(ctx, assetId)


@router.put(
    "/assets/{assetId}/consent",
    operation_id="setLibraryAssetConsent",
    response_model=LibraryAssetView,
    responses=_errors(403, 404, 412, 422),
)
async def set_consent(
    assetId: AssetIdPath,  # noqa: N803
    body: ConsentRequest,
    if_match: IfMatch,
    ctx: TenantCtx,
    lib: LibraryDep,
    response: Response,
) -> LibraryAssetView:
    view = await lib.set_consent(ctx, assetId, body, if_match)
    _etag(response, view.etag)
    return view


@router.post(
    "/assets/{assetId}/safety-confirm",
    operation_id="confirmLibraryAssetSafety",
    response_model=LibraryAssetView,
    summary="Confirm a severity-2 safety flag so the asset becomes ready (audited). Not allowed "
    "for quarantined assets.",
    responses=_errors(403, 404, 409),
)
async def confirm_safety(
    assetId: AssetIdPath,  # noqa: N803
    if_match: IfMatch,
    ctx: TenantCtx,
    lib: LibraryDep,
    response: Response,
) -> LibraryAssetView:
    view = await lib.confirm_safety(ctx, assetId, if_match)
    _etag(response, view.etag)
    return view


@router.post(
    "/assets/{assetId}/duplicate-override",
    operation_id="overrideLibraryDuplicate",
    response_model=DuplicateGroup,
    responses=_errors(403, 404, 422),
)
async def override_duplicate(
    assetId: AssetIdPath,  # noqa: N803
    body: DuplicateOverrideRequest,
    ctx: TenantCtx,
    lib: LibraryDep,
) -> DuplicateGroup:
    return await lib.override_duplicate(ctx, assetId, body)


@router.get(
    "/assets/{assetId}/similar",
    operation_id="findSimilarLibraryAssets",
    response_model=SimilarResult,
    summary="Up to 12 usable assets of the active tenant most similar to this asset (image "
    "vector plus text vector, RRF; text-only fallback).",
    responses=_errors(404, 409, 503),
)
async def find_similar(
    assetId: AssetIdPath,  # noqa: N803
    ctx: TenantCtx,
    lib: LibraryDep,
    category: Annotated[list[Category] | None, Query()] = None,
    composition_eligible: Annotated[bool, Query(alias="compositionEligible")] = False,
    limit: Annotated[int, Query(ge=1, le=12)] = 12,
) -> SimilarResult:
    return await lib.find_similar(
        ctx,
        asset_id=assetId,
        text=None,
        categories=list(category or []),
        composition_eligible=composition_eligible,
        limit=limit,
    )


# Products --------------------------------------------------------------------------------------


@router.get("/skus", operation_id="listSkuClusters", response_model=SkuList)
async def list_skus(ctx: TenantCtx, lib: LibraryDep) -> SkuList:
    return await lib.list_skus(ctx)


@router.post(
    "/skus/merge",
    operation_id="mergeSkuClusters",
    response_model=SkuCluster,
    responses=_errors(403, 404, 422),
)
async def merge_skus(body: MergeRequest, ctx: TenantCtx, lib: LibraryDep) -> SkuCluster:
    return await lib.merge_skus(ctx, body)


@router.patch(
    "/skus/{skuId}",
    operation_id="updateSkuCluster",
    response_model=SkuCluster,
    responses=_errors(403, 404, 412),
)
async def update_sku(
    skuId: SkuIdPath,  # noqa: N803
    body: UpdateSkuRequest,
    if_match: IfMatch,
    ctx: TenantCtx,
    lib: LibraryDep,
    response: Response,
) -> SkuCluster:
    view = await lib.update_sku(ctx, skuId, body, if_match)
    _etag(response, view.etag)
    return view


@router.post(
    "/skus/{skuId}/split",
    operation_id="splitSkuCluster",
    status_code=201,
    response_model=SkuCluster,
    responses=_errors(403, 404, 422),
)
async def split_sku(
    skuId: SkuIdPath,  # noqa: N803
    body: SplitRequest,
    ctx: TenantCtx,
    lib: LibraryDep,
) -> SkuCluster:
    return await lib.split_sku(ctx, skuId, body)


@router.get("/limits", operation_id="getLibraryLimits", response_model=LibraryLimits)
async def get_limits(ctx: TenantCtx, lib: LibraryDep) -> LibraryLimits:
    return await lib.limits(ctx)
