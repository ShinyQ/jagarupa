"""T075: operator responses are aggregates only (no brief text, prompts, image refs, finding
text, asset links or member ids) and validate against the operator shapes."""

from __future__ import annotations

import json

from tests.conftest import TENANT_A, TENANT_B
from tests.health.env import OPS_USER, PERIOD, validate

FORBIDDEN = (
    "SECRET",
    "brief",
    "prompt",
    "evidenceRef",
    "candRef",
    "composedAssetId",
    "ca-A1",
    "r-A1",
    "gv-",
    "aar-",
    "u-alpha",
    "u-bravo",
    "membership",
)


def ops_client(env):
    return env.client_for(None, OPS_USER, extra={"X-JR-Platform-Ops": "1"})


async def test_overview_and_tenants_are_aggregates(henv):
    env, _ = henv
    async with ops_client(env) as client:
        overview = await client.get("/api/v1/ops/brand-health", params=PERIOD)
        tenants = await client.get(
            "/api/v1/ops/brand-health/tenants", params={**PERIOD, "sort": "runs"}
        )
        export = await client.get(
            "/api/v1/ops/brand-health/export", params={**PERIOD, "format": "csv"}
        )
    assert overview.status_code == 200, overview.text
    validate("OperatorHealthSnapshot", overview.json())
    validate("OperatorTenantPage", tenants.json())
    validate("ExportDataset", export.json())
    for res in (overview, tenants, export):
        text = json.dumps(res.json())
        for word in FORBIDDEN:
            assert word not in text, (res.url, word)
    body = overview.json()
    assert body["tenantsIncluded"] == 2
    runs = next(m for m in body["platform"] if m["metricId"] == "runs")
    assert runs["value"] == 6  # 5 campaign runs of A and 1 of B
    engines = {e["engineId"]: e for e in body["engines"]}
    assert engines["flux-2-pro"]["requests"] == 2 and engines["flux-2-pro"]["fallbacks"] == 1
    assert engines["gpt-image-2"]["peakRpm"] == 2 and engines["gpt-image-2"]["limitRpm"] == 1000
    assert body["budget"]["name"] == "budget-jr-dev" and body["budget"]["monthlyUsd"] == 150
    assert body["budget"]["thresholdState"] == "ok"
    assert body["eval"]["latest"] is None
    rows = {r["tenantId"]: r for r in tenants.json()["items"]}
    assert set(rows) == {TENANT_A, TENANT_B}
    assert rows[TENANT_A]["runs"] == 5 and rows[TENANT_A]["creditsUsedMtd"] == 11
    assert rows[TENANT_A]["quotaUsedPct"] == round(11 / 20, 4)
    assert rows[TENANT_B]["plan"] == "demo" and rows[TENANT_B]["safetyEvents"] == 1
    assert [r["tenantId"] for r in tenants.json()["items"]][0] == TENANT_A
    plan = await _plan_filter(env)
    assert [r["tenantId"] for r in plan] == [TENANT_B]
    viewed = [e for e in env.audit.entries if e["action"] == "health.ops_viewed"]
    assert {e["after"]["section"] for e in viewed} == {"overview", "tenants"}
    assert all(e["tenantId"] == "_platform" for e in viewed)
    exported = [e for e in env.audit.entries if e["action"] == "health.exported"]
    assert exported[0]["tenantId"] == "_platform" and exported[0]["after"]["scope"] == "platform"


async def _plan_filter(env):
    async with ops_client(env) as client:
        res = await client.get(
            "/api/v1/ops/brand-health/tenants", params={**PERIOD, "plan": "demo"}
        )
    return res.json()["items"]


async def test_engine_filter_applies_to_previous_period(henv):
    """Review fix: the previous period is sliced with the same engine filter as the current one."""
    env, _ = henv
    async with ops_client(env) as client:
        unfiltered = await client.get("/api/v1/ops/brand-health", params=PERIOD)
        filtered = await client.get(
            "/api/v1/ops/brand-health", params={**PERIOD, "engineId": "mai-image-2.6-flash"}
        )
    assert filtered.status_code == 200, filtered.text

    def runs(body):
        return next(m for m in body["platform"] if m["metricId"] == "runs")

    assert runs(unfiltered.json())["previous"]
    assert runs(filtered.json())["value"] in (0, None)
    assert runs(filtered.json())["previous"] in (0, None)


async def test_eval_tenant_is_excluded(henv):
    """016 T020: `excludedTenantIds` (t-jr-eval) never reaches platform totals, the tenant table,
    engine quota rows or the export; only the budget counts its spend."""
    env, sources = henv
    eval_tenant = env.services.health.config.metrics.excluded_tenant_ids
    assert eval_tenant == frozenset({"t-jr-eval"})
    async with ops_client(env) as client:
        before = (await client.get("/api/v1/ops/brand-health", params=PERIOD)).json()

    # The eval tenant gets a full copy of tenant A's records (runs, generations, usage, audit).
    for name, container in sources.containers.items():
        for doc in [d for d in container.docs if d.get("tenantId") == TENANT_A]:
            clone = json.loads(json.dumps(doc).replace(TENANT_A, "t-jr-eval"))
            if name == "tenants" and clone.get("type") == "tenant":
                clone["displayName"] = "JagaRupa eval"
            container.add(clone)
    env.services.health.cache._by_ttl.clear()

    async with ops_client(env) as client:
        overview = await client.get("/api/v1/ops/brand-health", params=PERIOD)
        tenants = await client.get("/api/v1/ops/brand-health/tenants", params=PERIOD)
        export = await client.get(
            "/api/v1/ops/brand-health/export", params={**PERIOD, "format": "csv"}
        )
    after = overview.json()
    validate("OperatorHealthSnapshot", after)
    assert after["tenantsIncluded"] == before["tenantsIncluded"] == 2
    assert after["platform"] == before["platform"]
    assert after["engines"] == before["engines"]
    assert {r["tenantId"] for r in tenants.json()["items"]} == {TENANT_A, TENANT_B}
    assert tenants.json()["total"] == 2
    tenant_rows = [r for s in export.json()["sheets"] for r in s["rows"] if "tenantId" in r]
    assert {r["tenantId"] for r in tenant_rows} == {TENANT_A, TENANT_B}
    assert "JagaRupa eval" not in export.text and "t-jr-eval" not in overview.text
    # The budget mirrors budget-jr-{env}, which also pays for eval runs.
    assert after["budget"]["mtdUsd"] > before["budget"]["mtdUsd"]
