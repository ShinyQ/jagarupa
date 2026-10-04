"""Brand Knowledge executor (T028, FR-020, FR-021, FR-048).

Calls the Brand Knowledge hook (default: 004 UMKM kit from Cosmos plus the product's regulated
facts; 008 adds cited UMKM playbook guidance), screens playbook citations with G3 before they can
reach the Art Director or the Copywriter, applies the brand's preset weights (reason chips,
bounded) and snapshots the brand context on the run (`campaign_brand_snapshot`). The resolved
rubric may lower the loop cap (profile). 008 pins the resolved rule set on the brand context,
writes the `run_rules_snapshot` document and emits `rules.resolved`."""

from __future__ import annotations

from agent_framework import Executor, WorkflowContext, handler

from app.campaign import hooks
from app.campaign.events import ProgressEvent
from app.campaign.executors.common import guard, out, step
from app.campaign.executors.state import BrandDone, BriefDone, CampaignState
from app.campaign.models import new_id
from app.campaign.profile import resolve_profile
from app.core.ids import iso


async def preset_weights(state: CampaignState) -> dict[str, float]:
    """Per-preset shares from the brand's reason chips (bounded, default preset kept)."""
    from app.campaign.preferences import weights_for

    assert state.brand is not None
    return await weights_for(state.deps.repo, state.ctx, state.brand)


async def screen_citations(state: CampaignState, wctx: WorkflowContext) -> None:
    """G3 over optional playbook passages (text never stored or emitted)."""
    brand = state.brand
    assert brand is not None
    docs = [
        {
            "source": f"playbook:{c.get('sourceId') or i}",
            "text": str(c.get("text") or ""),
            "i": str(i),
        }
        for i, c in enumerate(brand.playbook_citations)
        if c.get("text")
    ]
    if not docs:
        return
    if state.deps.g3 is None:
        # Fail closed: unscreened playbook passages never reach a model.
        brand.playbook_citations = [c for c in brand.playbook_citations if not c.get("text")]
        return

    async def emit(event_type: str, data: dict) -> None:
        await out(wctx, state, ProgressEvent(event_type, data))

    kept = await state.deps.g3.screen_documents(
        state.ctx, state.run_id, docs, emit, category="playbook"
    )
    keep = {d["i"] for d in kept}
    brand.playbook_citations = [
        c for i, c in enumerate(brand.playbook_citations) if not c.get("text") or str(i) in keep
    ]


async def pin_rules(state: CampaignState, wctx: WorkflowContext) -> None:
    """008 (FR-014): resolve the rule set once with the brand context, pin it on the brand
    context for copy checks, Guardian and final gate, write the `run_rules_snapshot` document
    (`rrs-<runId>`) and emit `rules.resolved` (references and counts only). A hook without
    packs (006 default) returns no snapshot and nothing is written."""
    brand = state.brand
    assert brand is not None
    resolver = getattr(hooks.get("rules"), "resolve", None)
    if resolver is None:
        return
    rules = await resolver(state.ctx, brand, state.brief)
    snapshot = rules.snapshot_doc(state.run_id)
    if snapshot is None:
        return
    brand.rules = rules
    brand.run_id = state.run_id
    constraints = getattr(hooks.get("rules"), "generation_constraints", None)
    if constraints is not None:
        state.generation_constraints = [
            str(c["text"])[:120] for c in await constraints(state.ctx, brand, state.brief)
        ]
    await state.deps.repo.put_doc(state.ctx, {**snapshot, "createdAt": iso()})
    state.campaign["rules"] = {
        **(state.campaign.get("rules") or {}),
        "packVersions": list(rules.pack_versions),
        "rulesFingerprint": rules.fingerprint,
        "snapshotId": snapshot["id"],
    }
    await out(wctx, state, ProgressEvent("rules.resolved", rules.event_data()))


async def run_brand(state: CampaignState, wctx: WorkflowContext) -> None:
    await step(wctx, state, "brand_knowledge", "started")
    brand = await hooks.get("brand_knowledge").resolve(state.ctx, state.brief.productSkuClusterId)
    name = await _product_name(state)
    if name and not brand.product.get("name"):
        # Frozen on the snapshot so the run keeps its title if the product is later removed.
        brand.product = {**brand.product, "name": name}
    state.brand = brand
    admitted = state.admission.profile if state.admission is not None else None
    state.profile = admitted or resolve_profile(brand.rubric)
    weights = await preset_weights(state)
    for preset in brand.presets:
        preset["weight"] = weights.get(preset["presetId"])
    await screen_citations(state, wctx)
    await pin_rules(state, wctx)
    snapshot_id = new_id("brand_snapshot")
    await state.deps.repo.put_doc(
        state.ctx,
        {
            "id": snapshot_id,
            "type": "campaign_brand_snapshot",
            "runId": state.run_id,
            **brand.snapshot_doc(),
            "createdAt": iso(),
        },
    )
    state.brand_snapshot_id = snapshot_id
    state.campaign["brandSnapshotId"] = snapshot_id
    state.campaign["profile"] = state.profile.snapshot(n_chosen=state.n, n_reason=state.n_reason)
    await step(
        wctx,
        state,
        "brand_knowledge",
        "completed",
        params={
            "kitVersion": brand.kit_version,
            "presets": len(brand.presets),
            "citations": len(brand.playbook_citations),
        },
    )


class BrandKnowledgeExecutor(Executor):
    def __init__(self, state: CampaignState) -> None:
        super().__init__(id="brand_knowledge")
        self.state = state

    @handler
    async def run(self, msg: BriefDone, ctx: WorkflowContext[BrandDone, ProgressEvent]) -> None:
        state = self.state
        await guard(state, "brand_knowledge", run_brand(state, ctx))
        if not state.stopped():
            await ctx.send_message(BrandDone())


async def _product_name(state: CampaignState) -> str | None:
    """Display name of the brief's SKU cluster (tenant partition read); None when unknown."""
    sku = state.brief.productSkuClusterId
    repo = getattr(getattr(state.deps, "library", None), "repo", None)
    if not sku or repo is None:
        return None
    try:
        found = await repo.get_cluster(state.ctx, sku)
    except Exception:  # noqa: BLE001 - the name is a nice-to-have, never block the run
        return None
    if found is None or found[0].tenantId != state.ctx.tenant_id:
        return None
    name = (found[0].name or "").strip()[:80]
    return name or None

