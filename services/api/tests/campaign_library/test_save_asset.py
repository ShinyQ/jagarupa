"""T029 (FR-020, FR-021): `save_asset` never accepts or sets an approval; it is idempotent,
refuses ineligible composed assets and derives `reviewStatus` from the final gate."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.campaign_library.final_assets import derive_review, final_asset_id
from tests.conftest import TENANT_A
from tests.tenancy.cross_tenant_tools import FIXTURES, build_tool_env

A = FIXTURES[TENANT_A]
KEY = f"{A['run']}:{A['composed']}"
REPO = Path(__file__).resolve().parents[4]


@pytest.fixture
async def tools():
    built = await build_tool_env()
    yield built
    await built.env.services.runs.shutdown()


def _body(**extra):
    return {"composedAssetId": A["composed"], "idempotencyKey": KEY, **extra}


@pytest.mark.parametrize("extra", [{"approved": True}, {"status": "approved"}])
async def test_approval_arguments_refused(tools, extra):
    response = await tools.tool("save_asset", _body(**extra), run_id=A["run"])
    assert response.status_code == 422
    assert not [k for k in tools.repo.assets if k[1].startswith("fa-")]


async def test_saved_doc_is_never_approved_and_idempotent(tools):
    first = (await tools.tool("save_asset", _body(), run_id=A["run"])).json()
    second = (await tools.tool("save_asset", _body(), run_id=A["run"])).json()
    assert first["finalAssetId"] == second["finalAssetId"] == final_asset_id(KEY)
    assert first["version"] == second["version"] == 1
    assert first["reviewStatus"] == "ready_for_approval"
    doc = tools.repo.assets[(TENANT_A, first["finalAssetId"])]
    assert doc["approvalState"] == "pending_approval"
    assert "approved" not in doc
    actions = [e["action"] for e in tools.env.audit.entries]
    assert actions.count("final_asset.saved") == 1
    assert tools.search.upserts[-1]["kind"] == "final"


@pytest.mark.parametrize(
    "mutate",
    [
        lambda repo: repo.runs[(TENANT_A, A["composed"])].update(status="blocked"),
        lambda repo: repo.runs[(TENANT_A, A["composed"])].update(status="missing"),
        lambda repo: repo.runs[(TENANT_A, A["composed"])].update(finalVerdictRef=None),
        lambda repo: repo.runs[(TENANT_A, A["run"])].update(kind="campaign_replay"),
    ],
    ids=["blocked", "missing", "not-final-gated", "replay"],
)
async def test_ineligible_composed_assets_refused(tools, mutate):
    mutate(tools.repo)
    out = (await tools.tool("save_asset", _body(), run_id=A["run"])).json()
    assert out["errorCode"] == "NOT_ELIGIBLE" and out["reviewStatus"] == "none"


async def test_key_must_match_composed_asset(tools):
    body = _body(idempotencyKey=f"{A['run']}:ca-01JOTHERXXXXXXXXXXXXXX1")
    assert (await tools.tool("save_asset", body, run_id=A["run"])).json()["errorCode"] == "BAD_ARGS"


@pytest.mark.parametrize(
    ("verdict", "expected"),
    [
        ({"verdict": "pass", "findings": []}, "ready_for_approval"),
        (
            {"verdict": "pass", "findings": [{"ruleId": "BRD-1", "severity": "MAJOR"}]},
            "needs_review",
        ),
        ({"verdict": "pass", "findings": [{"ruleId": "X", "severity": "BLOCKER"}]}, "needs_review"),
        ({"verdict": "needs_review", "findings": []}, "needs_review"),
        ({"verdict": "not_evaluated", "findings": []}, "needs_review"),
        (None, "needs_review"),
    ],
)
def test_review_status_derivation(verdict, expected):
    review, _, _ = derive_review({"verdict": verdict} if verdict else None)
    assert review == expected


def test_no_approved_property_in_011_schemas():
    paths = [
        *sorted((REPO / "contracts" / "mcp").glob("*.json")),
        *sorted((REPO / "contracts" / "campaign-library").glob("*.schema.json")),
    ]

    def walk(node):
        if isinstance(node, dict):
            assert "approved" not in (node.get("properties") or {})
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    for path in paths:
        walk(json.loads(path.read_text(encoding="utf-8")))
    save = json.loads((REPO / "contracts" / "mcp" / "save_asset.json").read_text())
    assert "approved" not in save["outputSchema"]["properties"]["reviewStatus"]["enum"]


async def test_new_content_resets_approval_state(tools):
    ctx = tools.env.ctx(TENANT_A)
    services = tools.env.services
    first = await services.final_assets.save(ctx, A["composed"], KEY)
    await services.campaign_library.on_decision(ctx, A["composed"], A["run"], "approved")
    assert tools.repo.assets[(TENANT_A, first.doc["id"])]["approvalState"] == "approved"
    tools.repo.runs[(TENANT_A, A["composed"])]["file"]["contentHash"] = "h2"
    second = await services.final_assets.save(ctx, A["composed"], KEY)
    assert second.doc["version"] == 2
    assert tools.repo.assets[(TENANT_A, first.doc["id"])]["approvalState"] == "pending_approval"
