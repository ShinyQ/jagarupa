"""T075, T072, T073 (FR-067, FR-068): pinned replays (limit 5, invalid sources, pinned blob
markers, unpin) and the `campaign_replay` run kind (same event type sequence, schema-valid events,
0 credits, no agent or image call, timing compressed to at most 90 s, pick and chips refused)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, FormatChecker

from app.campaign import replay
from app.runs.kinds.base import ExecutionContext
from app.runs.kinds.campaign_replay import CampaignReplayKind
from tests.campaign.conftest import TENANT_A
from tests.campaign.test_campaign_api import seed_campaign_run
from tests.conftest import parse_sse, wait_terminal
from tests.doubles import ScriptedAdapter

REPO = Path(__file__).resolve().parents[4]
SCHEMA = json.loads((REPO / "contracts" / "events" / "run-event.v1.schema.json").read_text())


@pytest.fixture(scope="module")
def validator() -> Draft202012Validator:
    return Draft202012Validator(SCHEMA, format_checker=FormatChecker())


async def pin(client, run_id: str, **extra):
    return await client.post("/api/v1/campaigns/replays", json={"runId": run_id, **extra})


async def test_pin_list_unpin(campaign_env):
    seeded = await seed_campaign_run(campaign_env)
    async with campaign_env.client() as client:
        res = await pin(client, seeded["runId"], label="Harbolnas sambal")
        assert res.status_code == 201, res.text
        body = res.json()
        assert set(body) == {"replayId", "sourceRunId", "label", "pinnedAt", "durationS"}
        assert body["sourceRunId"] == seeded["runId"] and body["label"] == "Harbolnas sambal"
        # 10 recorded events 30 s apart after the start: 270 s compressed to 90 s.
        assert body["durationS"] == 90
        assert len(campaign_env.storage.pinned) == 4
        listed = (await client.get("/api/v1/campaigns/replays")).json()
        assert listed == {"items": [body], "limit": 5}
        dup = await pin(client, seeded["runId"])
        assert dup.status_code == 409 and dup.json()["error"]["code"] == "REPLAY_SOURCE_INVALID"
        res = await client.delete(f"/api/v1/campaigns/replays/{body['replayId']}")
        assert res.status_code == 204
        assert campaign_env.storage.pinned == set()
        assert (await client.get("/api/v1/campaigns/replays")).json()["items"] == []
        res = await client.delete(f"/api/v1/campaigns/replays/{body['replayId']}")
        assert res.status_code == 404
    actions = [a["action"] for a in campaign_env.env.audit.entries]
    assert "campaign.replay_pinned" in actions and "campaign.replay_unpinned" in actions


async def test_pin_limit_and_invalid_sources(campaign_env):
    async with campaign_env.client() as client:
        for _ in range(5):
            seeded = await seed_campaign_run(campaign_env, candidates=1)
            assert (await pin(client, seeded["runId"])).status_code == 201
        sixth = await seed_campaign_run(campaign_env, candidates=1)
        res = await pin(client, sixth["runId"])
        assert res.status_code == 409
        assert res.json()["error"] == {
            "code": "REPLAY_PIN_LIMIT",
            "message": res.json()["error"]["message"],
            "details": {"limit": 5},
        }
    campaign_env.repo.docs = {
        k: v for k, v in campaign_env.repo.docs.items() if v.get("type") != "campaign_replay"
    }
    running = await seed_campaign_run(campaign_env, state="running", candidates=1)
    expired = await seed_campaign_run(campaign_env, candidates=1, with_events=False)
    async with campaign_env.client() as client:
        res = await pin(client, running["runId"])
        assert res.status_code == 409
        assert res.json()["error"]["details"] == {"state": "running"}
        res = await pin(client, expired["runId"])
        assert res.json()["error"]["details"] == {"state": "events_expired"}
        res = await pin(client, "r-01JAGARUPARUN0000NOPE")
        assert res.status_code == 404


async def test_replay_run_reemits_sequence(campaign_env, validator):
    seeded = await seed_campaign_run(campaign_env)
    source_types = [
        e["type"]
        for e in await campaign_env.env.services.events.replay(seeded["runId"], 0)
        if e["type"] not in replay.LIFECYCLE_EVENTS
    ]
    async with campaign_env.client() as client:
        replay_id = (await pin(client, seeded["runId"])).json()["replayId"]
        res = await client.post(
            "/api/v1/runs", json={"kind": "campaign_replay", "input": {"replayId": replay_id}}
        )
        assert res.status_code == 202, res.text
        assert res.json()["estimatedCredits"] == 0
        run_id = res.json()["runId"]
        doc = await wait_terminal(campaign_env.env, TENANT_A, run_id)
        assert doc["state"] == "succeeded"
        assert doc["campaign"]["replay"] == {"replayId": replay_id, "sourceRunId": seeded["runId"]}
        stream = await client.get(f"/api/v1/runs/{run_id}/events")
        events = parse_sse(stream.text)
        for event in events:
            assert not list(validator.iter_errors(event)), event
        assert events[0]["type"] == "run.accepted"
        assert events[0]["data"]["kind"] == "campaign_replay"
        middle = [e["type"] for e in events if e["type"] not in replay.LIFECYCLE_EVENTS]
        assert middle == source_types
        terminal = events[-1]
        assert terminal["type"] == "run.succeeded" and terminal["data"]["result"]["replay"] is True
        assert terminal["data"]["result"]["resultId"] == seeded["result"]["resultId"]
        assert terminal["data"]["credits"]["actual"] == 0

        detail = (await client.get(f"/api/v1/runs/{run_id}/campaign")).json()
        assert detail["kind"] == "campaign_replay" and detail["replayOf"] == seeded["runId"]
        assert [c["candidateId"] for c in detail["candidates"]] == seeded["candidates"]
        assert detail["result"]["replay"] is True and detail["pick"]["state"] == "none"
        link = await client.get(f"/api/v1/runs/{run_id}/candidates/{seeded['candidates'][0]}/link")
        assert link.status_code == 200

        cand = seeded["candidates"][0]
        res = await client.post(f"/api/v1/runs/{run_id}/pick", json={"candidateId": cand})
        assert res.status_code == 409
        assert res.json()["error"]["code"] == "REPLAY_ACTION_UNAVAILABLE"
        res = await client.post(
            f"/api/v1/runs/{run_id}/chips",
            json={"chips": [{"candidateId": cand, "chip": "ini_bagus"}]},
        )
        assert res.json()["error"]["code"] == "REPLAY_ACTION_UNAVAILABLE"
        res = await pin(client, run_id)
        assert res.status_code == 409 and res.json()["error"]["code"] == "REPLAY_SOURCE_INVALID"
    entries = [e for e in campaign_env.env.ledger.entries[TENANT_A] if e.get("runId") == run_id]
    assert all(e["amount"] == 0 for e in entries)
    assert campaign_env.agents.calls == [] and ScriptedAdapter.calls == []


async def test_replay_timing_compressed_to_90_seconds(campaign_env):
    seeded = await seed_campaign_run(campaign_env, spacing_s=60.0)
    ctx = campaign_env.ctx()
    head = await replay.pin(campaign_env.deps, ctx, seeded["runId"])
    sleeps: list[float] = []
    emitted: list[str] = []

    async def sleep(seconds: float) -> None:
        sleeps.append(seconds)

    async def emit(event_type, data):
        emitted.append(event_type)
        return {}

    kind = CampaignReplayKind(campaign_env.deps)
    data = kind.validate_input({"replayId": head["replayId"]})
    result = await kind.execute(
        ExecutionContext(
            ctx=ctx,
            run_id="r-01JAGARUPARUN0000TEST",
            emit=emit,
            cancelled=lambda: False,
            sleep=sleep,
        ),
        data,
    )
    assert 89.0 <= sum(sleeps) <= 90.0 + 1e-6
    assert result.actual_credits == 0 and result.result["replay"] is True
    assert "run.succeeded" not in emitted and emitted[0] == "run.progress"


async def test_replay_of_unknown_or_foreign_replay(campaign_env):
    seeded = await seed_campaign_run(campaign_env)
    async with campaign_env.client() as client:
        replay_id = (await pin(client, seeded["runId"])).json()["replayId"]
    async with campaign_env.client("t-umkm-bravo") as client:
        res = await client.post(
            "/api/v1/runs", json={"kind": "campaign_replay", "input": {"replayId": replay_id}}
        )
        assert res.status_code == 404
