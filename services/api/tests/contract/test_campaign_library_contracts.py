"""T024 (FR-050): 011 contracts are frozen, flat and consistent: token and final asset schemas
with their examples, api copies of the MCP tool schemas and hash, the internal tool snapshot
matches the api routes, and the merged event schema accepts the style refs example."""

from __future__ import annotations

import base64
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from app.campaign_library.config import (
    MCP_DIR,
    TOOL_NAMES,
    contract_tools_hash,
    frozen_tools_hash,
)

REPO = Path(__file__).resolve().parents[4]
CL = REPO / "contracts" / "campaign-library"
MCP = REPO / "contracts" / "mcp"


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.mark.parametrize("name", [*TOOL_NAMES, "tools.sha256"])
def test_api_copy_equals_contract(name):
    suffix = "" if name.endswith(".sha256") else ".json"
    assert (MCP_DIR / f"{name}{suffix}").read_bytes() == (MCP / f"{name}{suffix}").read_bytes()


def test_tools_hash_matches_frozen_file():
    assert contract_tools_hash() == frozen_tools_hash()


@pytest.mark.parametrize("name", TOOL_NAMES)
def test_tool_inputs_are_closed_and_flat(name):
    tool = _load(MCP / f"{name}.json")
    text = json.dumps(tool)
    for word in ("anyOf", "oneOf", "allOf", '"not"'):
        assert word not in text
    assert tool["inputSchema"]["additionalProperties"] is False
    forbidden = {"approved", "approvalstate", "status", "role", "storageaccount"}
    for prop in tool["inputSchema"]["properties"]:
        assert not prop.lower().startswith(("tenant", "user")) and prop.lower() not in forbidden


def test_token_example_validates():
    schema = _load(CL / "tenant-context-token.v1.schema.json")
    Draft202012Validator.check_schema(schema)
    example = _load(CL / "examples" / "tenant-context-token.decoded.json")
    assert not list(Draft202012Validator(schema).iter_errors(example))


def test_issued_token_matches_schema():
    import asyncio

    from app.mcp_client.token_issuer import TenantTokenIssuer
    from app.tenancy.context import TenantContext
    from app.tenancy.models import Tenant
    from tests.tenancy.cross_tenant_tools import LocalSigner

    ctx = TenantContext.system_for(Tenant(tenant_id="t-umkm-alpha", display_name="a"))
    token = asyncio.run(TenantTokenIssuer(LocalSigner()).token(ctx, "r-01JRUNAAAAAAAAAAAAAAAA01"))
    header_b64, claims_b64, _ = token.split(".")

    def part(value: str) -> dict:
        return json.loads(base64.urlsafe_b64decode(value + "=" * (-len(value) % 4)))

    decoded = {"header": part(header_b64), "claims": part(claims_b64)}
    schema = _load(CL / "tenant-context-token.v1.schema.json")
    assert not list(Draft202012Validator(schema).iter_errors(decoded))
    assert decoded["claims"]["exp"] - decoded["claims"]["iat"] <= 300


@pytest.mark.parametrize(
    ("example", "tool"),
    [
        ("find_similar_assets.output.json", "find_similar_assets"),
        ("list_campaigns.output.json", "list_campaigns"),
        ("save_asset.output.json", "save_asset"),
        ("save_asset.refused-connection.output.json", "save_asset"),
    ],
)
def test_tool_output_examples_validate(example, tool):
    schema = _load(MCP / f"{tool}.json")["outputSchema"]
    assert not list(Draft202012Validator(schema).iter_errors(_load(CL / "examples" / example)))


def test_final_asset_schema_is_valid():
    Draft202012Validator.check_schema(_load(CL / "final-asset.v1.schema.json"))


def test_internal_snapshot_matches_routes():
    from app.api.internal.tools import router

    snapshot = _load(REPO / "contracts" / "openapi" / "internal-tools.snapshot.json")
    routes = {getattr(r, "path", "") for r in router.routes}
    assert routes == set(snapshot["paths"])


def test_public_snapshot_has_campaign_library_paths():
    snapshot = _load(REPO / "contracts" / "openapi" / "api.snapshot.json")
    for path in (
        "/api/v1/campaign-library/campaigns",
        "/api/v1/campaign-library/campaigns/{campaignId}",
        "/api/v1/campaign-library/similar",
        "/api/v1/campaign-library/style-memory/preview",
    ):
        assert path in snapshot["paths"]
    assert not any(p.startswith("/internal/") for p in snapshot["paths"])


def test_brief_and_event_patches_merged():
    brief = _load(REPO / "contracts" / "campaign" / "campaign-brief.v1.schema.json")
    assert {"styleReferenceAssetIds", "styleMemory"} <= set(brief["properties"])
    events = _load(REPO / "contracts" / "events" / "run-event.v1.schema.json")
    assert "campaign.style_refs_selected" in events["properties"]["type"]["enum"]
    example = _load(
        REPO / "contracts" / "events" / "examples" / "campaign.style_refs_selected.json"
    )
    assert not list(Draft202012Validator(events).iter_errors(example))
