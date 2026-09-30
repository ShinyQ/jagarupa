"""T065 (FR-009, FR-037, SC-003, SC-006): compose the demo tenant's latest campaign candidate on
`dev` without any image generation. Manual dispatch only: needs `az login`, services/api/.env from
azd and JR_LIVE_TESTS=1 (skipped otherwise). Uses an existing succeeded campaign run of
`t-umkm-busari` (run `tests/live/test_campaign_live.py` first); no new image call is made."""

from __future__ import annotations

import time

import pytest

from app.campaign import hooks
from app.campaign.hooks.base import ComposeRun
from app.campaign.models import CampaignBrief, Candidate, CopyPack
from app.core.config import DEMO_TENANT_ID, DEMO_USER_ID, get_settings
from app.services import Services
from app.tenancy.context import TenantContext

pytestmark = pytest.mark.live
CHANNELS = ["ig_feed_4x5", "wa_status_9x16", "shopee_main", "gofood_menu"]


async def test_compose_existing_candidate_on_dev():
    services = Services.from_cosmos(get_settings())
    assert services.composer is not None, "composer not wired on dev"
    try:
        tenant = await services.tenants.system_get_tenant(DEMO_TENANT_ID)
        membership = await services.tenants.system_get_membership(DEMO_TENANT_ID, DEMO_USER_ID)
        ctx = TenantContext.for_member(
            tenant, DEMO_USER_ID, list(membership.roles), True, "live-composer"
        )
        runs = [
            r
            for r in await services.run_repo.list(ctx, limit=50)
            if r.kind == "campaign" and r.state == "succeeded"
        ]
        assert runs, "run tests/live/test_campaign_live.py first"
        run = runs[0]
        repo = services.campaign_repo
        result = (await repo.list_run_docs(ctx, run.id, "campaign_result"))[0]
        cand = next(
            c
            for c in await repo.list_run_docs(ctx, run.id, "campaign_candidate")
            if c["id"] == result["candidateId"]
        )
        copy = (await repo.list_run_docs(ctx, run.id, "campaign_copy"))[0]
        brief = CampaignBrief.model_validate({**run.input, "channels": CHANNELS})
        brand = await hooks.get("brand_knowledge").resolve(ctx, brief.productSkuClusterId)
        durations = []
        for _ in range(3):
            started = time.monotonic()
            out = await hooks.get("composer").compose(
                ctx,
                Candidate.model_validate(cand),
                CopyPack.model_validate(copy),
                brand,
                CHANNELS,
                [],
                run=ComposeRun(
                    run_id=run.id, brief=brief, product={"skuClusterId": brief.productSkuClusterId}
                ),
            )
            durations.append(time.monotonic() - started)
        assert out.composition == "done"
        docs = await services.composer.repo.run_assets(ctx, run.id)
        composed = [d for d in docs if d["status"] != "missing"]
        assert composed and all("safety" in d for d in composed), "Content Safety result missing"
        assert max(durations) < 20, durations  # SC-006 (8 channels budget, 4 here)
        mode_a = next(d for d in docs if d["channelId"] == "shopee_main")
        assert mode_a["lineage"]["rawGenerationIds"] == []
    finally:
        await services.close()
