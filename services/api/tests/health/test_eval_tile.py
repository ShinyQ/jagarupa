"""T053: eval tile (valid, partial badge, invalid skipped, newer minor accepted, major 2 skipped,
failed never shown, empty) and no report link or tenant id for tenant callers."""

from __future__ import annotations

import copy
import json
from pathlib import Path

from app.health.eval_tile import eval_tile
from tests.conftest import TENANT_A
from tests.health.env import validate

EXAMPLE = (
    Path(__file__).resolve().parents[4] / "contracts/health/examples/eval-summary.example.json"
)
TARGETS = {
    "firstPass": 0.5,
    "final": 0.9,
    "avgLoopsMax": 1.8,
    "rubricMin": 80,
    "mustRefuse": 1.0,
    "safetyMax": 0,
    "kappaMin": 0.6,
    "rawAgreementMin": 0.8,
    "abWinMin": 0.6,
    "latencyP50MaxMs": 60000,
}


def summary(run: str, completed: str, dataset: str = "v1", **changes) -> dict:
    doc = copy.deepcopy(json.loads(EXAMPLE.read_text()))
    doc.update(id=f"ev-{run}", evalRunId=run, completedAt=completed, datasetVersion=dataset)
    doc.update(changes)
    return doc


def test_latest_valid_with_history():
    docs = [
        summary("run-000001", "2026-09-01T00:00:00Z"),
        summary("run-000002", "2026-09-10T00:00:00Z", "v2", schemaVersion="1.3", extra=1),
        summary("run-000003", "2026-09-20T00:00:00Z", status="failed"),
        summary("run-000004", "2026-09-21T00:00:00Z", schemaVersion="2.0"),
        summary("run-000005", "2026-09-22T00:00:00Z", metrics={"briefs": "x"}),
    ]
    tile = eval_tile(docs, TARGETS, operator=False)
    assert tile.latest is not None and tile.latest["evalRunId"] == "run-000002"
    assert tile.latest["reportUrl"] is None and "tenantId" not in tile.latest
    assert tile.latestPartial is False
    assert [h.datasetVersion for h in tile.history] == ["v1", "v2"]


def test_partial_badge_and_operator_link():
    docs = [
        summary(
            "run-000009",
            "2026-09-10T00:00:00Z",
            status="partial",
            reportUrl="https://ai.azure.com/report/1",
        )
    ]
    tenant = eval_tile(docs, TARGETS, operator=False)
    ops = eval_tile(docs, TARGETS, operator=True)
    assert tenant.latestPartial is True and tenant.latest["reportUrl"] is None
    assert ops.latest["reportUrl"] == "https://ai.azure.com/report/1"


def test_minor_1_1_summary_is_shown():
    """016 writes minor 1.1 (optional additions); the 1.0 reader shows it next to 1.0 docs."""
    doc = json.loads(EXAMPLE.with_name("eval-summary.v1.1.example.json").read_text())
    docs = [summary("run-000001", "2026-09-01T00:00:00Z"), doc]
    tile = eval_tile(docs, TARGETS, operator=False)
    assert tile.latest is not None and tile.latest["schemaVersion"] == "1.1"
    assert tile.latest["reportUrl"] is None and "tenantId" not in tile.latest
    assert len(tile.history) == 2


def test_empty():
    tile = eval_tile([], TARGETS, operator=False)
    assert tile.latest is None and tile.history == [] and tile.targets.kappaMin == 0.6


async def test_eval_endpoint(henv):
    env, sources = henv
    async with env.client_for(TENANT_A) as client:
        empty = await client.get("/api/v1/brand-health/eval")
    assert empty.status_code == 200 and empty.json()["latest"] is None
    validate("EvalTile", empty.json())
    env.services.health.cache._by_ttl.clear()
    sources.containers["tenants"].add(
        summary("run-000010", "2026-09-10T00:00:00Z", reportUrl="https://ai.azure.com/r")
    )
    async with env.client_for(TENANT_A) as client:
        res = await client.get("/api/v1/brand-health/eval")
    body = res.json()
    validate("EvalTile", body)
    assert body["latest"]["evalRunId"] == "run-000010"
    assert body["latest"]["reportUrl"] is None and "tenantId" not in res.text
    assert body["targets"]["final"] == 0.9
