"""Guardian wired into a full campaign run without Azure (T035, T036, T054): real in-loop
verdicts in the frozen contract with ordered phases, schema-valid events, stored verdict
documents, the report projection and evidence links; the model policy of the judges."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from app.campaign import hooks
from tests.campaign.conftest import (
    TENANT_A,
    build_campaign_env,
    run_events,
    start_campaign,
    validate_event,
    wait_gate,
)
from tests.conftest import wait_terminal
from tests.guardian.doubles import (
    FakeEmbed,
    FakeJudgeChat,
    FakeRead,
    MemEvidenceStore,
    MemGuardianRepository,
    judgment,
)

REPO = Path(__file__).resolve().parents[4]
REPORT_SCHEMA = json.loads((REPO / "contracts/guardian/guardian-report.v1.schema.json").read_text())
VERDICT_SCHEMA = json.loads(
    (REPO / "contracts/campaign/guardian-verdict.v1.schema.json").read_text()
)
GOOD = {
    ("slop", "texture_realism"): 5,
    ("slop", "light_and_physics"): 5,
    ("slop", "composition_and_variety"): 5,
    ("slop", "local_authenticity"): 5,
    ("slop", "product_and_artifacts"): 5,
    ("brand", "product_fidelity"): 5,
    ("brand", "imagery_style"): 5,
    ("brand", "composition_channel_fit"): 5,
}


async def guardian_env(chat: FakeJudgeChat | None = None, read: FakeRead | None = None):
    hooks.reset()
    repo = MemGuardianRepository()
    evidence = MemEvidenceStore()
    cenv = await build_campaign_env(
        guardian_repo=repo,
        guardian_evidence=evidence,
        guardian_read=read or FakeRead(),
        guardian_embed=FakeEmbed(),
        campaign_chat=chat or FakeJudgeChat({"chat": judgment(GOOD)}),
    )
    evidence.candidates = cenv.storage
    return cenv, repo, evidence


@pytest.fixture
async def genv():
    built = await guardian_env()
    yield built
    await built[0].env.services.runs.shutdown()
    hooks.reset()


async def run_to_end(cenv) -> tuple[str, dict]:
    run_id = await start_campaign(cenv)
    gate = await wait_gate(cenv, run_id)
    gate.submit(gate.candidate_ids[0], "u-alpha", [])
    run = await wait_terminal(cenv.env, TENANT_A, run_id, timeout=60)
    return run_id, run


async def test_real_in_loop_verdicts_and_report(genv):
    cenv, repo, evidence = genv
    assert hooks.is_registered("guardian") and hooks.is_registered("final_gate")
    run_id, run = await run_to_end(cenv)
    assert run["state"] == "succeeded", run
    events = run_events(cenv, run_id)
    for env in events:
        validate_event(env)
    verdicts = [e["data"] for e in events if e["type"] == "guardian.verdict"]
    assert verdicts and verdicts[0]["judge"] in ("first_pass", "final")
    assert verdicts[0]["calibrationStatus"] == "uncalibrated"
    phases = [
        e["data"]["phase"]
        for e in events
        if e["type"] == "agent.step" and e["data"].get("phase")
    ]
    assert phases[:2] == ["code", "text"] and "vision_first" in phases
    assert "tenantId" not in str(events)

    docs = await repo.list_run_verdicts(cenv.ctx(TENANT_A), run_id)
    assert docs and all(d["stage"] == "in_loop" for d in docs)
    validator = Draft202012Validator(VERDICT_SCHEMA)
    for doc in docs:
        assert not list(validator.iter_errors(doc["verdict"]))
        assert doc["versions"]["calibrationVersion"] == "0.1.0"
        from app.guardian.definition import load_messages

        rule_ids = {f["ruleId"] for f in doc["verdict"]["findings"]}
        assert rule_ids <= set(load_messages().rules) | {"CLM-HEALTH-01"}
        assert [p["phase"] for p in doc["verdict"]["phases"]][:2] == ["code", "text"]
        for f in doc["verdict"]["findings"]:
            assert f["messageKey"].startswith(("guardian.rules.", "findings."))

    async with cenv.client(TENANT_A) as client:
        res = await client.get(f"/api/v1/runs/{run_id}/guardian")
        assert res.status_code == 200, res.text
        report = res.json()
        assert not list(Draft202012Validator(REPORT_SCHEMA).iter_errors(report))
        assert report["summary"]["calibrationStatus"] == "uncalibrated"
        fid = report["fidelity"]
        if fid and fid[-1].get("candRef"):
            link = await client.get(
                f"/api/v1/runs/{run_id}/guardian/evidence-link",
                params={"verdictId": fid[-1]["verdictId"], "ref": fid[-1]["candRef"]},
            )
            assert link.status_code == 200, link.text
            assert set(link.json()) == {"url", "expiresAt"}
        bad = await client.get(
            f"/api/v1/runs/{run_id}/guardian/evidence-link",
            params={
                "verdictId": docs[0]["id"],
                "ref": f"runs/{run_id}/guardian/{docs[0]['id']}/ocr-9.jpg",
            },
        )
        assert bad.status_code == 404
        assert bad.json()["error"]["code"] == "GUARDIAN_EVIDENCE_NOT_FOUND"


async def test_idempotent_and_model_policy():
    chat = FakeJudgeChat({"chat": judgment(GOOD)})
    cenv, repo, _ = await guardian_env(chat=chat)
    try:
        run_id, run = await run_to_end(cenv)
        assert run["state"] == "succeeded"
        for deployment, effort in chat.calls:
            assert deployment in ("chat", "vision-judge", "chat-fallback")
            assert effort != "max"
            if deployment != "chat":
                assert effort in ("low", "medium", "high")
        docs = await repo.list_run_verdicts(cenv.ctx(TENANT_A), run_id)
        from app.guardian.engine import Subject

        doc = docs[0]
        engine = cenv.env.services.guardian
        again = await engine.evaluate(
            cenv.ctx(TENANT_A),
            Subject(
                stage=doc["stage"],
                run_id=run_id,
                subject_id=doc["subjectId"],
                candidate_id=doc["candidateId"],
                loop=doc["loop"],
                attempt=doc["attempt"],
                image=b"",
                brand=None,  # type: ignore[arg-type]
            ),
        )
        assert again.stored and again.verdict.verdictId == doc["id"]
    finally:
        await cenv.env.services.runs.shutdown()
        hooks.reset()


async def test_report_unavailable_before_verdicts(genv):
    cenv, _, _ = genv
    from tests.campaign.test_campaign_api import seed_campaign_run

    seeded = await seed_campaign_run(cenv, with_events=False)
    async with cenv.client(TENANT_A) as client:
        res = await client.get(f"/api/v1/runs/{seeded['runId']}/guardian")
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "GUARDIAN_REPORT_UNAVAILABLE"
