"""T062 (FR-064): one probe per enabled engine against dev. Manual only: needs `az login`,
services/api/.env from azd, JR_LIVE_TESTS=1 and JR_LIVE_IMAGES=1 (so the merge-time live suite
never spends image quota). Operators set IMAGE_MODELS_ALLOWED_UMKM=* on dev before running."""

from __future__ import annotations

import asyncio
import os

import pytest

from app.core.config import DEMO_TENANT_ID, get_settings
from app.services import Services
from app.tenancy.context import TenantContext

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(os.environ.get("JR_LIVE_IMAGES") != "1", reason="set JR_LIVE_IMAGES=1"),
]


async def _wait(services: Services, ctx: TenantContext, run_id: str, timeout: float = 240):
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while loop.time() < deadline:
        run = await services.runs.get(ctx, run_id)
        if run.terminal:
            return run
        await asyncio.sleep(2)
    raise AssertionError(f"{run_id} did not finish")


async def test_one_probe_per_enabled_engine():
    services = Services.from_cosmos(get_settings())
    assert services.images is not None
    try:
        await services.tenancy.ensure_demo_tenant()
        tenant = await services.tenants.system_get_tenant(DEMO_TENANT_ID)
        engines = [e for e in services.catalog.offering() if services.catalog.selectable(e)]
        tenant.settings.image_engines_allowed = engines
        ctx = TenantContext.system_for(tenant)
        for engine in engines:
            accepted = await services.runs.start(
                ctx,
                "image_probe",
                {"engineId": engine, "sceneId": "meja-kayu-pagi", "ratio": "1:1"},
            )
            run = await _wait(services, ctx, accepted.runId)
            assert run.state == "succeeded", (engine, run.outcome)
            gens = await services.images.list_generations(ctx, run.id)
            assert gens and gens[-1]["status"] == "succeeded"
            caps = services.catalog.capabilities(gens[-1]["engineId"])
            if caps.safety_required:
                assert gens[-1]["safetyAction"] in ("pass", "needs_review")
            usage = await services.images.usage.list_for_run(ctx, run.id)
            assert usage, engine
            types = [e["type"] for e in await services.events.replay(run.id, 0)]
            assert "image.generated" in types
    finally:
        await services.close()
