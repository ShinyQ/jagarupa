"""Progress per node (T017, research R12 "silent progress loss"): with stub node bodies every one
of the 13 executors still delivers at least one event through `yield_output`, and a real run with
fake agents emits `agent.step` for every agent; every event validates against the frozen
run-event.v1 schema."""

from __future__ import annotations

import pytest

from app.campaign import workflow
from app.campaign.events import CampaignEmitter
from app.campaign.executors import (
    art_director,
    brand_knowledge,
    brief,
    composer,
    composite,
    copywriter,
    final_gate,
    guardian,
    image,
    pick,
    references,
    refine_final,
    save,
)
from app.campaign.executors.state import Verdict
from tests.campaign.conftest import (
    TENANT_A,
    run_events,
    start_campaign,
    validate_event,
    validate_result,
    wait_gate,
)
from tests.conftest import wait_terminal

BODIES = [
    (brief, "run_brief", "brief"),
    (brand_knowledge, "run_brand", "brand_knowledge"),
    (references, "run_references", "references"),
    (art_director, "draft_specs", "art_director"),
    (image, "render_drafts", "image"),
    (composite, "run_composite", "composite"),
    (pick, "run_pick", "pick"),
    (refine_final, "run_final", "refine_final"),
    (guardian, "evaluate", "guardian"),
    (copywriter, "run_copy", "copywriter"),
    (composer, "run_composer", "composer"),
    (final_gate, "run_final_gate", "final_gate"),
    (save, "run_save", "save"),
]


def stub(agent: str):
    async def body(state, wctx, *args):
        await wctx.yield_output(CampaignEmitter.agent_step_event(agent, "started"))
        await wctx.yield_output(CampaignEmitter.agent_step_event(agent, "completed"))
        if agent == "references":
            state.generative = True
        if agent == "pick":
            state.picked_id = "cand-01STUBSTUBSTUB0001"
        if agent == "guardian":
            msg = args[0]
            return Verdict(candidate_id=None, loop=msg.loop, cap=msg.cap, regenerate=False)
        if agent == "save":
            state.result = save.build_result(state)
        return None

    return body


async def test_stub_executors_emit_per_node(campaign_env, monkeypatch):
    for module, name, agent in BODIES:
        monkeypatch.setattr(module, name, stub(agent))
    run_id = await start_campaign(campaign_env)
    run = await wait_terminal(campaign_env.env, TENANT_A, run_id, timeout=30)
    assert run["state"] == "succeeded", run
    events = run_events(campaign_env, run_id)
    for env in events:
        validate_event(env)
    seen = {e["data"]["agent"] for e in events if e["type"] == "agent.step"}
    assert seen == set(workflow.NODES)
    validate_result(events[-1]["data"]["result"])


@pytest.mark.parametrize("languages", [["id"], ["id", "en"]])
async def test_real_run_emits_every_agent(campaign_env, languages):
    run_id = await start_campaign(campaign_env, languages=languages)
    gate = await wait_gate(campaign_env, run_id)
    gate.submit(gate.candidate_ids[1], "u-alpha")
    run = await wait_terminal(campaign_env.env, TENANT_A, run_id, timeout=30)
    assert run["state"] == "succeeded", run
    events = run_events(campaign_env, run_id)
    for env in events:
        validate_event(env)
    seen = {e["data"]["agent"] for e in events if e["type"] == "agent.step"}
    assert seen == set(workflow.NODES)
    steps = [e["data"]["step"] for e in events if e["type"] == "run.progress"]
    assert steps[:3] == ["campaign.admitted", "campaign.draft_stage", "campaign.awaiting_pick"]
    assert {"campaign.refine", "campaign.copy", "campaign.compose", "campaign.save"} <= set(steps)
    copy_ready = [e["data"] for e in events if e["type"] == "copy.ready"][0]
    assert copy_ready["languages"] == languages
