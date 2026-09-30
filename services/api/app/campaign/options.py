"""Brief form options for the active tenant (T025, FR-002, FR-004, FR-006, FR-038).

Everything comes from data: the campaign profile (fields, N default, loop cap, languages), the brief
catalog (goals, occasions, promo types), the channel packs (generation mode), the tenant library
(products with cutout readiness), the 004 regulated profile (halal and registration toggles) and the
brand kit presets. The tenant is only the context tenant.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from app.campaign import hooks
from app.campaign.admission import (
    halal_allowed,
    not_ready_reason,
    profile_for,
    registration_types,
)
from app.campaign.config import channel_packs, reason_chips
from app.campaign.hooks.brand_knowledge import product_snapshot
from app.campaign.profile import load_brief_catalog, resolve_profile
from app.core.errors import JrError

if TYPE_CHECKING:
    from app.campaign.deps import CampaignDeps
    from app.campaign.hooks.base import BrandContext
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)

N_CHOICES = (4, 2, 1)


def _items(entries: list[dict[str, Any]]) -> list[dict[str, str]]:
    return [{"id": str(e["id"]), "labelKey": str(e["labelKey"])} for e in entries]


def preset_label_key(preset_id: str) -> str:
    return f"brand.preset.{preset_id}.label"


async def brand_or_none(ctx: TenantContext) -> BrandContext | None:
    try:
        return await hooks.get("brand_knowledge").resolve(ctx, None)
    except JrError as exc:
        if exc.code == "BRAND_KIT_NONE":
            return None
        raise


async def _regulated(deps: CampaignDeps, ctx: TenantContext, sku: str, brand_ready: bool) -> Any:
    if not brand_ready or deps.brand is None:
        return None
    try:
        return await deps.brand.product_regulated(ctx, sku)
    except JrError:
        return None


async def products(
    deps: CampaignDeps, ctx: TenantContext, brand_ready: bool
) -> list[dict[str, Any]]:
    if deps.library is None:
        return []
    repo = deps.library.repo
    out: list[dict[str, Any]] = []
    for cluster, _ in await repo.list_clusters(ctx):
        if cluster.mergedInto or cluster.tenantId != ctx.tenant_id:
            continue
        members = [
            a
            for a in await repo.list_cluster_members(ctx, cluster.id)
            if a.tenantId == ctx.tenant_id and a.composition_eligible
        ]
        cover = cluster.coverAssetId or (members[0].id if members else None)
        if not cover:
            continue
        reason = not_ready_reason(members)
        snapshot = product_snapshot(
            await _regulated(deps, ctx, cluster.id, brand_ready), cluster.id
        )
        out.append(
            {
                "skuClusterId": cluster.id,
                "name": cluster.name,
                "coverAssetId": cover,
                "cutoutReady": reason is None,
                "halalDisplayAllowed": halal_allowed(snapshot),
                "registrations": registration_types(snapshot),
                "notReadyReason": reason,
            }
        )
    out.sort(key=lambda p: (p["name"].lower(), p["skuClusterId"]))
    return out


def presets(brand: BrandContext | None) -> list[dict[str, Any]]:
    if brand is None:
        return []
    default = brand.default_preset
    return [
        {
            "presetId": pid,
            "labelKey": preset_label_key(pid),
            "isDefault": pid == default,
        }
        for pid in brand.preset_ids
    ]


def n_default(value: int) -> int:
    return next((n for n in N_CHOICES if n <= value), 1)


async def build_options(deps: CampaignDeps, ctx: TenantContext) -> dict[str, Any]:
    ctx.require("runs.start")
    brand = await brand_or_none(ctx)
    profile = profile_for(resolve_profile(None), brand)
    catalog = load_brief_catalog()
    return {
        "fields": {
            "visible": list(profile.brief_fields_visible),
            "required": list(profile.brief_fields_required),
        },
        "goals": _items(catalog["goals"]),
        "occasions": _items([o for o in catalog["occasions"] if not o.get("plannerOnly")]),
        "promoTypes": _items(catalog["promoTypes"]),
        "channels": [
            {
                "id": pack.channel_id,
                "labelKey": pack.label_key,
                "ratio": pack.ratio,
                "generationMode": pack.generation_mode,
            }
            for pack in channel_packs().values()
        ],
        "products": await products(deps, ctx, brand is not None),
        "presets": presets(brand),
        "chips": _items(reason_chips()["chips"]),
        "nDefault": n_default(profile.n_default),
        "loopCap": profile.loop_cap,
        "languages": list(profile.languages),
        "brandReady": brand is not None,
    }
