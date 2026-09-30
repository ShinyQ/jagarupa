"""011 post-provision extension steps (33 campaign index, 34 tenant keys, 35 Foundry jr-mcp): no Azure access."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import jsonschema
import pytest

from jrhooks import CONTRACTS_DIR, DATA_DIR, INFRA_DIR, REPO_ROOT

EXT = INFRA_DIR / "hooks" / "postprovision.d"
FRAGMENT = REPO_ROOT / "contracts" / "campaign-library" / "assets-idx.campaign-fields.json"
LIBRARY_FRAGMENT = REPO_ROOT / "contracts" / "library" / "assets-idx.library-fields.json"
INDEX = Path(DATA_DIR) / "search" / "assets-idx.json"
SCHEMA = json.loads((CONTRACTS_DIR / "postprovision-step.schema.json").read_text())


def _load(file_name: str):
    path = EXT / file_name
    spec = importlib.util.spec_from_file_location(f"t_{path.stem.replace('-', '_')}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _valid(result: dict) -> None:
    assert not list(jsonschema.Draft202012Validator(SCHEMA).iter_errors(result)), result


class FakeResponse:
    def __init__(self, status: int, body: dict | None = None):
        self.status_code = status
        self._body = body or {}
        self.text = json.dumps(self._body)

    def json(self):
        return self._body


# ---------- 33_campaign_index ----------


def test_committed_index_has_every_011_field_and_keeps_existing_ones():
    step = _load("33-campaign-index.py")
    index = json.loads(INDEX.read_text())
    names = {f["name"] for f in index["fields"]}
    fragment = json.loads(FRAGMENT.read_text())
    assert {f["name"] for f in fragment["fields"]} <= names
    library = json.loads(LIBRARY_FRAGMENT.read_text())
    assert {f.get("mapsTo") or f["name"] for f in library["fields"]} <= names
    merged, changes, conflicts = step.merge_index(index, fragment)
    assert (changes, conflicts) == (0, []) and merged == index
    sem = next(c for c in index["semantic"]["configurations"] if c["name"] == "sem")
    content = [f["fieldName"] for f in sem["prioritizedFields"]["prioritizedContentFields"]]
    assert "campaignLabel" in content and {"captionId", "captionEn", "ocrText"} <= set(content)


def test_campaign_merge_is_additive_and_idempotent():
    step = _load("33-campaign-index.py")
    fragment = json.loads(FRAGMENT.read_text())
    base = {
        "name": "assets-idx",
        "fields": [
            {"name": "id", "type": "Edm.String", "key": True},
            {"name": "campaignId", "type": "Edm.String", "filterable": True},
            {"name": "legacy", "type": "Edm.String"},
        ],
        "semantic": {"configurations": [{"name": "sem", "prioritizedFields": {"prioritizedContentFields": []}}]},
    }
    merged, changes, conflicts = step.merge_index(base, fragment)
    assert not conflicts and changes == len(fragment["fields"])  # campaignId existed, plus semantic
    assert {f["name"] for f in base["fields"]} <= {f["name"] for f in merged["fields"]}
    again, changes_again, _ = step.merge_index(merged, fragment)
    assert changes_again == 0 and again == merged

    bad = json.loads(json.dumps(base))
    bad["fields"][1]["type"] = "Edm.Int32"
    assert any("campaignId.type" in c for c in step.merge_index(bad, fragment)[2])


def test_library_step_keeps_campaign_label_in_semantic_config():
    step31 = _load("31-library-index.py")
    index = json.loads(INDEX.read_text())
    _, changes, conflicts = step31.merge_index(index, json.loads(LIBRARY_FRAGMENT.read_text()))
    assert (changes, conflicts) == (0, [])


def test_campaign_step_skips_without_endpoint(monkeypatch):
    monkeypatch.delenv("AZURE_SEARCH_ENDPOINT", raising=False)
    result = _load("33-campaign-index.py").run({})
    assert result["status"] == "skip" and result["step"] == "33_campaign_index"
    _valid(result)


# ---------- 34_mcp_tenant_keys ----------


def test_tenant_ids_and_secret_body():
    step = _load("34-mcp-tenant-keys.py")
    assert step.tenant_ids(" t-umkm-busari, t-umkm-b ,t-umkm-busari") == ["t-umkm-busari", "t-umkm-b"]
    with pytest.raises(ValueError):
        step.tenant_ids("tenant/../x")
    body = step.new_secret_body("t-umkm-busari")
    assert len(body["value"]) == 64 and int(body["value"], 16) >= 0
    assert body["tags"] == {"tenantId": "t-umkm-busari", "rotationWindowEnd": "", "createdBy": "postprovision"}


def test_tenant_key_step_creates_once_and_never_returns_the_value(monkeypatch):
    import jrhooks.azure
    import jrhooks.context

    step = _load("34-mcp-tenant-keys.py")
    store: dict[str, dict] = {}
    calls: list[str] = []

    def fake_request(method, url, scope, *, json_body=None, ok_statuses=(), attempts=5):
        name = url.split("/secrets/")[1].split("?")[0]
        calls.append(method)
        if method == "GET":
            return FakeResponse(200, store[name]) if name in store else FakeResponse(404)
        store[name] = json_body
        return FakeResponse(200, {"id": name})

    monkeypatch.setattr(jrhooks.azure, "request", fake_request)
    monkeypatch.setattr(jrhooks.context, "azd_env_set", lambda *_: None)
    ctx = {"AZURE_KEY_VAULT_ENDPOINT": "https://kv.example/", "MCP_TENANT_KEY_SECRETS": "t-umkm-busari"}
    first = step.run(ctx)
    _valid(first)
    assert first["status"] == "warn" and first["changes"] == 1
    value = store["mcp-key-t-umkm-busari"]["value"]
    assert value not in json.dumps(first)
    second = step.run({**ctx, "JR_MCP_TENANT_KEYS_READY": "true"})
    _valid(second)
    assert second["status"] == "pass" and second["changes"] == 0
    assert store["mcp-key-t-umkm-busari"]["value"] == value and calls.count("PUT") == 1


# ---------- 35_foundry_jr_mcp ----------


def test_connection_uses_the_tenant_key_placeholder():
    conns = json.loads((Path(DATA_DIR) / "foundry" / "connections.json").read_text())["connections"]
    jr_mcp = next(c for c in conns if c["name"] == "jr-mcp")
    assert jr_mcp["properties"]["credentials"]["keys"] == {"x-api-key": "{{MCP_TENANT_KEY}}"}
    step = _load("35-foundry-jr-mcp.py")
    props = step.connection_properties("https://mcp.example/mcp", "abc123")
    assert props["target"] == "https://mcp.example/mcp" and props["credentials"]["keys"]["x-api-key"] == "abc123"
    assert step.current_key("new1,old1") == "new1"


def test_agent_tool_merge_keeps_other_tools_and_is_idempotent():
    step = _load("35-foundry-jr-mcp.py")
    kb = {"type": "mcp", "server_label": "kb", "project_connection_id": "jr-kb-playbook-mcp"}
    tool = step.mcp_tool("https://mcp.example/mcp")
    assert tool["require_approval"] == "always" and "save_asset" not in tool["allowed_tools"]
    merged, changed = step.merge_agent_tools({"kind": "prompt", "tools": [kb]}, tool)
    assert changed and merged["tools"][0] == kb and merged["tools"][1]["server_label"] == "jagarupa_campaigns"
    again, changed_again = step.merge_agent_tools(merged, tool)
    assert not changed_again and again == merged
    loose = {**tool, "require_approval": "never", "allowed_tools": [*tool["allowed_tools"], "save_asset"]}
    fixed, changed = step.merge_agent_tools({"tools": [kb, loose]}, tool)
    assert changed and fixed["tools"][1]["require_approval"] == "always"
    assert "save_asset" not in fixed["tools"][1]["allowed_tools"]


@pytest.mark.parametrize("agent_exists", [True, False])
def test_foundry_step_never_returns_the_key(monkeypatch, agent_exists):
    import jrhooks.azure

    step = _load("35-foundry-jr-mcp.py")
    secret = "f" * 64
    sent: list[tuple[str, str, dict | None]] = []

    def fake_request(method, url, scope, *, json_body=None, ok_statuses=(), attempts=5):
        sent.append((method, url, json_body))
        if "/secrets/" in url:
            return FakeResponse(200, {"value": f"{secret},{'e' * 64}"})
        if method == "GET":
            if not agent_exists:
                return FakeResponse(404)
            return FakeResponse(200, {"versions": {"latest": {"definition": {"kind": "prompt", "tools": []}}}})
        return FakeResponse(200, {})

    def fake_arm(method, path, api_version, body=None):
        sent.append((method, path, body))
        return FakeResponse(200, {})

    monkeypatch.setattr(jrhooks.azure, "request", fake_request)
    monkeypatch.setattr(jrhooks.azure, "arm", fake_arm)
    ctx = SimpleNamespace(
        env={
            "AZURE_KEY_VAULT_ENDPOINT": "https://kv.example/",
            "AZURE_AI_PROJECT_ID": "/subscriptions/x/proj",
            "AZURE_AI_PROJECT_ENDPOINT": "https://ai.example/api/projects/proj-jr-dev",
            "SERVICE_MCP_URI": "https://ca-jr-mcp.example/",
        }
    )
    result = step.run(ctx)
    _valid(result)
    assert secret not in json.dumps(result)
    assert result["status"] == ("pass" if agent_exists else "warn")
    conn = next(body for method, path, body in sent if method == "PUT")
    assert conn["properties"]["credentials"]["keys"]["x-api-key"] == secret
    assert conn["properties"]["target"] == "https://ca-jr-mcp.example/mcp"
