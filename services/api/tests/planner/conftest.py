"""Planner fixtures: the 006 campaign env (tenants A and B with a confirmed brand kit and a ready
product) plus the in-process planner repository double and a movable clock. The dispatcher task
is not started; tests call `tick()` directly."""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest

from app.planner import ports
from app.planner.facade import Planner
from tests.campaign.conftest import CampaignEnv, build_campaign_env
from tests.conftest import TENANT_A, TENANT_B
from tests.planner.doubles import MemPlannerRepository


class FakeClock:
    def __init__(self, now: datetime) -> None:
        self.value = now

    def __call__(self) -> datetime:
        return self.value

    def advance(self, **delta: Any) -> None:
        self.value += timedelta(**delta)

    def set_local(self, day: date, hour: int = 10) -> None:
        # Asia/Jakarta is UTC+7 (no DST).
        self.value = datetime(day.year, day.month, day.day, hour, tzinfo=UTC) - timedelta(hours=7)


def next_month(today: date, n: int = 1) -> str:
    index = today.year * 12 + today.month - 1 + n
    return f"{index // 12:04d}-{index % 12 + 1:02d}"


@dataclass
class PlannerEnv:
    cenv: CampaignEnv
    repo: MemPlannerRepository
    clock: FakeClock

    @property
    def planner(self) -> Planner:
        planner = self.cenv.env.services.planner
        assert planner is not None
        return planner

    def client(self, tenant_id: str = TENANT_A):
        return self.cenv.client(tenant_id)

    def ctx(self, tenant_id: str = TENANT_A):
        return self.cenv.ctx(tenant_id)

    def today(self) -> date:
        return (self.clock.value + timedelta(hours=7)).date()

    def payday(self, months_ahead: int = 1) -> str:
        return f"payday:{next_month(self.today(), months_ahead)}-25"

    async def brand_id(self, tenant_id: str = TENANT_A) -> str:
        from app.campaign import options

        brand = await options.brand_or_none(self.ctx(tenant_id))
        assert brand is not None
        return brand.brand_id

    async def create(
        self, tenant_id: str = TENANT_A, *, occurrences: list[str] | None = None, **extra: Any
    ) -> dict[str, Any]:
        body = {
            "brandId": await self.brand_id(tenant_id),
            "period": {"startMonth": next_month(self.today()), "months": 1},
            "occurrenceIds": occurrences or [self.payday()],
            "productSkuClusterIds": [self.cenv.products[tenant_id]["sku"]],
            "channels": ["ig_feed_4x5"],
            **extra,
        }
        async with self.client(tenant_id) as client:
            res = await client.post("/api/v1/planner/plans", json=body)
        assert res.status_code == 201, res.text
        return res.json()

    async def confirm(self, plan: dict[str, Any], tenant_id: str = TENANT_A) -> dict[str, Any]:
        async with self.client(tenant_id) as client:
            est = await client.post(f"/api/v1/planner/plans/{plan['planId']}/estimate")
            assert est.status_code == 200, est.text
            res = await client.post(
                f"/api/v1/planner/plans/{plan['planId']}/confirm",
                json={"estimateKey": est.json()["estimateKey"]},
                headers={"If-Match": plan["etag"]},
            )
        assert res.status_code == 200, res.text
        return res.json()

    def doc(self, tenant_id: str, plan_id: str) -> dict[str, Any]:
        return self.repo.plans[(tenant_id, plan_id)][0]


async def build_planner_env() -> PlannerEnv:
    ports.reset()
    repo = MemPlannerRepository()
    cenv = await build_campaign_env(planner_repo=repo)
    now = datetime.now(UTC).replace(microsecond=0)
    clock = FakeClock(now)
    planner = cenv.env.services.planner
    assert planner is not None
    planner.core.clock = clock
    return PlannerEnv(cenv=cenv, repo=repo, clock=clock)


@pytest.fixture
async def penv() -> AsyncIterator[PlannerEnv]:
    env = await build_planner_env()
    yield env
    await env.planner.stop()
    await env.cenv.env.services.runs.shutdown()
    ports.reset()


__all__ = ["TENANT_A", "TENANT_B", "FakeClock", "PlannerEnv", "build_planner_env", "next_month"]
