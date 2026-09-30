"""Item brief builder and series look (feature 014, research R7, R8, R12, T035, T036).

Every plan item carries a full CampaignBrief v1 (with the 014 patch): occasion from the moment,
promo period from the selling window, the plan's series look (one preset, pinned references,
store photos, engine), `candidateCount: 1` so 006 skips the pick. Briefs are validated with the
006 model and brief rules; product readiness and engine allowance are marked on the item so the
seller sees issues before confirming.
"""

from __future__ import annotations

import hashlib
import json
from datetime import date
from typing import TYPE_CHECKING, Any

from app.campaign import admission, options
from app.campaign.models import CampaignBrief
from app.core.errors import JrError
from app.planner import ports

if TYPE_CHECKING:
    from app.planner.core import PlannerCore
    from app.planner.occurrences import Occurrence
    from app.tenancy.context import TenantContext

BRIEF_FIELDS = frozenset(CampaignBrief.model_fields)


def brief_hash(brief: dict[str, Any]) -> str:
    raw = json.dumps(brief, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(raw.encode()).hexdigest()[:32]


def local_label(occ: Occurrence) -> str | None:
    """Occasion label for `local_event`: the custom moment name, else the regional moment id in
    title case (the Copywriter localizes it; moment names never reach the image engine)."""
    if occ.occasion != "local_event":
        return None
    if occ.custom_name:
        return occ.custom_name[:40]
    return (occ.moment_id or "acara").replace("_", " ").title()[:40]


def look_fields(look: dict[str, Any]) -> dict[str, Any]:
    fields: dict[str, Any] = {
        "presetId": look["presetId"],
        "useStorePhotos": bool(look.get("useStorePhotos", False)),
        "imageEngine": look["imageEngine"],
        "allowFallback": bool(look.get("allowFallback", True)),
    }
    # 011 brief fields are only sent once the merged brief model has them.
    if "styleReferenceAssetIds" in BRIEF_FIELDS:
        fields["styleReferenceAssetIds"] = list(look.get("styleReferenceAssetIds") or [])
    if "styleMemory" in BRIEF_FIELDS:
        fields["styleMemory"] = False
    return fields


def build_brief(
    occ: Occurrence,
    sku: str,
    channels: list[str],
    look: dict[str, Any],
    languages: list[str],
    today: date,
) -> dict[str, Any]:
    goal = occ.suggested_goal or "occasion"
    brief: dict[str, Any] = {
        "schemaVersion": 1,
        "productSkuClusterId": sku,
        "goal": goal,
        "occasion": occ.occasion,
        "channels": list(dict.fromkeys(channels)),
        "languages": languages,
        "candidateCount": 1,
        **look_fields(look),
    }
    label = local_label(occ)
    if label:
        brief["occasionLabel"] = label
    if goal == "promo" and occ.window_start and occ.window_end:
        brief["promo"] = {
            "type": "none",
            "startDate": max(occ.window_start, today).isoformat(),
            "endDate": max(occ.window_end, today).isoformat(),
        }
    return CampaignBrief.model_validate(brief).model_dump(mode="json", exclude_none=True)


def apply_look(brief: dict[str, Any], look: dict[str, Any]) -> dict[str, Any]:
    """Series look onto an existing brief (FR-033); keeps the seller's per-item edits."""
    merged = {**brief, **look_fields(look), "candidateCount": 1}
    return CampaignBrief.model_validate(merged).model_dump(mode="json", exclude_none=True)


async def default_look(core: PlannerCore, ctx: TenantContext) -> dict[str, Any]:
    """Proposed series look: brand default preset, 011 references, tenant engine default."""
    brand = await options.brand_or_none(ctx)
    if brand is None:
        raise JrError("BRAND_KIT_NONE")
    preset = brand.default_preset or "auto"
    images = core.campaign.images if core.campaign else None
    if images is None:
        raise JrError("PLAN_ESTIMATE_UNAVAILABLE")
    engine = images.catalog.effective_default(ctx.tenant.settings)
    refs = await ports.get("style_refs").propose(ctx, brand.brand_id, preset, 2)
    return {
        "presetId": preset,
        "styleReferenceAssetIds": list(dict.fromkeys(refs))[:2],
        "useStorePhotos": False,
        "imageEngine": engine,
        "allowFallback": bool(images.auto_fallback(ctx)),
    }


async def check_look(
    core: PlannerCore, ctx: TenantContext, look: dict[str, Any]
) -> tuple[dict[str, Any], list[str]]:
    """Validate a series look against the brand and the tenant; returns (look, notices)."""
    notices: list[str] = []
    brand = await options.brand_or_none(ctx)
    if brand is None:
        raise JrError("BRAND_KIT_NONE")
    look = dict(look)
    if brand.preset_ids and look["presetId"] not in brand.preset_ids:
        look["presetId"] = brand.default_preset or brand.preset_ids[0]
        notices.append("PRESET_FALLBACK")
    refs = list(look.get("styleReferenceAssetIds") or [])
    kept = await ports.get("style_refs").keep_valid(ctx, refs) if refs else []
    if len(kept) != len(refs):
        notices.append("STYLE_REF_DROPPED")
    look["styleReferenceAssetIds"] = kept[:2]
    return look, notices


async def product_issue(core: PlannerCore, ctx: TenantContext, brief: dict[str, Any]) -> str | None:
    """None when the product can be used, else an attention code."""
    deps = core.campaign
    if deps is None:
        return "PRODUCT_NOT_READY"
    members = await admission.cluster_members(deps, ctx, brief["productSkuClusterId"])
    if members is None:
        raise JrError("NOT_FOUND")
    channels = list(brief.get("channels") or [])
    try:
        from app.campaign.plan import skips_generation

        generative = not skips_generation(channels)
    except KeyError as exc:
        raise JrError("VALIDATION_ERROR", details={"fields": {"channels": "unknown"}}) from exc
    if not members:
        return "PRODUCT_NOT_READY"
    if generative and admission.not_ready_reason(members) is not None:
        return "PRODUCT_NOT_READY"
    return None


def engine_issue(core: PlannerCore, ctx: TenantContext, brief: dict[str, Any]) -> str | None:
    images = core.campaign.images if core.campaign else None
    if images is None:
        return "IMAGE_ENGINE_UNAVAILABLE"
    try:
        images.resolve_engine(ctx, brief.get("imageEngine"), brief.get("allowFallback"))
    except JrError:
        return "IMAGE_ENGINE_UNAVAILABLE"
    return None


def validate_item_brief(brief: dict[str, Any], today: date) -> dict[str, Any]:
    model = CampaignBrief.model_validate(brief)
    admission.validate_brief(model, today)
    if model.candidateCount not in (None, 1):
        raise JrError("VALIDATION_ERROR", details={"fields": {"candidateCount": "must_be_1"}})
    return model.model_dump(mode="json", exclude_none=True)
