"""Run lifecycle: admission, resumable SSE, cancel, restart recovery, G1 fail closed (US3)."""

from __future__ import annotations

import asyncio

from app.core.ids import iso
from app.guardrails.input_gate import GateDecision
from app.runs.models import Run, RunCredits
from app.runs.recovery import recover_interrupted_runs
from tests.conftest import TENANT_A, build_env, parse_sse, wait_terminal

SELF_TEST = {"kind": "self_test", "input": {"durationSeconds": 5, "intervalSeconds": 1}}


async def test_admission_returns_202_and_run_completes(env):
    async with env.client_for() as client:
        res = await client.post("/api/v1/runs", json=SELF_TEST)
        assert res.status_code == 202, res.text
        body = res.json()
        assert body["state"] == "queued" and body["estimatedCredits"] == 1
        run_id = body["runId"]
        await wait_terminal(env, TENANT_A, run_id)

        stream = await client.get(f"/api/v1/runs/{run_id}/events")
        assert stream.status_code == 200
        events = parse_sse(stream.text)
        seqs = [e["seq"] for e in events]
        assert seqs == list(range(1, len(events) + 1))
        types = [e["type"] for e in events]
        assert types[0] == "run.accepted" and types[1] == "run.started"
        assert types.count("run.progress") == 5
        assert types[-1] == "run.succeeded"
        assert events[-1]["data"]["credits"] == {"reserved": 1, "actual": 1, "refunded": 0}

        status = (await client.get(f"/api/v1/runs/{run_id}")).json()
        assert status["state"] == "succeeded" and status["lastSeq"] == len(events)
        listed = (await client.get("/api/v1/runs")).json()["items"]
        assert [r["runId"] for r in listed] == [run_id]


async def test_resume_with_last_event_id_returns_only_later_events(env):
    async with env.client_for() as client:
        run_id = (await client.post("/api/v1/runs", json=SELF_TEST)).json()["runId"]
        await wait_terminal(env, TENANT_A, run_id)
        full = parse_sse((await client.get(f"/api/v1/runs/{run_id}/events")).text)
        resumed = parse_sse(
            (await client.get(f"/api/v1/runs/{run_id}/events", headers={"Last-Event-ID": "3"})).text
        )
        assert [e["seq"] for e in resumed] == [e["seq"] for e in full if e["seq"] > 3]
        garbage = parse_sse(
            (
                await client.get(f"/api/v1/runs/{run_id}/events", headers={"Last-Event-ID": "abc"})
            ).text
        )
        assert len(garbage) == len(full)


async def test_live_stream_closes_at_max_seconds_and_resumes_without_gaps():
    env = await build_env()

    async def scaled_sleep(seconds: float) -> None:
        await asyncio.sleep(seconds / 50)

    env.services.runs.sleep = scaled_sleep
    try:
        async with env.client_for() as client:
            run_id = (
                await client.post(
                    "/api/v1/runs",
                    json={
                        "kind": "self_test",
                        "input": {"durationSeconds": 30, "intervalSeconds": 1},
                    },
                )
            ).json()["runId"]
            received: list[dict] = []
            last = None
            closures = 0
            while not received or received[-1]["type"] != "run.succeeded":
                headers = {"Last-Event-ID": str(last)} if last else {}
                env.services.settings.run_stream_max_seconds = 0.05
                res = await client.get(f"/api/v1/runs/{run_id}/events", headers=headers)
                chunk = parse_sse(res.text)
                received.extend(chunk)
                if chunk:
                    last = chunk[-1]["seq"]
                closures += 1
                assert closures < 500
            seqs = [e["seq"] for e in received]
            assert seqs == list(range(1, len(seqs) + 1)), "gap or duplicate across reconnects"
            assert closures >= 3
    finally:
        await env.services.runs.shutdown()


async def test_cancel_queued_run_refunds_and_emits_cancelled(env):
    env.services.runs.sleep = asyncio.sleep
    async with env.client_for() as client:
        first = (
            await client.post(
                "/api/v1/runs",
                json={
                    "kind": "self_test",
                    "input": {"durationSeconds": 900, "intervalSeconds": 30},
                },
            )
        ).json()["runId"]
        second = (await client.post("/api/v1/runs", json=SELF_TEST)).json()["runId"]
        await asyncio.sleep(0.05)
        res = await client.post(f"/api/v1/runs/{second}/cancel")
        assert res.status_code == 202
        doc = await wait_terminal(env, TENANT_A, second)
        assert doc["state"] == "cancelled"
        events = [e for e in env.events.events[second].values()]
        types = [e["type"] for e in sorted(events, key=lambda e: e["seq"])]
        assert "status.waiting_quota" in types
        assert types[-1] == "run.cancelled"
        again = await client.post(f"/api/v1/runs/{second}/cancel")
        assert again.status_code == 409
        assert again.json()["error"]["code"] == "RUN_NOT_CANCELLABLE"
        await client.post(f"/api/v1/runs/{first}/cancel")
        doc = await wait_terminal(env, TENANT_A, first)
        assert doc["state"] == "cancelled"
        credits = (await client.get("/api/v1/credits")).json()
        assert credits["available"] == 20 and credits["reserved"] == 0


async def test_restart_recovery_fails_and_refunds_interrupted_runs(env):
    ctx = env.ctx(TENANT_A)
    await env.services.ledger.reserve(ctx, "r-01INTERRUPTED0000", 1)
    await env.runs.create(
        ctx,
        Run(
            id="r-01INTERRUPTED0000",
            tenantId=TENANT_A,
            kind="self_test",
            input={},
            requestedBy="u-alpha",
            state="running",
            credits=RunCredits(estimated=1, reserved=1),
            createdAt=iso(),
        ),
    )
    recovered = await recover_interrupted_runs(env.services.runs, env.services.tenants)
    assert recovered == 1
    doc = env.runs.runs[(TENANT_A, "r-01INTERRUPTED0000")]
    assert doc["state"] == "failed" and doc["outcome"]["code"] == "SYSTEM_RESTART"
    last = env.events.events["r-01INTERRUPTED0000"]
    assert last[max(last)]["type"] == "run.failed"
    assert (await env.services.ledger.summary(ctx))["available"] == 20


class _BrokenGate:
    version = "g1-broken"

    async def check(self, data):
        raise RuntimeError("down")


class _BlockingGate:
    version = "g1-test"

    async def check(self, data):
        return GateDecision(allow=False, reason_code="G1-TEST-BLOCK", gate_version=self.version)


async def test_g1_errors_fail_closed_and_blocks_create_no_run():
    for gate, code, status in (
        (_BrokenGate(), "G1_UNAVAILABLE", 503),
        (_BlockingGate(), "INPUT_BLOCKED", 422),
    ):
        env = await build_env(gate=gate)
        async with env.client_for() as client:
            res = await client.post("/api/v1/runs", json=SELF_TEST)
            assert res.status_code == status
            assert res.json()["error"]["code"] == code
            assert env.runs.runs == {}
            assert (await client.get("/api/v1/credits")).json()["available"] == 20
        if code == "INPUT_BLOCKED":
            assert any(e["action"] == "g1.blocked" for e in env.audit.entries)


async def test_insufficient_credits_refused_with_details(env):
    ctx = env.ctx(TENANT_A)
    await env.services.ledger.reserve(ctx, "r-01DRAIN000000000", 20)
    async with env.client_for() as client:
        res = await client.post("/api/v1/runs", json=SELF_TEST)
        assert res.status_code == 402
        assert res.json()["error"]["details"] == {"available": 0, "required": 1}
    assert env.runs.runs == {}


async def test_expired_history_returns_410(env):
    async with env.client_for() as client:
        run_id = (await client.post("/api/v1/runs", json=SELF_TEST)).json()["runId"]
        await wait_terminal(env, TENANT_A, run_id)
        env.events.expire(run_id)
        res = await client.get(f"/api/v1/runs/{run_id}/events")
        assert res.status_code == 410
        assert res.json()["error"]["code"] == "RUN_HISTORY_EXPIRED"
