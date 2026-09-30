"""Idempotently seed the demo draft plan "Promo 11.11 dan 12.12" (feature 014, T071, research
R15) for `t-umkm-busari`: 2 items (harbolnas 11.11 and 12.12 of the next season) for the first
demo product with a ready cutout. Draft only: no estimate confirmation, no run, no credits.

Usage: `uv run python -m scripts.seed_demo_plan`
"""

from __future__ import annotations

import asyncio
import sys
from datetime import date

from app.campaign import options as campaign_options
from app.core.config import DEMO_TENANT_ID, DEMO_USER_ID, get_settings
from app.core.errors import JrError
from app.planner.models import PlanCreate
from app.services import Services
from app.tenancy.context import TenantContext

PLAN_NAME = "Promo 11.11 dan 12.12"


def season(today: date) -> int:
    """Year of the next 11.11 whose latest start (9 November) is still ahead."""
    return today.year if (today.month, today.day) < (11, 9) else today.year + 1


async def seed_plan(services: Services, today: date | None = None) -> str:
    planner = services.planner
    if planner is None or services.campaign is None:
        return "skip: planner or campaign engine not configured"
    tenant = await services.tenants.system_get_tenant(DEMO_TENANT_ID)
    membership = await services.tenants.system_get_membership(DEMO_TENANT_ID, DEMO_USER_ID)
    if tenant is None or membership is None:
        return "skip: demo tenant missing (run scripts.seed_demo_tenants)"
    ctx = TenantContext.for_member(tenant, DEMO_USER_ID, list(membership.roles), True, "seed-plan")
    for doc, _ in await planner.core.repo.list_plans(ctx):
        if doc.get("name") == PLAN_NAME and doc.get("state") in ("draft", "active"):
            return f"already present: {doc['id']}"
    options = await services.campaign.options(ctx)
    product = next((p for p in options["products"] if p["cutoutReady"]), None)
    if not options["brandReady"] or product is None:
        return "skip: demo brand kit or ready product missing (seed library and brand first)"
    resolved = await campaign_options.brand_or_none(ctx)
    if resolved is None:
        return "skip: demo brand kit missing"
    year = season(today or planner.core.today("Asia/Jakarta"))
    body = PlanCreate(
        brandId=resolved.brand_id,
        name=PLAN_NAME,
        period={"startMonth": f"{year}-11", "months": 2},
        occurrenceIds=[f"harbolnas_11_11:{year}-11-11", f"harbolnas_12_12:{year}-12-12"],
        productSkuClusterIds=[product["skuClusterId"]],
        channels=["ig_feed_4x5"],
    )
    try:
        plan = await planner.plans.create(ctx, body)
    except JrError as exc:
        return f"skip: {exc.code}"
    return f"created: {plan['planId']} ({len(plan['items'])} items)"


async def main() -> int:
    services = Services.from_cosmos(get_settings())
    try:
        print(f"{DEMO_TENANT_ID}: {await seed_plan(services)}")
    finally:
        await services.close()
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
