"""Tests for postprovision step 55-umkm-playbook (008 T064, T065): pure helpers only, no Azure."""

from __future__ import annotations

import importlib.util
import json

import jsonschema
import pytest

from jrhooks import CONTRACTS_DIR, INFRA_DIR

PATH = INFRA_DIR / "hooks" / "postprovision.d" / "55-umkm-playbook.py"
spec = importlib.util.spec_from_file_location("jr_ext_55_umkm_playbook", PATH)
step = importlib.util.module_from_spec(spec)
spec.loader.exec_module(step)

SEARCH = "https://srch-jr-dev.search.windows.net"
CONN = "/subscriptions/s/resourceGroups/rg/providers/x/projects/p/connections/jr-kb-playbook-mcp"
CAMPAIGNS = {
    "type": "mcp",
    "server_label": "jagarupa_campaigns",
    "server_url": "https://ca-jr-mcp.example/mcp",
    "project_connection_id": "jr-mcp",
    "require_approval": "always",
}


def test_playbook_files_include_every_markdown_and_the_manifest():
    files = step.playbook_files()
    names = [name for name, _ in files]
    assert names[-1] == "umkm/manifest.json"
    assert all(n.startswith("umkm/") for n in names)
    manifest = json.loads((step.PLAYBOOK_DIR / "manifest.json").read_text())
    assert {f["path"] for f in manifest["files"]} == {n for n in names if n.endswith(".md")}


def test_desired_definition_keeps_other_tools_and_replaces_ours():
    old_kb = {"type": "mcp", "server_label": "kb_umkm_playbook", "require_approval": "always"}
    current = {"kind": "prompt", "model": "chat", "tools": [old_kb, CAMPAIGNS]}
    tool = step.kb_tool(SEARCH, CONN)
    desired = step.desired_definition(
        current, model="chat", instructions="x", tool=tool, rai_policy="/raiPolicies/jr-guardrail"
    )
    assert desired["tools"] == [tool, CAMPAIGNS]
    assert tool["allowed_tools"] == ["knowledge_base_retrieve"]
    assert tool["require_approval"] == "never"
    assert tool["server_url"].endswith("/knowledgebases/kb-umkm-playbook/mcp?api-version=2026-08-01-preview")
    assert desired["rai_config"] == {"rai_policy_name": "/raiPolicies/jr-guardrail"}
    assert step.same_definition(desired, desired)
    assert not step.same_definition({**desired, "model": "kb-model"}, desired)
    agent = {"versions": {"latest": {"definition": desired}}}
    assert step.latest_definition(agent) == desired


def test_merge_filters_is_additive_and_idempotent():
    fragment = json.loads(step.GUARDRAIL.read_text())
    sources = {f["source"] for f in fragment["contentFilters"]}
    assert sources == {"PreToolCall", "PostToolCall"}
    assert {f["name"] for f in fragment["contentFilters"]} >= {"Indirect Attack", "Violence"}
    existing = {"properties": {"basePolicyName": "Microsoft.DefaultV2", "type": "UserManaged", "contentFilters": [
        {"name": "Jailbreak", "blocking": True, "enabled": True, "source": "Prompt"},
    ], "customBlocklists": [{"blocklistName": "jr-id-terms", "blocking": True, "source": "Prompt"}]}}
    props, added = step.merge_filters(existing, fragment)
    assert added == len(fragment["contentFilters"])
    assert props["contentFilters"][0]["name"] == "Jailbreak"
    assert props["customBlocklists"] == existing["properties"]["customBlocklists"]
    assert "type" not in props
    _, again = step.merge_filters({"properties": props}, fragment)
    assert again == 0


def test_kb_problems_names_each_setting():
    good = {
        "outputMode": "extractiveData",
        "retrievalReasoningEffort": {"kind": "low"},
        "retrieveDefaults": {"maxRuntimeInSeconds": 30, "maxOutputDocuments": 8, "maxOutputSizeInTokens": 6000},
    }
    assert step.kb_problems(good) == []
    committed = json.loads((INFRA_DIR / "data" / "search" / "kb-umkm-playbook.json").read_text())
    problems = step.kb_problems(committed)
    assert all("retrieveDefaults" in p for p in problems)
    assert step.kb_problems({}) and len(step.kb_problems({})) == 5


def test_indexer_name_and_completion():
    ks = {"azureBlobParameters": {"createdResources": {"indexer": "ks-playbooks-indexer"}}}
    assert step.find_indexer(ks, []) == "ks-playbooks-indexer"
    assert step.find_indexer({}, ["assets-idx-indexer", "ks-playbooks-idxr"]) == "ks-playbooks-idxr"
    assert step.find_indexer({}, ["other"]) is None
    after = "2026-09-30T10:00:00"
    assert step.indexer_done({"lastResult": {"status": "inProgress", "startTime": "2026-09-30T10:00:01Z"}}, after) == (
        False,
        None,
    )
    stale = {"lastResult": {"status": "success", "startTime": "2026-09-30T09:00:00Z"}}
    assert step.indexer_done(stale, after)[0] is False
    ok = {"lastResult": {"status": "success", "startTime": "2026-09-30T10:00:02Z", "itemsFailed": 0}}
    assert step.indexer_done(ok, after) == (True, None)
    bad = {"lastResult": {"status": "success", "startTime": "2026-09-30T10:00:02Z", "itemsFailed": 2}}
    assert step.indexer_done(bad, after) == (True, "2 failed item(s)")


def test_probe_hit_reads_heading_tags():
    chunks = [
        {"ref_id": 0, "content": "## Klaim [BPOM-FOOD-01]\nisi"},
        {"ref_id": 1, "content": "## Halal [HAL-01, HAL-04]\nisi"},
    ]
    response = {"response": [{"content": [{"type": "text", "text": json.dumps(chunks)}]}]}
    assert step.passage_rule_ids(response) == [["BPOM-FOOD-01"], ["HAL-01", "HAL-04"]]
    assert step.probe_hit(response, ["HAL-04"])
    assert not step.probe_hit(response, ["HAL-04"], top_k=1)


@pytest.mark.parametrize("ctx", [{}, {"AZURE_SEARCH_ENDPOINT": SEARCH}])
def test_run_skips_without_endpoints_and_result_is_valid(ctx, monkeypatch):
    for key in ("AZURE_SEARCH_ENDPOINT", "AZURE_STORAGE_BLOB_ENDPOINT", "AZURE_AI_PROJECT_ENDPOINT"):
        monkeypatch.delenv(key, raising=False)
    result = step.run(ctx)
    assert result["status"] == "skip" and result["step"] == "55_umkm_playbook"
    schema = json.loads((CONTRACTS_DIR / "postprovision-step.schema.json").read_text())
    jsonschema.Draft202012Validator(schema).validate(result)


def test_instructions_cover_the_agent_rules():
    text = step.INSTRUCTIONS.read_text()
    for needle in ("knowledge_base_retrieve", "[ref:", "Saran, bukan kepastian hukum.", "jagarupa_campaigns"):
        assert needle in text
    assert "\u2014" not in text
