"""T041 (FR-008 to FR-041, SC-001): one UMKM campaign run against `dev`. Manual dispatch only:
needs `az login`, services/api/.env from azd and JR_LIVE_TESTS=1 (skipped otherwise). Quota-safe:
exactly one campaign run (at most N drafts + 1 final + cap refines, no loop forced). The demo
tenant `t-umkm-busari` must have a confirmed brand kit and a product with a ready cutout
(`scripts.seed_demo_library`, `scripts.seed_demo_brand`)."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, FormatChecker

from app.core.config import DEMO_TENANT_ID, DEMO_USER_ID, get_settings
from app.services import Services
from app.tenancy.context import TenantContext

pytestmark = pytest.mark.live

REPO = Path(__file__).resolve().parents[4]
SCHEMA_PATH = REPO / "contracts" / "events" / "run-event.v1.schema.json"
ALLOWED_ROLES = {"product_cutout", "style", "store", "prop", "previous_candidate"}


async def _wait_and_pick(services: Services, ctx: TenantContext, run_id: str, timeout: float):
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    picked = False
    while loop.time() < deadline:
        run = await services.runs.get(ctx, run_id)
        if run.terminal:
            return run
        gate = services.campaign_deps.pick_gates.get(ctx.tenant_id, run_id)
        if gate is not None and gate.awaiting and not picked:
            await services.campaign.pick(ctx, run_id, gate.candidate_ids[0], [])
            picked = True
        await asyncio.sleep(2)
    raise AssertionError(f"{run_id} did not finish")


async def test_one_umkm_campaign_run():
    services = Services.from_cosmos(get_settings())
    assert services.campaign is not None, "campaign engine not configured on dev"
    try:
        tenant = await services.tenants.system_get_tenant(DEMO_TENANT_ID)
        assert tenant is not None
        membership = await services.tenants.system_get_membership(DEMO_TENANT_ID, DEMO_USER_ID)
        ctx = TenantContext.for_member(
            tenant, DEMO_USER_ID, list(membership.roles), True, "live-campaign"
        )
        options = await services.campaign.options(ctx)
        assert options["brandReady"], "demo tenant needs a confirmed brand kit"
        product = next(p for p in options["products"] if p["cutoutReady"])
        brief = {
            "schemaVersion": 1,
            "productSkuClusterId": product["skuClusterId"],
            "goal": "promo",
            "occasion": "payday",
            "promo": {"type": "price_cut", "normalPriceIdr": 25000, "promoPriceIdr": 20000},
            "channels": ["ig_feed_4x5"],
            "facts": ["pedas level 5", "isi 250 gram"],
            "languages": ["id"],
        }
        accepted = await services.runs.start(ctx, "campaign", brief)
        run = await _wait_and_pick(services, ctx, accepted.runId, timeout=900)
        assert run.state == "succeeded", run.outcome

        detail = await services.campaign.detail(ctx, run.id)
        assert detail["result"] and detail["result"]["replay"] is False
        candidates = await services.campaign_deps.repo.list_run_docs(
            ctx, run.id, "campaign_candidate"
        )
        assert candidates
        for cand in candidates:
            if cand.get("status") != "blocked":
                assert cand.get("composite"), cand["id"]
            for ref in cand.get("references") or []:
                assert ref["role"] in ALLOWED_ROLES  # the logo is never a reference

        validator = Draft202012Validator(
            json.loads(SCHEMA_PATH.read_text(encoding="utf-8")), format_checker=FormatChecker()
        )
        events = await services.events.replay(run.id, 0)
        for event in events:
            assert not list(validator.iter_errors(event)), event["type"]
        entries = [
            e
            for e in await services.ledger_repo.list_entries(ctx, limit=50, run_id=run.id)
            if e.get("runId") == run.id
        ]
        kinds = sorted(e["entryType"] for e in entries)
        assert kinds.count("reserve") == 1
        assert kinds.count("settle") + kinds.count("refund") == 1
    finally:
        await services.close()
