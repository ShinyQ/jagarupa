"""Engine happy path without Azure (T018, T041 shape): brief > pick submitted > succeeded result
valid against campaign-result.v1, schema-valid events, composite records, no logo reference, one
reserve and one settle; plus the non-generative route (no engine, 0 image credits)."""

from __future__ import annotations

from app.campaign import hooks
from tests.campaign.conftest import (
    TENANT_A,
    run_events,
    start_campaign,
    validate_event,
    validate_result,
    wait_gate,
)
from tests.conftest import wait_terminal
from tests.doubles import ScriptedAdapter


def ledger_kinds(cenv, tenant_id: str, run_id: str) -> list[str]:
    entries = cenv.env.ledger.entries.get(tenant_id, [])
    return [e["entryType"] for e in entries if e.get("runId") == run_id]


async def test_happy_path_pick_to_result(campaign_env):
    cenv = campaign_env
    run_id = await start_campaign(cenv)
    gate = await wait_gate(cenv, run_id)
    assert len(gate.candidate_ids) == 4
    chosen = gate.candidate_ids[2]
    gate.submit(chosen, "u-alpha", [{"candidateId": chosen, "chip": "ini_bagus"}])
    run = await wait_terminal(cenv.env, TENANT_A, run_id, timeout=30)
    assert run["state"] == "succeeded", run

    events = run_events(cenv, run_id)
    for env in events:
        validate_event(env)
    types = [e["type"] for e in events]
    assert types[0] == "run.accepted" and types[-1] == "run.succeeded"
    assert types.count("candidate.ready") == 5  # 4 drafts + 1 final
    assert "pick.requested" in types and "pick.received" in types
    assert "copy.ready" in types and "guardian.verdict" in types
    assert "tenantId" not in str(events) and "t-umkm-alpha" not in str(events)

    result = events[-1]["data"]["result"]
    validate_result(result)
    assert result["pickedCandidateId"] == chosen
    assert result["autoPick"] is False
    assert result["outcome"] == "needs_review"  # default Guardian: not_evaluated, never a pass
    assert result["composition"] == "pending"
    # 010: nothing composed (default Composer), so no approval request.
    assert result["approval"] == "not_applicable"
    assert result["loopsUsed"] == 0 and result["loopCap"] == 2

    candidates = cenv.repo.of(TENANT_A, "campaign_candidate")
    assert len(candidates) == 5
    for cand in candidates:
        assert cand["composite"]["cutoutId"]
        assert cand["composite"]["placementSource"] in ("planned", "detected")
        assert cand["workingRef"].startswith(f"runs/{run_id}/candidates/")
        assert all(r["role"] != "logo" for r in cand["references"])
        assert cand["references"][0]["role"] == "product_cutout"
    statuses = sorted(c["status"] for c in candidates)
    assert statuses.count("discarded") == 3 and "picked" in statuses and "best" in statuses
    assert cenv.repo.of(TENANT_A, "campaign_result")[0]["approval"] == "not_applicable"
    assert cenv.repo.of(TENANT_A, "campaign_copy")
    snapshots = cenv.repo.of(TENANT_A, "campaign_brand_snapshot")
    assert snapshots
    # The product name is frozen on the snapshot so History keeps the title (017 polish).
    assert snapshots[0]["product"].get("name") == "Sambal Bawang"

    doc = cenv.env.runs.runs[(TENANT_A, run_id)]
    assert doc["campaign"]["pick"]["state"] == "received"
    assert doc["campaign"]["resultId"] == result["resultId"]
    assert doc["image"]["actual"]["operations"] == 5
    # Masked edits tell the engine to leave the product area alone and draw no second product.
    masked = [req for _, req in ScriptedAdapter.calls if req.mask is not None]
    assert len(masked) == 5
    assert all("masked product area is reserved" in req.prompt for req in masked)
    assert all("do not draw the product anywhere else" in req.prompt for req in masked)

    refs_step = [
        e["data"]
        for e in events
        if e["type"] == "agent.step"
        and e["data"]["agent"] == "references"
        and e["data"]["status"] == "completed"
    ][0]
    params = refs_step["params"]
    assert params["count"] == 1 and params["fallback"] is False  # no style photos seeded
    assert params["ref1"].startswith("product_cutout:la-")
    assert len(params) <= 8
    ready_refs = {
        e["data"]["candidateId"]: e["data"]["ref"] for e in events if e["type"] == "candidate.ready"
    }
    assert all(ready_refs[c["id"]] == c["workingRef"] for c in candidates)
    kinds = ledger_kinds(cenv, TENANT_A, run_id)
    assert kinds.count("reserve") == 1 and kinds.count("settle") == 1, kinds
    audits = [a["action"] for a in cenv.env.audit.entries if a.get("tenantId") == TENANT_A]
    assert "campaign.run_completed" in audits
    assert cenv.agents.calls.count("brief") == 1
    assert len(ScriptedAdapter.calls) == 5


async def test_guardian_pass_is_passed(campaign_env):
    from app.campaign.models import GuardianVerdict

    class Pass:
        async def evaluate(self, ctx, candidate, sb, brand, stage, loop):
            return GuardianVerdict(
                schemaVersion=1, verdict="pass", score=90, judge="code_only", findings=[]
            )

    hooks.register("guardian", Pass())
    run_id = await start_campaign(campaign_env)
    gate = await wait_gate(campaign_env, run_id)
    gate.submit(gate.candidate_ids[0], "u-alpha")
    run = await wait_terminal(campaign_env.env, TENANT_A, run_id, timeout=30)
    result = run_events(campaign_env, run_id)[-1]["data"]["result"]
    assert run["state"] == "succeeded" and result["outcome"] == "passed"


async def test_non_generative_channels_skip_engine(campaign_env):
    cenv = campaign_env
    run_id = await start_campaign(cenv, channels=["gofood_menu"])
    run = await wait_terminal(cenv.env, TENANT_A, run_id, timeout=30)
    assert run["state"] == "succeeded", run
    assert run["image"] is None
    assert run["credits"]["reserved"] == 0
    events = run_events(cenv, run_id)
    for env in events:
        validate_event(env)
    types = [e["type"] for e in events]
    assert "candidate.ready" not in types and "pick.requested" not in types
    assert "copy.ready" in types
    assert not ScriptedAdapter.calls
    validate_result(events[-1]["data"]["result"])


def _filter():
    from app.images.providers.base import ProviderError

    return ProviderError("content_filter", status=400, stage="output", category="Violence")


async def test_content_filter_retry_counts_as_loop_and_block_ends_candidate(
    campaign_env, monkeypatch
):
    from app.campaign.executors import image

    monkeypatch.setattr(image, "DRAFT_CONCURRENCY", 1)
    cenv = campaign_env
    # Draft calls in order: 1 blocked then retried ok, 2 blocked twice (candidate blocked); each
    # sanitized retry counts as a loop (FR-033, FR-045).
    ScriptedAdapter.scripts = {"gpt-image-2": [_filter(), "ok", _filter(), _filter(), "ok"]}
    run_id = await start_campaign(cenv)
    gate = await wait_gate(cenv, run_id)
    assert len(gate.candidate_ids) == 3
    gate.submit(gate.candidate_ids[0], "u-alpha")
    run = await wait_terminal(cenv.env, TENANT_A, run_id, timeout=30)
    assert run["state"] == "succeeded", run
    events = run_events(cenv, run_id)
    for env in events:
        validate_event(env)
    loops = [e["data"] for e in events if e["type"] == "loop.iteration"]
    assert [(e["loop"], e["reason"]) for e in loops] == [
        (1, "content_filter_retry"),
        (2, "content_filter_retry"),
    ]
    requested = [e["data"] for e in events if e["type"] == "pick.requested"][0]
    assert requested["nReason"] == "safety_discarded"
    blocked = [c for c in cenv.repo.of(TENANT_A, "campaign_candidate") if c["status"] == "blocked"]
    assert len(blocked) == 1
    result = events[-1]["data"]["result"]
    assert result["loopsUsed"] == 2


async def test_text_usage_entries_per_agent_call(campaign_env):
    cenv = campaign_env
    run_id = await start_campaign(cenv)
    gate = await wait_gate(cenv, run_id)
    gate.submit(gate.candidate_ids[0], "u-alpha")
    await wait_terminal(cenv.env, TENANT_A, run_id, timeout=30)
    usage = await cenv.env.services.image_usage.list_for_run(cenv.ctx(), run_id)
    text = [u for u in usage if u.get("type") == "text_usage"]
    roles = sorted(u["role"] for u in text)
    assert roles.count("brief") == 1 and roles.count("art_director") == 4
    assert all(u["deployment"] == "chat" and u["effort"] == "xhigh" for u in text)


async def test_pick_endpoint_chips_survive_status_writes(campaign_env):
    """Fix: chips are stored before the gate resolves and the run only changes `status`."""
    cenv = campaign_env
    run_id = await start_campaign(cenv)
    gate = await wait_gate(cenv, run_id)
    chosen, other = gate.candidate_ids[0], gate.candidate_ids[1]
    chips = [
        {"candidateId": other, "chip": "terlalu_ai"},
        {"candidateId": chosen, "chip": "ini_bagus"},
    ]
    async with cenv.client() as client:
        res = await client.post(
            f"/api/v1/runs/{run_id}/pick", json={"candidateId": chosen, "chips": chips}
        )
    assert res.status_code in (200, 202, 204), res.text
    run = await wait_terminal(cenv.env, TENANT_A, run_id, timeout=30)
    assert run["state"] == "succeeded"
    stored_other = await cenv.repo.get_doc(cenv.ctx(), other, "campaign_candidate")
    stored_chosen = await cenv.repo.get_doc(cenv.ctx(), chosen, "campaign_candidate")
    assert stored_other["status"] == "discarded" and stored_other["chips"] == ["terlalu_ai"]
    assert stored_chosen["status"] == "picked" and stored_chosen["chips"] == ["ini_bagus"]
    received = [e["data"] for e in run_events(cenv, run_id) if e["type"] == "pick.received"][0]
    assert {c["chip"] for c in received["chips"]} == {"terlalu_ai", "ini_bagus"}


async def test_audit_record_fr058(campaign_env):
    """CHK008 / FR-058: the run audit record references every artifact, holds no free text."""
    import json

    from app.campaign.models import Finding, GuardianVerdict

    class Refine:
        async def evaluate(self, ctx, candidate, sb, brand, stage, loop):
            findings = [
                Finding(
                    ruleId="SLP-C09",
                    severity="MAJOR",
                    fix="regenerate" if loop == 0 else "post",
                    targetAgent="art_director",
                    messageKey="findings.SLP-C09",
                    shotSpecFields=["lighting"],
                )
            ]
            return GuardianVerdict(
                schemaVersion=1, verdict="refine", score=70, judge="first_pass", findings=findings
            )

    hooks.register("guardian", Refine())
    cenv = campaign_env
    key_message = "Resep rahasia keluarga Bu Sari"
    run_id = await start_campaign(cenv, keyMessage=key_message)
    gate = await wait_gate(cenv, run_id)
    gate.submit(gate.candidate_ids[1], "u-alpha")
    run = await wait_terminal(cenv.env, TENANT_A, run_id, timeout=30)
    assert run["state"] == "succeeded"
    entry = [a for a in cenv.env.audit.entries if a["action"] == "campaign.run_completed"][0]
    rec = entry["after"]
    assert rec["structuredBrief"]["ref"].endswith("#campaign.structuredBrief")
    assert len(rec["structuredBrief"]["hash"]) == 64 and len(rec["brief"]["hash"]) == 64
    assert run["campaign"]["structuredBrief"]["schemaVersion"] == 1
    assert rec["kitVersion"] >= 1 and rec["brandSnapshotId"].startswith("bs-")
    assert rec["referenceAssetIds"][0].startswith("product_cutout:la-")
    assert rec["engineRequested"] == rec["engineServed"] == "gpt-image-2"
    cands = rec["candidates"]
    assert len(cands) == 6  # 4 drafts + final + 1 refine
    for cand in cands:
        assert len(cand["promptHash"]) == 64 and cand["presetId"]
        assert cand["generationId"].startswith("g-")
        assert cand["composite"]["cutoutId"] and len(cand["composite"]["box"]) == 4
    ruled = [f["ruleId"] for c in cands for v in c["verdicts"] for f in v["findings"]]
    assert ruled == ["SLP-C09", "SLP-C09"]
    assert rec["pick"] == {
        "candidateId": gate.candidate_ids[1],
        "auto": False,
        "state": "received",
        "by": "u-alpha",
    }
    assert rec["copy"]["rewrites"] == 0 and rec["copy"]["firstDraftViolations"] == {"id": []}
    roles = [m["role"] for m in rec["models"]]
    assert roles.count("brief") == 1 and roles.count("art_director") == 5
    assert all(m["deployment"] == "chat" and m["effort"] == "xhigh" for m in rec["models"])
    assert rec["loopsUsed"] == 1 and rec["loopCap"] == 2
    cost = rec["cost"]
    assert set(cost) == {"credits", "idr", "usd", "estimateIdr"}
    assert cost["credits"] == run["credits"]["actual"] > 0 and cost["estimateIdr"] > 0
    flat = json.dumps(rec)
    assert key_message not in flat and "pedas level 5" not in flat


async def test_stored_candidates_carry_ai_marker(campaign_env):
    from app.images.provenance import DIGITAL_SOURCE_TYPE

    cenv = campaign_env
    run_id = await start_campaign(cenv)
    gate = await wait_gate(cenv, run_id)
    gate.submit(gate.candidate_ids[0], "u-alpha")
    await wait_terminal(cenv.env, TENANT_A, run_id, timeout=30)
    candidates = cenv.repo.of(TENANT_A, "campaign_candidate")
    assert candidates
    for cand in candidates:
        data = await cenv.storage.read(cenv.ctx(), cand["workingRef"])
        assert DIGITAL_SOURCE_TYPE.encode() in data
