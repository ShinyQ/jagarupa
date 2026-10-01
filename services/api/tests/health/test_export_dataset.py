"""T085: the export dataset carries the same values as the snapshot for the same query and
writes one `health.exported` audit entry without values."""

from __future__ import annotations

from tests.conftest import TENANT_A
from tests.health.env import PERIOD, validate


async def test_export_matches_snapshot(henv):
    env, _ = henv
    async with env.client_for(TENANT_A) as client:
        snap = (await client.get("/api/v1/brand-health", params=PERIOD)).json()
        res = await client.get("/api/v1/brand-health/export", params={**PERIOD, "format": "xlsx"})
        missing = await client.get("/api/v1/brand-health/export", params=PERIOD)
    assert res.status_code == 200, res.text
    assert missing.status_code == 422
    body = res.json()
    validate("ExportDataset", body)
    assert body["scope"] == "tenant" and body["fileBaseName"].startswith("kesehatan-brand-")
    sheets = {s["sheetName"]: s for s in body["sheets"]}
    assert list(sheets) == ["summary", "trends", "engines", "rules", "cost"]
    summary = {r["metricId"]: r for r in sheets["summary"]["rows"]}
    for metric in snap["summary"]:
        assert summary[metric["metricId"]]["value"] == metric["value"]
    assert sheets["trends"]["rows"] == [
        {h["key"]: p[h["key"]] for h in sheets["trends"]["headers"]} for p in snap["series"]
    ]
    cost = {r["item"]: r["value"] for r in sheets["cost"]["rows"]}
    assert cost["totalIdr"] == snap["cost"]["totalIdr"]
    assert cost["credits.available"] == snap["credits"]["available"]
    assert all(
        h["labelKey"].startswith("health.export.columns.") for h in sheets["cost"]["headers"]
    )
    assert "tenantId" not in res.text and "SECRET" not in res.text
    entries = [e for e in env.audit.entries if e["action"] == "health.exported"]
    assert len(entries) == 1
    entry = entries[0]
    assert entry["tenantId"] == TENANT_A and entry["target"] == "tenant"
    assert entry["after"] == {
        "format": "xlsx",
        "scope": "tenant",
        "query": {**PERIOD, "brandId": None, "channelId": None, "engineId": None},
    }
