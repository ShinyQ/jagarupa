"""Campaign library endpoints (feature 011, contracts/openapi.campaign-library.yaml). Thin: every
operation calls `CampaignLibraryService` with the verified session tenant; images through 001
per-blob read links. All operations are reads; `POST /similar` is read-equivalent (demo list)."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Path, Query
from pydantic import BaseModel, ConfigDict, Field

from app.api.deps import ServicesDep
from app.campaign_library.labels import sanitize_text
from app.campaign_library.service import Campaign, ToolError
from app.campaign_library.style_memory import StyleBrief, StyleMemory
from app.core.errors import JrError, error_body
from app.tenancy.context import TenantContext, TenantCtx

router = APIRouter(prefix="/campaign-library", tags=["campaign-library"])

CampaignIdPath = Annotated[str, Path(pattern=r"^cr-[0-9A-Za-z]{10,40}$")]
ERRORS = {
    code: {
        "description": "Error",
        "content": {"application/json": {"example": error_body("CODE", "")}},
    }
    for code in (404, 422, 503)
}
Goal = Literal["promo", "new_product", "occasion", "awareness"]
Reason = Literal[
    "same_product", "same_channel", "same_occasion", "visual_match", "text_match", "same_preset"
]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CampaignCard(_Model):
    campaignId: str
    runId: str
    label: str = Field(max_length=120)
    goal: Goal
    occasion: str
    skuId: str
    productName: str = Field(max_length=80)
    channelIds: list[str]
    approvedAssetCount: int
    approvedAt: str
    bestFinalScore: float
    coverAssetId: str
    coverUrl: str


class CampaignPage(_Model):
    items: list[CampaignCard]
    nextCursor: str
    total: int


class CampaignAsset(_Model):
    assetId: str
    baseAssetId: str
    channelId: str
    finalScore: float
    width: int
    height: int
    url: str
    altText: str = Field(max_length=300)


class BriefSummary(_Model):
    goal: str
    occasion: str
    skuId: str
    channelIds: list[str]


class CampaignActions(_Model):
    canReuseStyle: bool
    canViewAudit: bool
    auditRecordId: str = ""


class CampaignDetail(_Model):
    campaign: CampaignCard
    brandId: str
    brief: BriefSummary
    assets: list[CampaignAsset]
    approverRoles: list[Literal["owner"]]
    actions: CampaignActions


class SimilarRequest(_Model):
    assetId: str = Field(default="", max_length=43)
    queryText: str = Field(default="", max_length=1000)
    scope: Literal["approved", "library"] = "approved"
    channelId: str = Field(default="", max_length=41)
    occasion: str = Field(default="", max_length=40)
    skuId: str = Field(default="", max_length=44)
    topK: int = Field(default=12, ge=1, le=12)


class SimilarItem(_Model):
    assetId: str
    kind: Literal["approved_campaign", "library"]
    role: Literal["composed", "base", "none"]
    campaignId: str
    channelId: str
    score: float
    reasons: list[Reason]
    url: str
    altText: str = Field(max_length=300)


class SimilarPage(_Model):
    items: list[SimilarItem] = Field(max_length=12)
    fallback: Literal["none", "text_only"]


class StyleRef(_Model):
    assetId: str
    campaignId: str
    source: Literal["pinned", "memory"]
    url: str


class StyleMemoryPreview(_Model):
    enabled: bool
    reason: Literal["ok", "no_approved_campaigns", "slots_full"]
    refs: list[StyleRef] = Field(max_length=2)


def _library(services: Any) -> Any:
    library = getattr(services, "campaign_library", None)
    if library is None:
        raise JrError("SEARCH_UNAVAILABLE", "The campaign library is not configured.")
    return library


def _alt(record: dict[str, Any], lang: str) -> str:
    desc = record.get("description") or {}
    first, second = ("captionEn", "captionId") if lang == "en" else ("captionId", "captionEn")
    return sanitize_text(desc.get(first) or desc.get(second) or record.get("campaignLabel"), 300)


async def _card(library: Any, ctx: TenantContext, campaign: Campaign) -> dict[str, Any]:
    return {**campaign.card(), "coverUrl": await library.read_link(ctx, campaign.cover, "thumb")}


@router.get(
    "/campaigns",
    operation_id="listLibraryCampaigns",
    response_model=CampaignPage,
    responses={422: ERRORS[422]},
)
async def list_campaigns(
    ctx: TenantCtx,
    services: ServicesDep,
    channelId: Annotated[str, Query(max_length=41)] = "",
    occasion: Annotated[str, Query(max_length=40)] = "",
    skuId: Annotated[str, Query(max_length=44)] = "",
    approvedFrom: Annotated[str, Query(pattern=r"^$|^[0-9]{4}-[0-9]{2}-[0-9]{2}$")] = "",
    approvedTo: Annotated[str, Query(pattern=r"^$|^[0-9]{4}-[0-9]{2}-[0-9]{2}$")] = "",
    search: Annotated[str, Query(max_length=100)] = "",
    limit: Annotated[int, Query(ge=1, le=50)] = 24,
    cursor: Annotated[str, Query(max_length=200)] = "",
) -> dict[str, Any]:
    ctx.require("library.read")
    library = _library(services)
    try:
        items, next_cursor, total = await library.list_campaigns(
            ctx,
            {
                "channelId": channelId,
                "occasion": occasion,
                "skuId": skuId,
                "approvedFrom": approvedFrom,
                "approvedTo": approvedTo,
                "search": search,
                "limit": limit,
                "cursor": cursor,
            },
        )
    except ToolError as exc:
        raise JrError("VALIDATION_ERROR", details={"fields": {"cursor": "invalid"}}) from exc
    return {
        "items": [await _card(library, ctx, c) for c in items],
        "nextCursor": next_cursor,
        "total": total,
    }


@router.get(
    "/campaigns/{campaignId}",
    operation_id="getLibraryCampaign",
    response_model=CampaignDetail,
    responses={404: ERRORS[404]},
)
async def get_campaign(
    ctx: TenantCtx, services: ServicesDep, campaignId: CampaignIdPath
) -> dict[str, Any]:
    ctx.require("library.read")
    library = _library(services)
    campaign = await library.get_campaign(ctx, campaignId)
    lang = getattr(ctx.tenant, "locale", "id") or "id"
    assets = []
    for record in campaign.assets:
        key = str(record.get("composedAssetId") or record.get("candidateId") or record["id"])
        base = campaign.bases.get(key)
        width, height = 0, 0
        working = (record.get("files") or {}).get("working") or {}
        width, height = int(working.get("width") or 0), int(working.get("height") or 0)
        assets.append(
            {
                "assetId": record["id"],
                "baseAssetId": base["id"] if base else "",
                "channelId": str(record.get("channelId") or ""),
                "finalScore": float(record.get("finalScore") or 0),
                "width": width,
                "height": height,
                "url": await library.read_link(ctx, record, "working"),
                "altText": _alt(record, lang),
            }
        )
    return {
        "campaign": await _card(library, ctx, campaign),
        "brandId": campaign.brand_id,
        "brief": {
            "goal": campaign.goal,
            "occasion": campaign.occasion,
            "skuId": campaign.sku_id,
            "channelIds": campaign.channel_ids,
        },
        "assets": assets,
        "approverRoles": ["owner"],
        # The audit link arrives with 010 (approval and audit); reuse needs campaign create.
        "actions": {
            "canReuseStyle": "runs.start" in ctx.permissions
            and any(a["baseAssetId"] for a in assets),
            "canViewAudit": False,
        },
    }


@router.post(
    "/similar",
    operation_id="findSimilarCampaignLibraryAssets",
    response_model=SimilarPage,
    responses={404: ERRORS[404], 422: ERRORS[422], 503: ERRORS[503]},
)
async def find_similar(
    ctx: TenantCtx, services: ServicesDep, body: SimilarRequest
) -> dict[str, Any]:
    ctx.require("library.read")
    library = _library(services)
    args = {**body.model_dump(), "excludeCampaignId": ""}
    try:
        output = await library.find_similar(ctx, args)
    except ToolError as exc:
        if exc.code == "ASSET_NOT_FOUND":
            raise JrError("CAMPAIGN_LIBRARY_NOT_FOUND") from exc
        if exc.code == "BAD_ARGS":
            raise JrError("VALIDATION_ERROR", details={"fields": {"assetId": "invalid"}}) from exc
        raise JrError("SEARCH_UNAVAILABLE") from exc
    items = []
    records: dict[str, dict[str, Any]] = {}
    if body.scope == "approved":
        records = await library.records(ctx, [r["assetId"] for r in output["results"]])
    for result in output["results"]:
        url = ""
        if body.scope == "approved" and result["assetId"] in records:
            url = await library.read_link(ctx, records[result["assetId"]], "thumb")
        elif body.scope == "library" and services.library is not None:
            url = await _library_thumb(services, ctx, result["assetId"])
        items.append(
            {
                "assetId": result["assetId"],
                "kind": result["kind"],
                "role": result["role"],
                "campaignId": result["campaignId"],
                "channelId": result["channelId"],
                "score": result["score"],
                "reasons": result["reasons"],
                "url": url,
                "altText": result["captionId"] or result["captionEn"],
            }
        )
    visual = any("visual_match" in r["reasons"] for r in output["results"])
    fallback = "text_only" if body.assetId and not visual and items else "none"
    return {"items": items, "fallback": fallback}


async def _library_thumb(services: Any, ctx: TenantContext, asset_id: str) -> str:
    from app.library.storage import thumb_link

    found = await services.library.repo.get_assets(ctx, [asset_id])
    for asset, _ in found:
        if asset.id == asset_id and asset.tenantId == ctx.tenant_id:
            return await thumb_link(services.library.deps.blobs, ctx, asset) or ""
    return ""


@router.get(
    "/style-memory/preview",
    operation_id="previewStyleMemory",
    response_model=StyleMemoryPreview,
    responses={422: ERRORS[422]},
)
async def preview_style_memory(
    ctx: TenantCtx,
    services: ServicesDep,
    brandId: Annotated[str, Query(max_length=60)],
    skuId: Annotated[str, Query(max_length=44)] = "",
    occasion: Annotated[str, Query(max_length=40)] = "",
    channelIds: Annotated[list[str] | None, Query(max_length=10)] = None,
    presetId: Annotated[str, Query(max_length=60)] = "",
    pinned: Annotated[list[str] | None, Query(max_length=2)] = None,
) -> dict[str, Any]:
    ctx.require("library.read")
    library = _library(services)
    pins = await library.validate_pins(ctx, list(pinned or []), brandId)
    max_refs = library.config.style_memory.max_refs
    refs = [{**p, "source": "pinned"} for p in pins]
    reason = "ok"
    if len(refs) >= max_refs:
        reason = "slots_full"
    else:
        memory = await StyleMemory(library).pick(
            ctx,
            StyleBrief(
                brand_id=brandId,
                sku_id=skuId,
                occasion=occasion,
                channel_ids=tuple(channelIds or ()),
                preset_id=presetId,
            ),
            max_refs - len(refs),
            exclude_ids={p["assetId"] for p in pins},
        )
        refs.extend(memory)
        if not memory and not pins:
            reason = "no_approved_campaigns"
    records = await library.records(ctx, [r["assetId"] for r in refs])
    return {
        "enabled": True,
        "reason": reason,
        "refs": [
            {
                "assetId": r["assetId"],
                "campaignId": r.get("campaignId", ""),
                "source": r["source"],
                "url": await library.read_link(ctx, records.get(r["assetId"], {}), "thumb"),
            }
            for r in refs[:max_refs]
        ],
    }
