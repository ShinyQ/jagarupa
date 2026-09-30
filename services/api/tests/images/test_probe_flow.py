"""US1, US2, US4 through the api with in-process doubles: admission records the engine and
estimate, the probe renders through the full path, and fallback is consented and sticky."""

from __future__ import annotations

import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

from app.images.providers.base import ProviderError
from tests.conftest import TENANT_A
from tests.doubles import FakeContentSafety, ScriptedAdapter
from tests.images.probe_helpers import events_of, run_probe, start_probe

REPO = Path(__file__).resolve().parents[4]
EVENTS = json.loads((REPO / "contracts/events/run-event.v1.schema.json").read_text())
GENERATION = json.loads((REPO / "contracts/images/image-generation.v1.schema.json").read_text())


def _envelope(doc: dict) -> dict:
    return {k: doc[k] for k in ("v", "runId", "seq", "type", "ts", "data")} | {
        "id": str(doc["seq"])
    }


async def test_probe_records_engine_and_renders(env):
    async with env.client_for() as client:
        run_id, run = await run_probe(env, client, engine="gpt-image-2.5-flare", ratio="9:16")
    assert run["state"] == "succeeded", run
    image = run["image"]
    assert image["requestedEngine"] == image["servedEngine"] == "gpt-image-2.5-flare"
    assert image["estimate"]["credits"] == run["credits"]["reserved"] == 1
    assert image["actual"]["operations"] == 1
    gens = list(env.services.images.generations.docs.values())
    assert len(gens) == 1
    gen = gens[0]
    assert not list(
        Draft202012Validator(GENERATION, format_checker=FormatChecker()).iter_errors(gen)
    )
    assert gen["requested"] == {"width": 1088, "height": 1920} and gen["stage"] == "probe"
    blobs = env.services.images.blobs.blobs
    assert ("raw-generations", gen["working"]["blob"]) in blobs
    assert gen["working"]["blob"].startswith(f"{TENANT_A}/runs/{run_id}/")
    usage = env.services.images.usage.entries
    assert len(usage) == 1 and usage[0]["tenantId"] == TENANT_A
    validator = Draft202012Validator(EVENTS, format_checker=FormatChecker())
    types = []
    for doc in events_of(env, run_id):
        assert not list(validator.iter_errors(_envelope(doc))), doc["type"]
        types.append(doc["type"])
    assert "image.generated" in types and "run.progress" in types
    prompt = ScriptedAdapter.calls[0][1].prompt
    assert "no text" in prompt


async def test_flux_probe_analyzed_by_content_safety(env):
    async with env.client_for() as client:
        _, run = await run_probe(env, client, engine="flux-2-pro")
    assert run["state"] == "succeeded"
    gen = next(iter(env.services.images.generations.docs.values()))
    assert gen["safety"]["source"] == "content_safety" and gen["safety"]["action"] == "pass"


async def test_second_block_ends_run_blocked_with_refund(env):
    env.services.images.safety.client = FakeContentSafety(severity=4)
    async with env.client_for() as client:
        run_id, run = await run_probe(env, client, engine="flux-2-pro")
    assert run["state"] == "blocked" and run["credits"]["actual"] == 0
    blocked = [e for e in events_of(env, run_id) if e["type"] == "guardrail.blocked"]
    assert blocked[0]["data"] == {
        "stage": "G4",
        "reasonCode": "image_output_blocked",
        "category": "Violence",
    }
    docs = list(env.services.images.generations.docs.values())
    assert len(docs) == 2 and all(d["status"] == "discarded" and not d["working"] for d in docs)
    assert not env.services.images.blobs.blobs
    assert sum(a["action"] == "image.safety_discarded" for a in env.audit.entries) == 2


async def test_disallowed_engine_refused_without_reservation(env):
    before = await env.services.ledger.summary(env.ctx(TENANT_A))
    async with env.client_for() as client:
        res = await start_probe(env, client, engine="mai-image-2.6-flash")
        assert res.status_code == 422
        assert res.json()["error"]["details"]["reason"] == "preview_disabled"
        res = await start_probe(env, client, scene="bukan-scene")
        assert res.json()["error"]["code"] == "PROBE_SCENE_UNKNOWN"
    after = await env.services.ledger.summary(env.ctx(TENANT_A))
    assert before["available"] == after["available"]
    assert not [k for k in env.runs.runs if k[0] == TENANT_A]


async def test_fallback_switches_once_with_consent(env):
    ScriptedAdapter.scripts = {"gpt-image-2": [ProviderError("unavailable")]}
    async with env.client_for() as client:
        run_id, run = await run_probe(env, client, engine="gpt-image-2", allowFallback=True)
    assert run["state"] == "succeeded", run
    image = run["image"]
    assert image["servedEngine"] == "gpt-image-2.5-flare"
    assert image["fallbackFrom"] == "gpt-image-2" and len(image["switches"]) == 1
    switched = [e for e in events_of(env, run_id) if e["type"] == "image.engine_switched"]
    assert switched[0]["data"]["reason"] == "unavailable"
    gen = next(
        d for d in env.services.images.generations.docs.values() if d["status"] == "succeeded"
    )
    assert gen["engineId"] == "gpt-image-2.5-flare" and gen["fallbackFrom"] == "gpt-image-2"


async def test_no_fallback_without_consent(env):
    ScriptedAdapter.scripts = {"gpt-image-2": [ProviderError("unavailable")]}
    async with env.client_for() as client:
        _, run = await run_probe(env, client, engine="gpt-image-2", allowFallback=False)
    assert run["state"] == "failed" and run["outcome"]["code"] == "IMAGE_ENGINE_ERROR"
    assert run["credits"]["actual"] == 0
    assert all(c[0] == "gpt-image-2" for c in ScriptedAdapter.calls)


async def test_throttle_retries_then_succeeds(env):
    env.services.images.gates.jitter = lambda: 0.0
    ScriptedAdapter.scripts = {"gpt-image-2": [ProviderError("throttled", retry_after=0.0), "ok"]}
    async with env.client_for() as client:
        _, run = await run_probe(env, client, engine="gpt-image-2")
    assert run["state"] == "succeeded" and run["image"]["servedEngine"] == "gpt-image-2"
    assert len(ScriptedAdapter.calls) == 2


async def test_streaming_partials_forwarded_then_deleted(env):
    ScriptedAdapter.scripts = {"gpt-image-2": ["partial"]}
    async with env.client_for() as client:
        run_id, run = await run_probe(env, client, engine="gpt-image-2")
    assert run["state"] == "succeeded"
    partial = [e for e in events_of(env, run_id) if e["type"] == "image.partial"]
    assert partial and partial[0]["data"]["ref"].startswith("raw-generations/runs/")
    assert not [k for k in env.services.images.blobs.blobs if "/partials/" in k[1]]
    assert ScriptedAdapter.calls[0][1].partial_images == 2


async def test_unexpected_adapter_error_never_leaves_pending_record(env):
    ScriptedAdapter.scripts = {"gpt-image-2": [RuntimeError("stream broke")]}
    async with env.client_for() as client:
        _, run = await run_probe(env, client, engine="gpt-image-2", allowFallback=False)
    assert run["state"] == "failed" and run["outcome"]["code"] == "IMAGE_ENGINE_ERROR"
    docs = list(env.services.images.generations.docs.values())
    assert len(docs) == 2 and all(d["status"] == "failed" for d in docs)
