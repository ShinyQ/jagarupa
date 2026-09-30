"""Campaign admission (stub by the engine; feature surface replaces it with the full FR-008 to
FR-011 checks: regulated display, rules pre-check, quota-aware N, estimate).

`check` runs in the `campaign` kind `before_admit`, before G1 and the credit reservation, so a
refusal creates no run and reserves nothing. This stub checks the brand kit (`BRAND_KIT_NONE`)
and the product (`PRODUCT_NOT_READY`: cluster of the tenant with a ready cutout when a generative
channel is selected) and builds the render plan with the profile's default N.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from app.campaign import hooks, plan
from app.core.errors import JrError

if TYPE_CHECKING:
    from app.campaign.deps import CampaignDeps
    from app.campaign.hooks.base import BrandContext
    from app.campaign.models import CampaignBrief
    from app.campaign.profile import CampaignProfile
    from app.images.capabilities import RenderPlan
    from app.tenancy.context import TenantContext


@dataclass
class AdmissionPlan:
    n: int
    n_reason: str
    render_plan: RenderPlan
    brand_resolved: BrandContext
    product: dict[str, Any] = field(default_factory=dict)
    engine_id: str | None = None
    precheck: list[Any] = field(default_factory=list)


def _cutout_ready(asset: Any) -> bool:
    return asset.cutout.status == "ready" and asset.cutout.file is not None


async def product_readiness(
    deps: CampaignDeps, ctx: TenantContext, brief: CampaignBrief, generative: bool
) -> dict[str, Any]:
    """Pick the product photo with the best ready cutout from the tenant's SKU cluster."""
    sku = brief.productSkuClusterId
    if deps.library is None:
        raise JrError("PRODUCT_NOT_READY", details={"skuClusterId": sku, "reason": "missing"})
    repo = deps.library.repo
    found = await repo.get_cluster(ctx, sku)
    if found is None or found[0].tenantId != ctx.tenant_id or found[0].mergedInto:
        raise JrError("PRODUCT_NOT_READY", details={"skuClusterId": sku, "reason": "missing"})
    members = [
        a
        for a in await repo.list_cluster_members(ctx, sku)
        if a.tenantId == ctx.tenant_id and a.composition_eligible
    ]
    if brief.productAssetId:
        members = [a for a in members if a.id == brief.productAssetId]
    if not members:
        raise JrError("PRODUCT_NOT_READY", details={"skuClusterId": sku, "reason": "missing"})
    ready = [a for a in members if _cutout_ready(a)]
    if generative and not ready:
        raise JrError(
            "PRODUCT_NOT_READY", details={"skuClusterId": sku, "reason": "cutout_not_ready"}
        )
    pool = ready or members

    def score(asset: Any) -> tuple[int, str]:
        return (asset.quality.score if asset.quality else 0, asset.id)

    best = max(pool, key=score)
    return {
        "skuClusterId": sku,
        "assetId": best.id,
        "cutoutReady": _cutout_ready(best),
        "category": best.category,
    }


async def check(
    deps: CampaignDeps, ctx: TenantContext, brief: CampaignBrief, *, profile: CampaignProfile
) -> AdmissionPlan:
    brand = await hooks.get("brand_knowledge").resolve(ctx, brief.productSkuClusterId)
    try:
        generative = not plan.skips_generation(brief.channels)
    except KeyError as exc:
        raise JrError("VALIDATION_ERROR", details={"fields": {"channels": "unknown"}}) from exc
    product = await product_readiness(deps, ctx, brief, generative)
    engine_id: str | None = None
    max_refs = 0
    if generative and deps.images is not None:
        choice = deps.images.resolve_engine(ctx, brief.imageEngine, brief.allowFallback)
        engine_id = choice.engine_id
        wanted = 1 + 2 + (1 if brief.useStorePhotos else 0)  # cutout, style, store (FR-022)
        max_refs = min(wanted, deps.images.capabilities(engine_id).max_reference_images)
    n = profile.n_default if generative else 0
    render_plan = plan.build_render_plan(brief.channels, n, profile, max_refs)
    return AdmissionPlan(
        n=n,
        n_reason="default",
        render_plan=render_plan,
        brand_resolved=brand,
        product=product,
        engine_id=engine_id,
    )
