"""T081 (G3 tool allowlist per agent, FR-049), T082 (per-tenant campaign concurrency from the
campaign profile, FR-012) and T080 wiring (cutout angle from the 003 record reaches the Art
Director validator, FR-026)."""

from __future__ import annotations

import asyncio
import copy

import pytest
from agent_framework import MiddlewareTermination
from pydantic import BaseModel

from app.campaign.agents import AGENT_TOOL_ALLOWLISTS, StructuredAgent
from app.campaign.profile import load_profile_config, resolve_profile
from app.guardrails.tool_output import TOOL_NOT_ALLOWED
from app.library.models import Description
from tests.campaign.conftest import (
    TENANT_A,
    build_campaign_env,
    default_agents,
    shot_spec_for,
    start_campaign,
    wait_gate,
)
from tests.campaign.doubles import BlockingAgents, FakeChat
from tests.conftest import wait_terminal


async def call_tool(middleware, name: str):
    from types import SimpleNamespace

    context = SimpleNamespace(function=SimpleNamespace(name=name), result=None)

    async def call_next():
        context.result = "tool ran"

    await middleware.process(context, call_next)
    return context.result


async def test_every_agent_call_gets_the_g3_allowlist(campaign_env):
    assert all(not tools for tools in AGENT_TOOL_ALLOWLISTS.values())
    run_id = await start_campaign(campaign_env)
    gate = await wait_gate(campaign_env, run_id)
    gate.submit(gate.candidate_ids[0], "u-alpha")
    await wait_terminal(campaign_env.env, TENANT_A, run_id, timeout=30)
    recorded = campaign_env.agents.middleware
    assert set(recorded) == {"brief", "art_director", "copywriter"}
    for role, middleware in recorded.items():
        assert len(middleware) == 1, role
    with pytest.raises(MiddlewareTermination) as refused:
        await call_tool(recorded["art_director"][0], "write_copy")
    assert refused.value.result == TOOL_NOT_ALLOWED


async def test_structured_agent_forwards_middleware_to_the_chat():
    class Out(BaseModel):
        ok: bool

    chat = FakeChat({"Out": [{"ok": True}]})
    marker = object()
    result = await StructuredAgent(chat).run(
        "brief", "s", "u", Out, run_id="r-x", user="u", middleware=[marker]
    )
    assert result.data.ok and chat.middleware == [marker]


def test_profile_max_active_runs():
    assert resolve_profile(None).max_active_runs == 1
    config = copy.deepcopy(load_profile_config())
    config["maxActiveRuns"] = 0
    with pytest.raises(ValueError):
        resolve_profile(None, config)


async def test_campaign_concurrency_capped_by_profile(monkeypatch):
    agents = BlockingAgents(default_agents().responders, "brief")
    cenv = await build_campaign_env(agents=agents)
    try:
        plan = cenv.env.services.platform.plan("free")
        monkeypatch.setattr(plan, "max_active_runs", 3, raising=False)
        cenv.env.services.queue.global_concurrency = 4
        first = await start_campaign(cenv)
        await asyncio.wait_for(agents.entered.wait(), 10)
        second = await start_campaign(cenv)
        registry = cenv.env.services.runs.registry
        assert registry.get(TENANT_A, first).ticket.max_active == 1
        await asyncio.sleep(0.2)
        assert cenv.env.runs.runs[(TENANT_A, second)]["state"] == "queued"
        waiting = [d["type"] for d in cenv.env.events.events.get(second, {}).values()]
        assert "status.waiting_quota" in waiting
    finally:
        agents.release.set()
        await cenv.env.services.runs.shutdown()


async def test_cutout_angle_reaches_art_director_validator():
    """A flat-lay product photo: an eye-level spec is repaired once to a compatible angle."""
    seen: list[str] = []

    def spec(system, content, output):
        data = shot_spec_for(system, content, output)
        repaired = len(content) > 1 and "cutout_angle_mismatch" in str(content[-1])
        data["camera"]["angle"] = "high_45" if repaired else "eye_level"
        seen.append(data["camera"]["angle"])
        return data

    agents = default_agents()
    agents.responders["art_director"] = spec
    cenv = await build_campaign_env(agents=agents)
    try:
        lib = cenv.brand_env.lib
        ctx = lib.ctx(TENANT_A)
        record, etag = await lib.repo.get_asset(ctx, cenv.products[TENANT_A]["assetId"])
        record.description = Description(captionEn="Flat lay of a chili jar", tags=["sambal"])
        await lib.repo.replace_asset(ctx, record, etag)
        run_id = await start_campaign(cenv)
        gate = await wait_gate(cenv, run_id)
        gate.submit(gate.candidate_ids[0], "u-alpha")
        run = await wait_terminal(cenv.env, TENANT_A, run_id, timeout=30)
        assert run["state"] == "succeeded"
        assert seen[:8].count("eye_level") == 4 and "high_45" in seen
        specs = cenv.repo.of(TENANT_A, "campaign_candidate")
        assert all(c["shotSpec"]["camera"]["angle"] == "high_45" for c in specs)
    finally:
        await cenv.env.services.runs.shutdown()
