"""Default Brand Knowledge hook (FR-020): 004 `BrandService.resolve` (UMKM kit from Cosmos) plus
`BrandService.product_regulated` for the chosen product. 008 replaces it to add cited UMKM
playbook guidance (`playbookCitations`) to the same shape."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from app.campaign.hooks.base import BrandContext
from app.core.errors import JrError

if TYPE_CHECKING:
    from app.brand.service import BrandService
    from app.tenancy.context import TenantContext

# Copy registers the campaign engine writes (structured-brief.v1); the formal register of the
# 004 catalog is served with the UMKM casual preset.
COPY_REGISTERS = ("santai_umkm", "gaul_muda")


def banned_from_rubric(rubric: dict[str, Any], profile: dict[str, Any]) -> list[str]:
    terms: list[str] = []
    for group in (rubric.get("banned_terms") or {}).values():
        for lang in ("id", "en"):
            terms.extend(group.get(lang) or [])
    terms.extend((profile.get("bannedTerms") or {}).get("custom") or [])
    return list(dict.fromkeys(t.strip() for t in terms if t and t.strip()))


def product_snapshot(regulated: Any, sku_cluster_id: str | None) -> dict[str, Any]:
    if regulated is None:
        return {"skuClusterId": sku_cluster_id, "halal": {"status": "none"}, "registrations": []}
    halal = regulated.halal
    return {
        "skuClusterId": regulated.skuClusterId,
        "halal": {
            "status": halal.status,
            "certNumberRef": (
                f"regulated:{regulated.skuClusterId}:halal" if halal.certNumber else None
            ),
            "expiresAt": halal.expiresAt,
        },
        "registrations": [{"type": r.type, "number": r.number} for r in regulated.registrations],
    }


def brand_context(
    resolved: dict[str, Any], regulated: Any, sku_cluster_id: str | None
) -> BrandContext:
    profile = resolved.get("profile") or {}
    rubric = resolved.get("rubric") or {}
    tone = profile.get("tone") or {}
    register = tone.get("register")
    presets = [
        {"presetId": p["presetId"], "default": bool(p.get("default")), "lut": p.get("lut")}
        for p in profile.get("stylePresets") or []
        if p.get("presetId")
    ]
    return BrandContext(
        brand_id=resolved["brandId"],
        kit_version=int(resolved["kitVersion"]),
        source=str(resolved.get("source") or "auto_brand_kit"),
        register=register if register in COPY_REGISTERS else "santai_umkm",
        presets=presets,
        sapaan=tone.get("sapaan"),
        emoji_budget=int(tone.get("emojiMax") if tone.get("emojiMax") is not None else 1),
        rubric_id=rubric.get("id"),
        rubric_version=rubric.get("version"),
        rules_packs=list(resolved.get("rules_packs") or []),
        banned_terms=banned_from_rubric(rubric, profile),
        banned_groups=dict(rubric.get("banned_terms") or {}),
        product=product_snapshot(regulated, sku_cluster_id),
        category=profile.get("category"),
        rubric=rubric,
        profile=profile,
    )


class DefaultBrandKnowledge:
    def __init__(self, brand: BrandService) -> None:
        self.brand = brand

    async def resolve(self, ctx: TenantContext, sku_cluster_id: str | None) -> BrandContext:
        resolved = await self.brand.resolve(ctx)
        if resolved is None:
            raise JrError("BRAND_KIT_NONE")
        regulated = (
            await self.brand.product_regulated(ctx, sku_cluster_id) if sku_cluster_id else None
        )
        return brand_context(resolved, regulated, sku_cluster_id)
