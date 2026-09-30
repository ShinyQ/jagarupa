"""Campaign admission (FR-001 to FR-012, FR-038, research R3).

`check` runs in the `campaign` kind `before_admit`, inside the 001 `RunService.start` and before
G1, the credit reservation and the queue, so every refusal creates no run and reserves nothing:

1. brief rules (FR-001, FR-005): prices and promo period (`VALIDATION_ERROR` with field codes);
2. product count against the profile (`PRODUCT_NOT_ALLOWED`);
3. brand resolved through the Brand Knowledge hook (`BRAND_KIT_NONE`);
4. product readiness: tenant SKU cluster with a ready cutout for generative channels
   (`PRODUCT_NOT_READY`);
5. regulated display: halal mark only with a valid certificate, registration type only when on
   file (`REGULATED_DISPLAY_INVALID`);
6. rules pre-check hook on claims and promo fields: BLOCKER refuses (`CLAIM_BLOCKED`), MAJOR needs
   a `majorConfirmations` entry with a valid reason per finding fingerprint (008; 006 findings
   without a fingerprint accept `confirmedMajorRuleIds`) (`CLAIM_CONFIRMATION_REQUIRED`,
   `CONFIRMATION_REASON_INVALID`), confirming a BLOCKER is `RULE_NOT_OVERRIDABLE`; confirmations
   plus the pinned `packVersions` and `rulesFingerprint` are returned for the run;
7. engine resolution (005) and the quota-aware candidate count N priced through
   `ImageService.estimate` (`ESTIMATE_UNAVAILABLE`).
"""

from __future__ import annotations

import dataclasses
import logging
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import TYPE_CHECKING, Any
from zoneinfo import ZoneInfo

from app.campaign import hooks, plan
from app.campaign.profile import resolve_profile
from app.core.errors import JrError
from app.core.ids import iso

if TYPE_CHECKING:
    from app.campaign.deps import CampaignDeps
    from app.campaign.hooks.base import BrandContext
    from app.campaign.models import CampaignBrief, PrecheckFinding
    from app.campaign.profile import CampaignProfile
    from app.images.capabilities import RenderPlan
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)

JAKARTA = ZoneInfo("Asia/Jakarta")
VALID_HALAL = frozenset({"valid", "expiring"})
# References sent per draft (FR-022): product cutout, up to two style images, optional store photo.
STYLE_REFERENCES = 2


@dataclass
class AdmissionPlan:
    n: int
    n_reason: str
    render_plan: RenderPlan
    brand_resolved: BrandContext
    product: dict[str, Any] = field(default_factory=dict)
    engine_id: str | None = None
    precheck: list[Any] = field(default_factory=list)
    profile: CampaignProfile | None = None
    claim_confirmations: list[dict[str, Any]] = field(default_factory=list)
    estimate: dict[str, Any] | None = None
    # 011: pinned style references mapped to their base images (`{assetId, campaignId, source}`).
    style_refs: list[dict[str, Any]] = field(default_factory=list)
    # 015: `campaign.voice` provenance when the brief came from a confirmed voice brief.
    voice: dict[str, Any] | None = None
    pack_versions: list[dict[str, Any]] = field(default_factory=list)
    rules_fingerprint: str | None = None


@dataclass
class Quote:
    """Render plan with the quota-aware N for one brief (estimate endpoint and admission)."""

    n: int
    n_reason: str
    render_plan: RenderPlan
    engine_id: str | None
    skips_generation: bool
    estimates: list[dict[str, Any]]


# Brief rules (FR-001, FR-005) ---------------------------------------------------------------


def today_jakarta() -> date:
    return datetime.now(JAKARTA).date()


def validate_brief(brief: Any, today: date | None = None) -> None:
    """Price and promo period rules; lengths and enums are enforced by the brief model."""
    fields: dict[str, str] = {}
    promo = getattr(brief, "promo", None)
    if promo is not None:
        normal, price = promo.normalPriceIdr, promo.promoPriceIdr
        if normal is not None and price is not None and price >= normal:
            fields["promo.promoPriceIdr"] = "promo_price_not_lower"
        if promo.type == "price_cut" and (normal is None or price is None):
            key = "promo.normalPriceIdr" if normal is None else "promo.promoPriceIdr"
            fields[key] = "required"
        if promo.type == "percent_discount" and promo.percent is None:
            fields["promo.percent"] = "required"
        start, end = promo.startDate, promo.endDate
        if start is not None and end is not None and end < start:
            fields["promo.endDate"] = "end_before_start"
        elif end is not None and end < (today or today_jakarta()):
            fields["promo.endDate"] = "in_past"
    # 014: a local event names itself (occasionLabel, screened by G1 with the other free text).
    if getattr(brief, "occasion", None) == "local_event" and not getattr(
        brief, "occasionLabel", None
    ):
        fields["occasionLabel"] = "required"
    if fields:
        raise JrError("VALIDATION_ERROR", details={"fields": fields})


def check_product_count(brief: Any, profile: CampaignProfile) -> None:
    sku = getattr(brief, "productSkuClusterId", None)
    if profile.product_required and not sku:
        raise JrError("VALIDATION_ERROR", details={"fields": {"productSkuClusterId": "required"}})
    if sku and profile.max_products < 1:
        raise JrError("PRODUCT_NOT_ALLOWED")


# Product readiness --------------------------------------------------------------------------


def _cutout_ready(asset: Any) -> bool:
    return asset.cutout.status == "ready" and asset.cutout.file is not None


def not_ready_reason(members: list[Any]) -> str | None:
    """None when a member has a ready cutout, else `cutout_failed`, `quality_poor` or
    `cutout_missing` (options `notReadyReason`, `PRODUCT_NOT_READY` details)."""
    if any(_cutout_ready(a) for a in members):
        return None
    if any(a.cutout.status == "failed" for a in members):
        return "cutout_failed"
    if members and all(a.quality is not None and a.quality.band == "poor" for a in members):
        return "quality_poor"
    return "cutout_missing"


async def cluster_members(deps: CampaignDeps, ctx: TenantContext, sku: str) -> list[Any] | None:
    """Composition-eligible members of a tenant SKU cluster; None when the cluster is not the
    tenant's (or merged away)."""
    if deps.library is None:
        return None
    repo = deps.library.repo
    found = await repo.get_cluster(ctx, sku)
    if found is None or found[0].tenantId != ctx.tenant_id or found[0].mergedInto:
        return None
    return [
        a
        for a in await repo.list_cluster_members(ctx, sku)
        if a.tenantId == ctx.tenant_id and a.composition_eligible
    ]


async def owned_asset(deps: CampaignDeps, ctx: TenantContext, asset_id: str) -> Any | None:
    if deps.library is None:
        return None
    found = await deps.library.repo.get_asset(ctx, asset_id)
    if found is None or found[0].tenantId != ctx.tenant_id:
        return None
    return found[0]


async def product_readiness(
    deps: CampaignDeps, ctx: TenantContext, brief: CampaignBrief, generative: bool
) -> dict[str, Any]:
    """Pick the product photo with the best ready cutout from the tenant's SKU cluster."""
    sku = brief.productSkuClusterId
    members = await cluster_members(deps, ctx, sku)
    if members is None:
        raise JrError("PRODUCT_NOT_READY", details={"skuClusterId": sku, "reason": "missing"})
    if brief.productAssetId:
        asset = await owned_asset(deps, ctx, brief.productAssetId)
        if asset is None:
            raise JrError("NOT_FOUND")
        if asset.skuClusterId != sku:
            # A photo of another product: two products in one brief.
            raise JrError("PRODUCT_NOT_ALLOWED")
        members = [a for a in members if a.id == brief.productAssetId]
    if not members:
        raise JrError("PRODUCT_NOT_READY", details={"skuClusterId": sku, "reason": "missing"})
    ready = [a for a in members if _cutout_ready(a)]
    if generative and not ready:
        reason = not_ready_reason(members) or "cutout_missing"
        raise JrError("PRODUCT_NOT_READY", details={"skuClusterId": sku, "reason": reason})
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


# Regulated display (FR-004) -----------------------------------------------------------------


def halal_allowed(product: dict[str, Any] | None) -> bool:
    """Product snapshot (`BrandContext.product`) has a valid, unexpired halal certificate."""
    return ((product or {}).get("halal") or {}).get("status") in VALID_HALAL


def registration_types(product: dict[str, Any] | None) -> list[str]:
    return list(dict.fromkeys(r["type"] for r in (product or {}).get("registrations") or []))


def check_regulated_display(brief: CampaignBrief, brand: BrandContext) -> None:
    product = brand.product or {}
    if brief.showHalalMark and not halal_allowed(product):
        raise JrError("REGULATED_DISPLAY_INVALID", details={"field": "showHalalMark"})
    if brief.showRegistration != "none" and brief.showRegistration not in registration_types(
        product
    ):
        raise JrError("REGULATED_DISPLAY_INVALID", details={"field": "showRegistration"})


# Claims pre-check (FR-010) ------------------------------------------------------------------


async def run_precheck(
    ctx: TenantContext, brief: Any, brand: BrandContext | None
) -> list[PrecheckFinding]:
    return list(await hooks.get("rules").precheck(ctx, brief, brand))


def precheck_summary(findings: list[PrecheckFinding]) -> tuple[bool, list[str]]:
    """(canStart ignoring confirmations, MAJOR rule ids that need a confirmation)."""
    blocked = any(f.severity == "BLOCKER" for f in findings)
    majors = list(dict.fromkeys(f.ruleId for f in findings if f.severity == "MAJOR"))
    return not blocked, majors


def _finding_detail(f: PrecheckFinding) -> dict[str, Any]:
    """006 compact shape; 008 findings (with a fingerprint) carry their rule-finding.v1 fields."""
    if not f.fingerprint:
        return {"ruleId": f.ruleId, "field": f.field, "messageKey": f.messageKey}
    return f.model_dump(exclude_none=True)


def _check_confirmation_targets(brief: CampaignBrief, findings: list[PrecheckFinding]) -> None:
    """A confirmation may only name an open MAJOR finding: BLOCKER, MINOR and INFO findings are
    never overridable (`RULE_NOT_OVERRIDABLE`)."""
    by_fp = {f.fingerprint: f for f in findings if f.fingerprint}
    majors = {f.ruleId for f in findings if f.severity == "MAJOR"}
    for c in brief.majorConfirmations or []:
        target = by_fp.get(c.findingFingerprint)
        if target is None and c.ruleId not in majors:
            target = next((f for f in findings if f.ruleId == c.ruleId), None)
        if target is not None and target.severity != "MAJOR":
            raise JrError(
                "RULE_NOT_OVERRIDABLE",
                details={"ruleId": target.ruleId, "severity": target.severity},
            )


def _reason_ok(f: PrecheckFinding, reason_id: str, reason_text: str | None) -> bool:
    allowed = {*(f.confirmReasonIds or []), "other"}
    if reason_id not in allowed:
        return False
    needs_text = reason_id in {"other", *f._text_reason_ids, *(f.confirmReasonsRequiringText or [])}
    return not needs_text or bool(reason_text and 10 <= len(reason_text.strip()) <= 300)


def enforce_precheck(
    ctx: TenantContext, brief: CampaignBrief, findings: list[PrecheckFinding]
) -> list[dict[str, Any]]:
    """Refuse on BLOCKER (`CLAIM_BLOCKED`), on a confirmation of a non-MAJOR finding
    (`RULE_NOT_OVERRIDABLE`) and on open MAJOR findings without a valid confirmation
    (`CLAIM_CONFIRMATION_REQUIRED`, `CONFIRMATION_REASON_INVALID`); return the recorded
    confirmations. 008 findings (with a fingerprint) need a `majorConfirmations` entry with a
    reason; fingerprint-less findings (006 default hook) still accept `confirmedMajorRuleIds`."""
    _check_confirmation_targets(brief, findings)
    blockers = [f for f in findings if f.severity == "BLOCKER"]
    if blockers:
        details: dict[str, Any] = {"findings": [_finding_detail(f) for f in blockers]}
        fingerprints = [f.fingerprint for f in blockers if f.fingerprint]
        if fingerprints:
            details["fingerprints"] = fingerprints
        raise JrError("CLAIM_BLOCKED", details=details)
    confirmations = {c.findingFingerprint: c for c in brief.majorConfirmations or []}
    legacy = set(brief.confirmedMajorRuleIds or []) | {
        c.ruleId for c in brief.majorConfirmations or []
    }
    at = iso()
    recorded: list[dict[str, Any]] = []
    missing: list[PrecheckFinding] = []
    for f in (f for f in findings if f.severity == "MAJOR"):
        if not f.fingerprint:
            if f.ruleId in legacy:
                recorded.append({"ruleId": f.ruleId, "confirmedBy": ctx.user_id, "at": at})
            else:
                missing.append(f)
            continue
        c = confirmations.get(f.fingerprint)
        if c is None or c.ruleId != f.ruleId:
            missing.append(f)
            continue
        if not _reason_ok(f, c.reasonId, c.reasonText):
            raise JrError(
                "CONFIRMATION_REASON_INVALID", details={"ruleId": f.ruleId, "reasonId": c.reasonId}
            )
        recorded.append(
            {
                "ruleId": f.ruleId,
                "findingFingerprint": f.fingerprint,
                "reasonId": c.reasonId,
                "packId": f.packId,
                "packVersion": f.packVersion,
                "confirmedBy": ctx.user_id,
                "at": at,
            }
        )
    if missing:
        details = {"ruleIds": list(dict.fromkeys(f.ruleId for f in missing))}
        fingerprints = [f.fingerprint for f in missing if f.fingerprint]
        if fingerprints:
            details["fingerprints"] = fingerprints
        raise JrError("CLAIM_CONFIRMATION_REQUIRED", details=details)
    unique: dict[str, dict[str, Any]] = {}
    for item in recorded:
        unique.setdefault(item.get("findingFingerprint") or item["ruleId"], item)
    return list(unique.values())


async def resolve_rules(ctx: TenantContext, brief: Any, brand: BrandContext | None) -> Any:
    """The rules hook's resolution (`packVersions`, `rulesFingerprint`), or None when the
    installed hook has no `resolve` (006 test doubles)."""
    resolver = getattr(hooks.get("rules"), "resolve", None)
    if resolver is None:
        return None
    return await resolver(ctx, brand, brief)


# Engine, N and estimate (FR-006, FR-038, research R3) ---------------------------------------


def profile_for(profile: CampaignProfile, brand: BrandContext | None) -> CampaignProfile:
    """Lower the loop cap with the brand rubric `refine.max_loops` (never raise it)."""
    rubric = brand.rubric if brand is not None else None
    if not rubric:
        return profile
    lowered = resolve_profile(rubric).loop_cap
    return dataclasses.replace(profile, loop_cap=max(1, min(profile.loop_cap, lowered)))


def _rpm(deps: CampaignDeps, engine_id: str) -> int:
    images = deps.images
    assert images is not None
    catalog = images.catalog
    gate = images.gates.get(
        engine_id, catalog.rate(engine_id), catalog.config(engine_id).concurrency
    )
    return int(gate.effective_rpm)


async def _credits_available(deps: CampaignDeps, ctx: TenantContext) -> int:
    summary = await deps.runs.ledger.summary(ctx, limit=1)
    return int(summary.get("available", 0))


def requested_n(brief: Any, profile: CampaignProfile) -> int:
    """Profile `nDefault`, lowered by the brief `candidateCount` (014 plan items send 1)."""
    wanted = getattr(brief, "candidateCount", None)
    return min(int(wanted), profile.n_default) if wanted else profile.n_default


async def quote(
    deps: CampaignDeps,
    ctx: TenantContext,
    brief: Any,
    profile: CampaignProfile,
    *,
    all_engines: bool = False,
) -> Quote:
    """Resolve the engine, choose N and price the render plan. `all_engines` prices every offered
    engine (estimate endpoint); admission prices the resolved engine only."""
    channels = list(brief.channels)
    try:
        generative = not plan.skips_generation(channels)
    except KeyError as exc:
        raise JrError("VALIDATION_ERROR", details={"fields": {"channels": "unknown"}}) from exc
    base = deps.runs.platform.price("campaign")
    if not generative:
        render_plan = plan.build_render_plan(channels, 0, profile, 0)
        return Quote(1, "default", render_plan, None, True, [])
    images = deps.images
    if images is None:
        raise JrError("ESTIMATE_UNAVAILABLE")
    choice = images.resolve_engine(ctx, brief.imageEngine, brief.allowFallback)
    engine_id = choice.engine_id
    try:
        caps = images.capabilities(engine_id)
        wanted = 1 + STYLE_REFERENCES + (1 if brief.useStorePhotos else 0)
        max_refs = min(wanted, caps.max_reference_images)

        def plan_for(n: int) -> RenderPlan:
            return plan.build_render_plan(channels, n, profile, max_refs)

        def credits_for(n: int) -> int:
            return base + images.estimate(ctx, plan_for(n), engine_id)[0].credits

        n, reason = plan.choose_n(
            requested_n(brief, profile),
            _rpm(deps, engine_id),
            profile.draft_deadline_s,
            await _credits_available(deps, ctx),
            credits_for,
            engine_ok=caps.generate or caps.edit,
        )
        render_plan = plan_for(n)
        priced = images.estimate(ctx, render_plan, None if all_engines else engine_id)
    except JrError:
        raise
    except Exception as exc:  # noqa: BLE001 - any pricing failure blocks the start (FR-006)
        logger.warning("campaign estimate failed: %s", type(exc).__name__)
        raise JrError("ESTIMATE_UNAVAILABLE") from exc
    if not priced:
        raise JrError("ESTIMATE_UNAVAILABLE")
    return Quote(
        n=n,
        n_reason=reason,
        render_plan=render_plan,
        engine_id=engine_id,
        skips_generation=False,
        estimates=[e.model_dump(by_alias=True) for e in priced],
    )


# Admission ----------------------------------------------------------------------------------


async def check_voice(
    deps: CampaignDeps, ctx: TenantContext, brief: CampaignBrief
) -> dict[str, Any] | None:
    """015 FR-035: a linked voice brief must be the caller's, unexpired, confirmed and unused
    (`NOT_FOUND`, `VOICE_BRIEF_UNCONFIRMED`, `VOICE_BRIEF_USED`); returns its provenance."""
    voice_brief_id = getattr(brief, "voiceBriefId", None)
    if not voice_brief_id:
        return None
    if deps.voice is None:
        raise JrError("NOT_FOUND")
    return await deps.voice.admission_check(ctx, voice_brief_id)


async def check_revision(
    deps: CampaignDeps, ctx: TenantContext, brief: CampaignBrief, brand: BrandContext
) -> None:
    """010 FR-014: `revisionOf` names a request of this tenant and brand in `changes_requested`."""
    approval_id = getattr(brief, "revisionOf", None)
    if not approval_id:
        return
    if deps.approvals is None:
        raise JrError("APPROVAL_REVISION_INVALID")
    await deps.approvals.validate_revision_of(ctx, approval_id, brand.brand_id)


async def check(
    deps: CampaignDeps, ctx: TenantContext, brief: CampaignBrief, *, profile: CampaignProfile
) -> AdmissionPlan:
    voice = await check_voice(deps, ctx, brief)
    validate_brief(brief)
    check_product_count(brief, profile)
    try:
        generative = not plan.skips_generation(brief.channels)
    except KeyError as exc:
        raise JrError("VALIDATION_ERROR", details={"fields": {"channels": "unknown"}}) from exc
    brand = await hooks.get("brand_knowledge").resolve(ctx, brief.productSkuClusterId)
    await check_revision(deps, ctx, brief, brand)
    profile = profile_for(profile, brand)
    product = await product_readiness(deps, ctx, brief, generative)
    check_regulated_display(brief, brand)
    style_refs = await validate_style_pins(deps, ctx, brief, brand)
    findings = await run_precheck(ctx, brief, brand)
    confirmations = enforce_precheck(ctx, brief, findings)
    resolution = await resolve_rules(ctx, brief, brand)
    priced = await quote(deps, ctx, brief, profile)
    n = priced.n if generative else 0
    return AdmissionPlan(
        n=n,
        n_reason=priced.n_reason,
        render_plan=priced.render_plan,
        brand_resolved=brand,
        product=product,
        engine_id=priced.engine_id,
        precheck=findings,
        profile=profile,
        claim_confirmations=confirmations,
        estimate=priced.estimates[0] if priced.estimates else None,
        style_refs=style_refs,
        voice=voice,
        pack_versions=list(getattr(resolution, "pack_versions", None) or []),
        rules_fingerprint=getattr(resolution, "fingerprint", None),
    )


async def validate_style_pins(
    deps: CampaignDeps, ctx: TenantContext, brief: CampaignBrief, brand: BrandContext
) -> list[dict[str, Any]]:
    """011 FR-041: pinned ids must be approved campaign assets of the tenant and the brief's
    brand; each is replaced by its base image (never a composed image, constitution VI)."""
    pins = list(getattr(brief, "styleReferenceAssetIds", None) or [])
    if not pins:
        return []
    if len(pins) > STYLE_REFERENCES:
        raise JrError("STYLE_REF_LIMIT", details={"max": STYLE_REFERENCES})
    services = deps.campaign_library
    if services is None:
        raise JrError("STYLE_REF_NOT_ELIGIBLE", details={"assetId": pins[0], "reason": "not_found"})
    return await services.library.validate_pins(ctx, pins, brand.brand_id)
