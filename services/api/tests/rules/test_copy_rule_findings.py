"""Copy-stage rule findings are persisted on the `campaign_copy` doc (`ruleFindings`, full
rule-finding.v1), shown by GET /runs/{id}/rules and confirmable standalone by the owner."""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import date
from typing import Any

import pytest

from app.campaign import hooks
from tests.campaign.conftest import (
    TENANT_A,
    CampaignEnv,
    build_campaign_env,
    copy_for,
    default_agents,
    start_campaign,
    wait_gate,
)
from tests.conftest import wait_terminal
from tests.doubles import ScriptedAdapter
from tests.rules.doubles import store_for

TODAY = date(2026, 10, 1)


def fiber_copy(system: str, content: Any, output: Any) -> dict[str, Any]:
    out = copy_for(system, content, output)
    out["caption"] = "Sambal Bawang pedas level 5, isi 250 gram, tinggi serat kak."
    return out


@pytest.fixture
async def rules_env() -> AsyncIterator[CampaignEnv]:
    hooks.reset()
    ScriptedAdapter.scripts, ScriptedAdapter.calls = {}, []
    agents = default_agents()
    agents.responders["copywriter"] = fiber_copy
    cenv = await build_campaign_env(agents, rules_store=store_for())
    cenv.env.services.rules.today = lambda: TODAY
    yield cenv
    await cenv.env.services.runs.shutdown()
    hooks.reset()
    ScriptedAdapter.scripts, ScriptedAdapter.calls = {}, []


async def test_copy_rule_findings_persisted_viewed_and_confirmable(rules_env):
    cenv = rules_env
    run_id = await start_campaign(cenv)
    gate = await wait_gate(cenv, run_id)
    gate.submit(gate.candidate_ids[0], "u-alpha")
    run = await wait_terminal(cenv.env, TENANT_A, run_id, timeout=30)
    assert run["state"] == "succeeded", run
    doc = cenv.repo.of(TENANT_A, "campaign_copy")[0]
    fiber = next(f for f in doc["ruleFindings"] if f["ruleId"] == "BPOM-FOOD-02")
    assert fiber["severity"] == "MAJOR" and fiber["field"] == "copy.id.caption"
    assert fiber["explanation"]["seller"]["id"] and len(fiber["fingerprint"]) == 16

    async with cenv.client() as client:
        view = await client.get(f"/api/v1/runs/{run_id}/rules")
        assert view.status_code == 200, view.text
        body = view.json()
        copy_items = [i for i in body["findings"] if i["stage"] == "copy"]
        assert any(i["finding"]["ruleId"] == "BPOM-FOOD-02" for i in copy_items)
        assert fiber["fingerprint"] in {f["fingerprint"] for f in body["openMajor"]}
        res = await client.post(
            f"/api/v1/runs/{run_id}/rules/confirmations",
            json={
                "ruleId": "BPOM-FOOD-02",
                "findingFingerprint": fiber["fingerprint"],
                "reasonId": "claim_on_label",
            },
        )
        assert res.status_code == 201, res.text
        assert res.json()["stage"] == "copy" and res.json()["status"] == "final"
