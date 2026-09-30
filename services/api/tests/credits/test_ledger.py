"""SC-008, FR-048, FR-049: ledger invariants under concurrency, one reserve plus one settle or
refund per run, reconciliation, refunds on block, cancel and restart."""

from __future__ import annotations

import asyncio

import pytest

from app.core.errors import JrError
from tests.conftest import TENANT_A, wait_terminal


def reconcile(entries: list[dict]) -> int:
    total = {k: 0 for k in ("grant", "adjust", "settle", "reserve", "refund")}
    closed = 0
    per_run: dict[str, int] = {}
    for e in entries:
        total[e["entryType"]] += e["amount"]
        if e["entryType"] == "reserve":
            per_run[e["runId"]] = e["amount"]
    for e in entries:
        if e["entryType"] in ("settle", "refund") and e["runId"] in per_run:
            closed += per_run[e["runId"]]
    open_reserves = total["reserve"] - closed
    return total["grant"] + total["adjust"] - total["settle"] - open_reserves


async def test_twenty_concurrent_reservations_never_go_negative(env):
    ctx = env.ctx(TENANT_A)
    results = await asyncio.gather(
        *[env.services.ledger.reserve(ctx, f"r-01CONC{i:012d}", 3) for i in range(20)],
        return_exceptions=True,
    )
    ok = [r for r in results if isinstance(r, str)]
    refused = [r for r in results if isinstance(r, JrError)]
    assert len(ok) == 6 and len(refused) == 14
    assert all(r.code == "INSUFFICIENT_CREDITS" for r in refused)
    balance = await env.services.ledger.summary(ctx)
    assert balance["available"] == 2 and balance["reserved"] == 18
    assert balance["available"] >= 0


async def test_twenty_concurrent_admissions_reconcile(env):
    env.services.platform.plans["free"].max_queued_runs = 50
    env.services.platform.plans["free"].max_active_runs = 5
    env.services.queue.global_concurrency = 5
    async with env.client_for() as client:
        responses = await asyncio.gather(
            *[
                client.post(
                    "/api/v1/runs", json={"kind": "self_test", "input": {"durationSeconds": 5}}
                )
                for _ in range(25)
            ]
        )
        accepted = [r.json()["runId"] for r in responses if r.status_code == 202]
        refused = [r for r in responses if r.status_code == 402]
        assert len(accepted) == 20 and len(refused) == 5
        for run_id in accepted:
            await wait_terminal(env, TENANT_A, run_id)
    entries = env.ledger.entries[TENANT_A]
    for run_id in accepted:
        kinds = sorted(e["entryType"] for e in entries if e["runId"] == run_id)
        assert kinds in (["reserve", "settle"], ["refund", "reserve"])
    summary = await env.services.ledger.summary(env.ctx(TENANT_A))
    assert summary["available"] == reconcile(entries) == 0
    assert summary["reserved"] == 0


@pytest.mark.parametrize("reason", ["g1_blocked", "cancelled", "system_restart"])
async def test_refund_returns_full_reservation(env, reason):
    ctx = env.ctx(TENANT_A)
    await env.services.ledger.reserve(ctx, "r-01REFUND00000000", 4)
    settlement = await env.services.ledger.refund(ctx, "r-01REFUND00000000", 4, reason)
    assert settlement.as_payload() == {"reserved": 4, "actual": 0, "refunded": 4}
    summary = await env.services.ledger.summary(ctx)
    assert summary["available"] == 20 and summary["reserved"] == 0
    assert reconcile(env.ledger.entries[TENANT_A]) == 20


async def test_settle_releases_the_difference(env):
    ctx = env.ctx(TENANT_A)
    await env.services.ledger.reserve(ctx, "r-01SETTLE00000000", 4)
    settlement = await env.services.ledger.settle(ctx, "r-01SETTLE00000000", 4, 1)
    assert settlement.as_payload() == {"reserved": 4, "actual": 1, "refunded": 3}
    summary = await env.services.ledger.summary(ctx)
    assert summary["available"] == 19 and summary["reserved"] == 0
    assert reconcile(env.ledger.entries[TENANT_A]) == 19
