"""016 T034, T043, T069: cron matching, the post-deploy must-refuse trigger, pause and resume, and
the operator routes (start, list, results, human labels, SSE replay)."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from app.eval.scheduler import Cron
from tests.conftest import USER_B, parse_sse
from tests.eval.test_runner import SHA, eval_env, finish

OPS = {"X-JR-Platform-Ops": "1"}


def test_cron_subset():
    weekly = Cron.parse("0 2 * * 1")
    wib = ZoneInfo("Asia/Jakarta")
    assert weekly.matches(datetime(2026, 10, 5, 2, 0, tzinfo=wib))
    assert not weekly.matches(datetime(2026, 10, 6, 2, 0, tzinfo=wib))
    assert weekly.next_after(datetime(2026, 9, 30, 19, 0, tzinfo=wib)) == datetime(
        2026, 10, 5, 2, 0, tzinfo=wib
    )
    stepped = Cron.parse("*/15 8-10 1,15 * 7")
    assert stepped.matches(datetime(2026, 10, 1, 9, 45))  # day of month 1
    assert stepped.matches(datetime(2026, 10, 4, 8, 0))  # Sunday (7)
    assert not stepped.matches(datetime(2026, 10, 2, 9, 45))


async def test_post_deploy_trigger_then_pause_and_operator_routes():
    cenv, _, _ = await eval_env(platform_ops_allowlist=USER_B)
    services = cenv.env.services
    scheduler = services.eval_scheduler
    try:
        now = datetime.now(UTC)
        scheduler._started_at = now - timedelta(seconds=90)
        assert "post_deploy" in await scheduler.tick(now)
        run_id = await services.eval.active_eval_run_id()
        await finish(services.eval, run_id)
        assert (await services.eval.repo.get_gate(SHA))["result"] == "passed"
        assert "post_deploy" not in await scheduler.tick(now + timedelta(minutes=1))

        async with cenv.env.client_for(None, USER_B, extra=OPS) as client:
            paused = await client.put("/api/v1/ops/eval/schedule", json={"paused": True})
            assert paused.status_code == 200 and paused.json()["nextAt"] is None
            overview = (await client.get("/api/v1/ops/eval/overview")).json()
            assert overview["schedule"]["paused"] and overview["activeEvalRunId"] is None
            assert overview["datasets"][0] == {
                "datasetVersion": "v1",
                "briefs": 20,
                "mustRefuse": 5,
                "released": False,
                "runnable": True,
            }
            started = await client.post("/api/v1/ops/eval/runs", json={"suite": "must_refuse"})
            assert started.status_code == 202, started.text
            eval_run_id = started.json()["evalRunId"]
            await asyncio.wait_for(services.eval._task, timeout=30)
            rows = (await client.get("/api/v1/ops/eval/runs?suite=must_refuse")).json()["items"]
            assert rows[0]["evalRunId"] == eval_run_id and rows[0]["gate"] == "passed"
            view = (await client.get(f"/api/v1/ops/eval/runs/{eval_run_id}")).json()
            assert view["run"]["state"] == "complete" and view["summary"] is None
            items = (await client.get(f"/api/v1/ops/eval/runs/{eval_run_id}/results")).json()
            result_id = items["items"][0]["result"]["id"]
            label = f"/api/v1/ops/eval/results/{result_id}/labels"
            assert (await client.post(label, json={"pass": True})).status_code == 201
            again = await client.post(label, json={"pass": False})
            assert again.json()["error"]["code"] == "EVAL_LABEL_DUPLICATE"
            cancel = await client.post(f"/api/v1/ops/eval/runs/{eval_run_id}/cancel")
            assert cancel.json()["error"]["code"] == "EVAL_RUN_NOT_ACTIVE"
            stream = await client.get(
                f"/api/v1/ops/eval/runs/{eval_run_id}/events", headers={"Last-Event-ID": "2"}
            )
            events = parse_sse(stream.text)
            assert events[0]["seq"] == 3 and events[-1]["state"] == "complete"
            assert events[-1]["type"] == "eval.state"
        actions = [e["action"] for e in cenv.env.audit.entries if e["tenantId"] == "_platform"]
        assert "eval.schedule_paused" in actions
    finally:
        await services.runs.shutdown()
