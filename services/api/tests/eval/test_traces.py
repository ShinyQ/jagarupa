"""016 T055: operator trace view. The run is resolved server-side across tenants, spans come from
Log Analytics by operation id (in-test double), only registry attributes with sensitivity id,
enum or metric survive, at most 500 spans, `TRACE_EXPIRED` past 30 days, `RUN_NOT_FOUND`, and
every view is audited as `trace.viewed` in `_platform`."""

from __future__ import annotations

import json
from datetime import timedelta
from typing import Any

import pytest

from app.core.ids import iso, utcnow
from app.eval.traces import MAX_SPANS, TraceService, safe_attributes, trace_query
from tests.conftest import TENANT_A, USER_A, USER_B, build_env, make_settings

OPS = {"X-JR-Platform-Ops": "1"}
TRACE = "0af7651916cd43dd8448eb211c80319c"
RUN_ID = "r-01J9ZQ3K4M5N6P7Q8R9S0T1V2W"


class Locator:
    def __init__(self, runs: dict[str, dict[str, Any]]) -> None:
        self.runs = runs
        self.calls: list[str] = []

    async def find(self, run_id: str) -> dict[str, Any] | None:
        self.calls.append(run_id)
        return self.runs.get(run_id)


class Logs:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self.rows = rows
        self.queries: list[tuple[str, str, str]] = []

    async def query(self, workspace_id: str, kql: str, timespan: str) -> list[dict[str, Any]]:
        self.queries.append((workspace_id, kql, timespan))
        return self.rows


def row(i: int, **props: Any) -> dict[str, Any]:
    return {
        "TimeGenerated": f"2026-10-01T00:00:{i % 60:02d}.{i:06d}Z",
        "Id": f"span{i:04d}",
        "ParentId": TRACE if i == 0 else "span0000",
        "Name": "jr.run.execute" if i == 0 else f"jr.campaign.step.{i}",
        "DurationMs": 12.7,
        "Success": "True",
        "AppRoleName": "jr-api" if i else "jr-web",
        "Properties": json.dumps(props),
    }


async def trace_env(rows: list[dict[str, Any]], created: str | None = None):
    env = await build_env(
        make_settings(platform_ops_allowlist=USER_B, log_analytics_workspace_id="ws-1234")
    )
    locator = Locator(
        {
            RUN_ID: {
                "id": RUN_ID,
                "tenantId": TENANT_A,
                "traceId": TRACE,
                "createdAt": created or iso(),
            }
        }
    )
    logs = Logs(rows)
    env.services._jr_traces = TraceService(env.services, locator, logs)
    return env, locator, logs


def test_only_safe_registry_attributes_survive():
    attrs = safe_attributes(
        {
            "jagarupa.tenant": TENANT_A,
            "jagarupa.loop": "2",
            "jagarupa.cost_usd": "0.042",
            "jagarupa.rule_ids": '["HAL-01","UUPK-01"]',
            "jagarupa.tenant_id": TENANT_A,  # deprecated alias
            "jagarupa.prompt": "Foto promosi sambal",  # not in the registry
            "http.url": "https://x.test/?sig=abc",
            "user.email": "sari@example.com",
        }
    )
    assert attrs == {
        "jagarupa.tenant": TENANT_A,
        "jagarupa.loop": 2,
        "jagarupa.cost_usd": 0.042,
        "jagarupa.rule_ids": ["HAL-01", "UUPK-01"],
    }
    assert safe_attributes("not json") == {}
    with pytest.raises(Exception):  # noqa: B017 - trace ids are hex only (no KQL injection)
        trace_query("x' | union *")


async def test_operator_gets_spans_in_time_order_with_audit():
    rows = [row(2, **{"jagarupa.step": "brief"}), row(0), row(1, **{"jagarupa.verdict": "pass"})]
    env, locator, logs = await trace_env(rows)
    try:
        async with env.client_for(None, USER_B, extra=OPS) as ops:
            res = await ops.get(f"/api/v1/ops/traces/{RUN_ID}")
        assert res.status_code == 200, res.text
        body = res.json()
        assert body["traceId"] == TRACE and body["truncated"] is False
        assert [s["spanId"] for s in body["spans"]] == ["span0000", "span0001", "span0002"]
        root = body["spans"][0]
        assert root["parentId"] is None and root["role"] == "jr-web"
        assert body["spans"][1]["attributes"] == {"jagarupa.verdict": "pass"}
        assert body["spans"][1]["durationMs"] == 12 and body["spans"][1]["success"] is True
        assert locator.calls == [RUN_ID]
        workspace, kql, timespan = logs.queries[0]
        assert workspace == "ws-1234" and TRACE in kql and timespan == "P30D"
        viewed = [e for e in env.audit.entries if e["action"] == "trace.viewed"]
        assert len(viewed) == 1 and viewed[0]["tenantId"] == "_platform"
        assert not [e for e in env.audit.entries if e["tenantId"] == TENANT_A]
    finally:
        await env.services.runs.shutdown()


async def test_span_cap_expired_and_unknown_runs():
    env, _, _ = await trace_env([row(i) for i in range(MAX_SPANS + 20)])
    try:
        async with env.client_for(None, USER_B, extra=OPS) as ops:
            body = (await ops.get(f"/api/v1/ops/traces/{RUN_ID}")).json()
            assert len(body["spans"]) == MAX_SPANS and body["truncated"] is True
            missing = await ops.get("/api/v1/ops/traces/r-00000000000000000000000000")
            assert missing.status_code == 404
            assert missing.json()["error"]["code"] == "RUN_NOT_FOUND"
    finally:
        await env.services.runs.shutdown()
    old = iso(utcnow() - timedelta(days=31))
    env, _, logs = await trace_env([row(0)], created=old)
    try:
        async with env.client_for(None, USER_B, extra=OPS) as ops:
            res = await ops.get(f"/api/v1/ops/traces/{RUN_ID}")
        assert res.status_code == 410 and res.json()["error"]["code"] == "TRACE_EXPIRED"
        assert logs.queries == []
    finally:
        await env.services.runs.shutdown()


async def test_sellers_cannot_view_traces():
    env, locator, _ = await trace_env([row(0)])
    try:
        async with env.client_for(TENANT_A, USER_A, extra=OPS) as seller:
            res = await seller.get(f"/api/v1/ops/traces/{RUN_ID}")
        assert res.status_code == 403 and res.json()["error"]["code"] == "EVAL_FORBIDDEN"
        assert locator.calls == []
    finally:
        await env.services.runs.shutdown()
