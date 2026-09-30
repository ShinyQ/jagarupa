"""007 with the 009 Composer installed: the final gate evaluates the real composed assets
(`composed-asset-input.v1` from the Composer handoff), events stay schema-valid and a
`composer_recompose` route goes through the 009 re-compose entry point at most once."""

from __future__ import annotations

import pytest

from app.campaign import hooks
from tests.campaign.conftest import TENANT_A, build_campaign_env, run_events, validate_event
from tests.composer.doubles import MemComposerStorage, halal_png
from tests.guardian.doubles import (
    FakeEmbed,
    FakeJudgeChat,
    FakeRead,
    MemEvidenceStore,
    MemGuardianRepository,
    judgment,
)
from tests.guardian.test_engine_flow import GOOD, run_to_end


@pytest.fixture
async def full_env():
    hooks.reset()
    repo = MemGuardianRepository()
    evidence = MemEvidenceStore()
    storage = MemComposerStorage({"platform/marks/halal-bpjph.png": halal_png()})
    cenv = await build_campaign_env(
        composer_storage=storage,
        guardian_repo=repo,
        guardian_evidence=evidence,
        guardian_read=FakeRead(),
        guardian_embed=FakeEmbed(),
        campaign_chat=FakeJudgeChat({"chat": judgment(GOOD)}),
    )
    evidence.candidates = cenv.storage
    evidence.sources = [storage]
    yield cenv, repo
    await cenv.env.services.runs.shutdown()
    hooks.reset()


async def test_final_gate_on_composed_assets(full_env):
    cenv, repo = full_env
    assert hooks.is_registered("composer") and hooks.is_registered("final_gate")
    run_id, run = await run_to_end(cenv)
    assert run["state"] == "succeeded", run
    events = run_events(cenv, run_id)
    for env in events:
        validate_event(env)
    finals = [
        e["data"]
        for e in events
        if e["type"] == "guardian.verdict" and e["data"]["stage"] == "final"
    ]
    assert 1 <= len(finals) <= 2
    assert finals[0]["verdict"] != "not_evaluated"
    if len(finals) == 2:
        assert finals[0]["route"] == "composer_recompose" and finals[1]["route"] == "finish"
    docs = await repo.list_run_verdicts(cenv.ctx(TENANT_A), run_id)
    final_docs = [d for d in docs if d["stage"] == "final"]
    assert final_docs and all(d["subjectId"].startswith("ca-") for d in final_docs)
    assert max(d["attempt"] for d in final_docs) <= 2
