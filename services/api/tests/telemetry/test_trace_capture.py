"""T054 (016 FR-044): admission records the run's trace id and `jr.run.execute` continues it."""

from __future__ import annotations

from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from app.core import telemetry as core_telemetry
from tests.conftest import TENANT_A, wait_terminal

SELF_TEST = {"kind": "self_test", "input": {"durationSeconds": 5, "intervalSeconds": 1}}


async def test_run_trace_id_recorded_and_continued(env, monkeypatch):
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    monkeypatch.setattr(core_telemetry, "_tracer", provider.get_tracer("test"))

    async with env.client_for() as client:
        res = await client.post("/api/v1/runs", json=SELF_TEST)
        assert res.status_code == 202, res.text
        run = await wait_terminal(env, TENANT_A, res.json()["runId"])

    spans = {s.name: s for s in exporter.get_finished_spans()}
    admit, execute = spans["jr.run.admit"], spans["jr.run.execute"]
    trace_id = format(admit.context.trace_id, "032x")
    assert run["traceId"] == trace_id
    assert format(execute.context.trace_id, "032x") == trace_id
    assert execute.attributes["jagarupa.run"] == run["id"]
    assert execute.attributes["jagarupa.outcome"] == "ok"


async def test_trace_id_absent_without_recording_tracer(env):
    async with env.client_for() as client:
        run_id = (await client.post("/api/v1/runs", json=SELF_TEST)).json()["runId"]
        run = await wait_terminal(env, TENANT_A, run_id)
    assert run.get("traceId") is None
