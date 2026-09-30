"""T063: engine attribution (served engine for runs, serving engine for images, switches as
fallbacks), throttling, safety discards, missing estimate excluded, per-entry fx."""

from __future__ import annotations

import pytest

from app.health.reducers.cost import FxTable, cost
from tests.conftest import TENANT_A
from tests.health.env import PERIOD, validate


async def test_engine_rows(henv):
    env, _ = henv
    async with env.client_for(TENANT_A) as client:
        res = await client.get("/api/v1/brand-health/engines", params=PERIOD)
    assert res.status_code == 200
    body = res.json()
    validate("EngineBreakdown", body)
    rows = {r["engineId"]: r for r in body["items"]}
    gpt, flux = rows["gpt-image-2"], rows["flux-2-pro"]
    assert (gpt["runs"], gpt["images"], gpt["safetyDiscards"]) == (3, 3, 1)
    assert gpt["firstPass"] == pytest.approx(0.6667) and gpt["slopMean"] == 74.75
    assert (gpt["renderP50Ms"], gpt["renderP95Ms"]) == (25000, 30000)
    assert gpt["costPerImageUsd"] == pytest.approx(0.066667) and gpt["costPerImageIdr"] == 1193
    assert gpt["costPerRunUsd"] == pytest.approx(0.125)
    assert (flux["runs"], flux["images"], flux["fallbacks"], flux["throttled"]) == (0, 0, 1, 1)
    assert flux["costPerImageUsd"] is None and flux["preview"] is False


def _run(run_id: str, estimate: float | None) -> dict:
    image = {"servedEngine": "gpt-image-2"}
    if estimate is not None:
        image["estimate"] = {"usd": estimate}
    return {"id": run_id, "kind": "campaign", "state": "succeeded", "image": image}


def test_missing_estimate_excluded_and_per_entry_fx():
    fx = FxTable("new", 18000.0, {"new": 18000.0, "old": 16000.0})
    runs = [_run("r-1", 0.1), _run("r-2", None)]
    usage = [
        {"runId": "r-1", "type": "image_usage", "costUsd": 0.1, "priceTableVersion": "old"},
        {"runId": "r-2", "type": "image_usage", "costUsd": 0.2, "priceTableVersion": "new"},
        {"runId": "r-2", "type": "text_usage", "usd": 0.1},
    ]
    got = cost(runs, usage, 2, fx, 20)
    assert got.estimate.comparedRuns == 1 and got.estimate.excludedRuns == 1
    assert got.estimate.meanDiffPct == 0.0
    assert got.totalIdr == round(0.1 * 16000 + 0.3 * 18000)
    assert (got.fxMin, got.fxMax) == (16000.0, 18000.0)
