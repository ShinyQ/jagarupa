from __future__ import annotations

from jrhooks import preprovision as pre
from jrhooks import quota
from jrhooks.azure import permissions_allow

POLICY_PREFIX = "/providers/Microsoft.Authorization/policyDefinitions/"


def test_effort_ceilings():
    assert pre.effort_errors({}) == []
    assert pre.effort_errors({"CHAT_REASONING_EFFORT": "high"})
    assert pre.effort_errors({"JUDGE_REASONING_EFFORT": "xhigh"})
    assert pre.effort_errors({"FALLBACK_REASONING_EFFORT": "max"})


def test_astra_detection():
    assert pre.astra_hits({"AOAI_DEPLOYMENT_CHAT": "gpt-6-astra"}) == ["AOAI_DEPLOYMENT_CHAT"]
    assert pre.astra_hits({"AOAI_DEPLOYMENT_CHAT": "chat"}) == []


def test_default_engine_must_be_enabled():
    assert pre.default_engine_error({}) is None
    assert pre.default_engine_error({"JR_IMAGE_MODEL_DEFAULT": "FLUX.2-pro", "JR_DEPLOY_IMAGE_FLUX": "false"})


def test_location_policy_parsing():
    assignments = [
        {
            "policyDefinitionId": POLICY_PREFIX + "e56962a6-4747-49cd-b67b-bf8b01975c4c",
            "parameters": {"listOfAllowedLocations": {"value": ["indonesiacentral", "eastus2", "eastus"]}},
        },
        {"policyDefinitionId": "/providers/x/other", "parameters": {}},
    ]
    sets = pre.parse_allowed_locations(assignments)
    assert pre.locations_blocked(sets, ["indonesiacentral", "eastus2", "swedencentral"]) == ["swedencentral"]
    assert pre.locations_blocked([], ["swedencentral"]) == []


def _usage(name, current, limit):
    return {"name": {"value": name}, "currentValue": current, "limit": limit}


def test_quota_comparison_and_readd_existing():
    demand = [
        quota.Demand("vision-judge", "gpt-6-sol", "GlobalStandard", 150, "eastus2", True),
        quota.Demand("chat-fallback", "gpt-6-sol", "GlobalStandard", 100, "eastus2", True),
        quota.Demand("image-flux", "FLUX.2-pro", "GlobalStandard", 1, "eastus2", False),
        quota.Demand("image-x", "unknown-model", "GlobalStandard", 1, "eastus2", False),
    ]
    usages = {
        "eastus2": [
            _usage("OpenAI.GlobalStandard.gpt-6-sol", 9800, 10000),
            _usage("AIServices.GlobalStandard.FLUX.2-pro", 4, 4),
        ]
    }
    res = {r.demand.deployment: r.status for r in quota.evaluate(demand, usages)}
    assert res == {"vision-judge": "pass", "chat-fallback": "fail", "image-flux": "fail", "image-x": "warn"}
    res2 = {r.demand.deployment: r.status for r in quota.evaluate(demand, usages, {"chat-fallback": 100})}
    assert res2["chat-fallback"] == "pass"


def test_permissions_evaluation():
    contributor = [{"actions": ["*"], "notActions": ["Microsoft.Authorization/*/Write"]}]
    assert not permissions_allow(contributor, "Microsoft.Authorization/roleAssignments/write")
    assert permissions_allow(contributor, "Microsoft.Storage/storageAccounts/write")
    owner = [{"actions": ["*"], "notActions": []}]
    assert permissions_allow(owner, "Microsoft.Authorization/roleAssignments/write")
