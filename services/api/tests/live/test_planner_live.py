"""T052 (US3, SC-003): one plan item on `dev`. Manual dispatch only: needs `az login`,
services/api/.env from azd and JR_LIVE_TESTS=1 (skipped otherwise). Quota-safe: exactly one
campaign run (N = 1). Creates a 1-item plan for the demo tenant, confirms it, uses "Buat
sekarang" and one dispatcher tick, then waits for the item run to end and cancels the plan."""

from __future__ import annotations

import asyncio
from datetime import date

import pytest

from app.core.config import DEMO_TENANT_ID, DEMO_USER_ID, get_settings
from app.planner.models import PlanCreate
from app.services import Services
from app.tenancy.context import TenantContext

pytestmark = pytest.mark.live


def _next_month(today: date) -> str:
    index = today.year * 12 + today.month
    return f"{index // 12:04d}-{index % 12 + 1:02d}"


async def test_one_plan_item_live():
    services = Services.from_cosmos(get_settings())
    planner = services.planner
    assert planner is not None and services.campaign is not None
    try:
        tenant = await services.tenants.system_get_tenant(DEMO_TENANT_ID)
        membership = await services.tenants.system_get_membership(DEMO_TENANT_ID, DEMO_USER_ID)
        assert tenant is not None and membership is not None
        ctx = TenantContext.for_member(
            tenant, DEMO_USER_ID, list(membership.roles), True, "live-planner"
        )
        options = await services.campaign.options(ctx)
        product = next(p for p in options["products"] if p["cutoutReady"])
        from app.campaign.options import brand_or_none

        brand = await brand_or_none(ctx)
        assert brand is not None
        month = _next_month(planner.core.today("Asia/Jakarta"))
        plan = await planner.plans.create(
            ctx,
            PlanCreate(
                brandId=brand.brand_id,
                name="Live test gajian",
                period={"startMonth": month, "months": 1},
                occurrenceIds=[f"payday:{month}-25"],
                productSkuClusterIds=[product["skuClusterId"]],
                channels=["ig_feed_4x5"],
            ),
        )
        estimate = await planner.plans.estimate(ctx, plan["planId"])
        plan = await planner.plans.confirm(
            ctx, plan["planId"], plan["etag"], estimate["estimateKey"]
        )
        item_id = plan["items"][0]["itemId"]
        plan = await planner.plans.start_now(ctx, plan["planId"], item_id, plan["etag"])
        assert await planner.dispatcher.tick() == 1
        loop = asyncio.get_running_loop()
        deadline = loop.time() + 900
        while loop.time() < deadline:
            plan = await planner.plans.get(ctx, plan["planId"])
            item = plan["items"][0]
            if item["state"] in ("ready", "needs_attention", "cancelled"):
                break
            await asyncio.sleep(5)
        run = await services.runs.get(ctx, item["latestRunId"])
        assert run.campaign["plan"]["planId"] == plan["planId"]
        assert item["state"] in ("ready", "needs_attention")
        if plan["state"] == "active":
            await planner.plans.cancel(ctx, plan["planId"], plan["etag"])
    finally:
        await services.close()
