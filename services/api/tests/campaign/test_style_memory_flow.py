"""011 end to end in the campaign engine (US1, FR-023, FR-042 to FR-045): style memory fills the
style slots with approved base images of the brand (in-process fallback without an MCP server),
the run records and emits the selection, and the save step saves every composed asset as a
final asset before the approval hook, never failing the run."""

from __future__ import annotations

from app.campaign import hooks
from app.campaign.hooks.base import ComposeResult
from tests.campaign.conftest import (
    build_campaign_env,
    run_events,
    start_campaign,
    validate_event,
    wait_gate,
)
from tests.conftest import TENANT_A, wait_terminal
from tests.doubles import png_bytes
from tests.tenancy.cross_tenant_tools import MemCampaignLibraryRepository, RecordingSearchIndex

BASE = "la-01JSTYLEBASEAAAAAAAAAA1"
COMPOSED = "la-01JSTYLECOMPAAAAAAAAAA1"


async def _seed_approved(cenv, repo, search, brand_id: str) -> None:
    ctx = cenv.ctx(TENANT_A)
    ref = await cenv.brand_env.lib.blobs.put(
        ctx, "library", f"library/{BASE}/working.png", png_bytes(), "image/png"
    )
    common = {
        "status": "ready",
        "campaignId": "cr-01JPREVCAMPAIGNAAAAAAA1",
        "runId": "r-01JPREVRUNAAAAAAAAAAAA1",
        "candidateId": "cand-01JPREVAAAAAAAAAAAAAA1",
        "composedAssetId": "ca-01JPREVAAAAAAAAAAAAAA1",
        "channelId": "ig_feed_4x5",
        "occasion": "harbolnas_12_12",
        "goal": "promo",
        "brandId": brand_id,
        "approvedAt": "2026-09-01T00:00:00Z",
        "finalScore": 90.0,
        "description": {"captionId": "Sambal di dapur", "captionEn": "Sambal in a kitchen"},
        "files": {"working": ref.model_dump(mode="json")},
    }
    await repo.put_approved(ctx, {**common, "id": COMPOSED, "approvedRole": "composed"})
    await repo.put_approved(ctx, {**common, "id": BASE, "approvedRole": "base"})
    for asset_id, role in ((COMPOSED, "composed"), (BASE, "base")):
        search.entries[(TENANT_A, asset_id)] = {
            "kind": "approved_campaign",
            "approvedRole": role,
            "brandId": brand_id,
            "campaignId": common["campaignId"],
            "composedAssetId": common["composedAssetId"],
            "score": 0.9,
        }


class Composer:
    def __init__(self, cenv, repo) -> None:
        self.cenv, self.repo = cenv, repo

    async def compose(self, ctx, candidate, copy, brand, channels, post_fixes):
        run_id = next(r for (t, r) in self.cenv.env.runs.runs if t == ctx.tenant_id)
        self.repo.runs[(ctx.tenant_id, "ca-01JNEWCOMPOSEDAAAAAAAA1")] = {
            "id": "ca-01JNEWCOMPOSEDAAAAAAAA1",
            "type": "composed_asset",
            "tenantId": ctx.tenant_id,
            "runId": run_id,
            "candidateId": candidate.id if candidate else "",
            "channelId": channels[0],
            "status": "composed",
            "file": {"contentHash": "h"},
            "finalVerdictRef": "gv-final",
        }
        self.repo.runs[(ctx.tenant_id, "gv-final")] = {
            "id": "gv-final",
            "type": "guardian_verdict",
            "tenantId": ctx.tenant_id,
            "verdict": {"verdict": "pass", "score": 80, "findings": []},
        }
        return ComposeResult(composition="done", asset_ids=["ca-01JNEWCOMPOSEDAAAAAAAA1"])


async def test_style_memory_and_save_in_process():
    repo, search = MemCampaignLibraryRepository(), RecordingSearchIndex()
    cenv = await build_campaign_env(campaign_library_repo=repo, campaign_search=search)
    try:
        brand = await hooks.get("brand_knowledge").resolve(
            cenv.ctx(TENANT_A), cenv.products[TENANT_A]["sku"]
        )
        await _seed_approved(cenv, repo, search, brand.brand_id)
        run_id = await start_campaign(cenv)
        gate = await wait_gate(cenv, run_id)
        gate.submit(gate.candidate_ids[0], "u-alpha", [])
        run = await wait_terminal(cenv.env, TENANT_A, run_id, timeout=30)
        assert run["state"] == "succeeded", run
        events = run_events(cenv, run_id)
        for envelope in events:
            validate_event(envelope)
        selected = [e["data"] for e in events if e["type"] == "campaign.style_refs_selected"]
        assert selected and selected[0]["refs"][0] == {
            "assetId": BASE,
            "campaignId": "cr-01JPREVCAMPAIGNAAAAAAA1",
            "source": "memory",
            "rank": 1,
        }
        assert selected[0]["via"] == "in_process"
        assert run["campaign"]["styleRefs"][0]["assetId"] == BASE
        for cand in cenv.repo.of(TENANT_A, "campaign_candidate"):
            ids = {r["assetId"] for r in cand["references"]}
            assert COMPOSED not in ids  # composed images never reach an engine (SC-008)
        actions = [a["action"] for a in cenv.env.audit.entries]
        assert "campaign.style_refs_used" in actions
    finally:
        await cenv.env.services.runs.shutdown()


async def test_style_memory_off_uses_library_fallback_only():
    repo, search = MemCampaignLibraryRepository(), RecordingSearchIndex()
    cenv = await build_campaign_env(campaign_library_repo=repo, campaign_search=search)
    try:
        brand = await hooks.get("brand_knowledge").resolve(
            cenv.ctx(TENANT_A), cenv.products[TENANT_A]["sku"]
        )
        await _seed_approved(cenv, repo, search, brand.brand_id)
        run_id = await start_campaign(cenv, styleMemory=False)
        gate = await wait_gate(cenv, run_id)
        gate.submit(gate.candidate_ids[0], "u-alpha", [])
        run = await wait_terminal(cenv.env, TENANT_A, run_id, timeout=30)
        assert run["state"] == "succeeded", run
        assert not [s for s in run["campaign"].get("styleRefs") or [] if s["source"] == "memory"]
    finally:
        await cenv.env.services.runs.shutdown()


class _Wctx:
    def __init__(self) -> None:
        self.events: list = []

    async def yield_output(self, event) -> None:
        self.events.append(event)


async def test_save_step_saves_every_composed_asset_before_approval():
    """FR-023: the save step calls `save_asset` (fallback in process here) per composed asset."""
    from types import SimpleNamespace

    from app.campaign.executors.save import save_final_assets

    repo, search = MemCampaignLibraryRepository(), RecordingSearchIndex()
    cenv = await build_campaign_env(campaign_library_repo=repo, campaign_search=search)
    try:
        ctx = cenv.ctx(TENANT_A)
        run_id = "r-01JSAVESTEPAAAAAAAAAAA1"
        cenv.env.runs.runs[(TENANT_A, run_id)] = {"id": run_id}
        await Composer(cenv, repo).compose(ctx, None, None, None, ["ig_feed_4x5"], [])
        repo.runs[(TENANT_A, run_id)] = {
            "id": run_id,
            "type": "run",
            "tenantId": TENANT_A,
            "kind": "campaign",
            "input": {"goal": "promo"},
        }
        repo.runs[(TENANT_A, "ca-01JNEWCOMPOSEDAAAAAAAA1")]["runId"] = run_id
        state = SimpleNamespace(
            deps=cenv.deps,
            ctx=ctx,
            run_id=run_id,
            compose=ComposeResult(composition="done", asset_ids=["ca-01JNEWCOMPOSEDAAAAAAAA1"]),
            final_asset_ids=[],
        )
        wctx = _Wctx()
        await save_final_assets(state, wctx)
        assert len(state.final_asset_ids) == 1
        doc = repo.assets[(TENANT_A, state.final_asset_ids[0])]
        assert doc["savedVia"] == "in_process" and doc["approvalState"] == "pending_approval"
        params = wctx.events[-1].data["params"]
        assert params["phase"] == "save.mcp" and params["saved"] == 1
    finally:
        await cenv.env.services.runs.shutdown()
