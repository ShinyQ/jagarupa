"""T057 (FR-064, FR-065, SC-011): tenant A cannot read tenant B's tenant or brand packs, pack
versions, resolved snapshots, run rules or confirmations, and cannot confirm findings of B's runs;
every such request looks exactly like a nonexistent resource. Playbook retrieval carries no tenant
identifiers and the "Tanya aturan" agent never gets the 011 `jagarupa_campaigns` tool approved."""

from __future__ import annotations

import copy
import json
from collections.abc import AsyncIterator
from datetime import date
from types import SimpleNamespace

import pytest

from app.campaign import hooks
from app.core.errors import JrError
from app.guardrails.input_gate import AllowAllGate
from app.rules.confirmations import DOC_TYPE, ConfirmationService
from app.rules.playbook.ask.service import AskService, PlaybookAskRequest
from app.rules.store import local_pack_bodies
from app.rules.views import RulesViews
from tests.campaign.conftest import TENANT_A, TENANT_B, CampaignEnv, build_campaign_env
from tests.conftest import USER_A, USER_B
from tests.doubles import MemUsageRepository, ScriptedAdapter
from tests.rules.doubles import store_for
from tests.rules.playbook_doubles import FakeAgent, FakeKb, fixture, make_retriever
from tests.rules.test_confirmations import REASON, copy_findings, put_copy, start_confirmed

TODAY = date(2026, 10, 1)
BRAND_B = "b-BRAVOBRAND01"


def other_tenant_packs() -> list[dict]:
    """A tenant pack and a brand pack bound to tenant B (tighten-only extensions)."""
    busari = next(b for b in local_pack_bodies() if b["packId"] == "tenant/t-umkm-busari")
    tenant = copy.deepcopy(busari)
    tenant.update(packId=f"tenant/{TENANT_B}", binding={"tenantId": TENANT_B})
    tenant["title"] = {"id": "Aturan toko Bravo", "en": "Bravo shop rules"}
    brand = copy.deepcopy(tenant)
    brand.update(
        packId="brand/bravo-house",
        layer="brand",
        binding={"tenantId": TENANT_B, "brandId": BRAND_B},
    )
    brand["ruleExtensions"] = [{"ruleId": "EPI-01", "addTerms": ["terenak se-kota"]}]
    return [tenant, brand]


@pytest.fixture
async def cenv() -> AsyncIterator[CampaignEnv]:
    hooks.reset()
    ScriptedAdapter.scripts, ScriptedAdapter.calls = {}, []
    built = await build_campaign_env(
        rules_store=store_for([*local_pack_bodies(), *other_tenant_packs()])
    )
    built.env.services.rules.today = lambda: TODAY
    yield built
    await built.env.services.runs.shutdown()
    hooks.reset()
    ScriptedAdapter.scripts, ScriptedAdapter.calls = {}, []


async def get(cenv: CampaignEnv, tenant: str, path: str):
    async with cenv.client(tenant) as client:
        return await client.get(path)


def envelope(res) -> tuple[int, str, dict]:
    error = res.json()["error"]
    return res.status_code, error["code"], error.get("details") or {}


async def test_tenant_and_brand_packs_look_nonexistent_to_other_tenants(cenv):
    missing = await get(cenv, TENANT_A, "/api/v1/rules/packs/tenant/t-umkm-nobody/versions")
    assert envelope(missing) == (404, "PACK_NOT_FOUND", {})
    for path in (
        f"/api/v1/rules/packs/tenant/{TENANT_B}/versions",
        f"/api/v1/rules/packs/tenant/{TENANT_B}/versions/1",
        "/api/v1/rules/packs/brand/bravo-house/versions",
        "/api/v1/rules/packs/brand/bravo-house/versions/1",
        "/api/v1/rules/packs/tenant/t-umkm-busari/versions/1",
    ):
        res = await get(cenv, TENANT_A, path)
        assert envelope(res) == envelope(missing), path
        assert TENANT_B not in res.text and "bravo" not in res.text

    own = await get(cenv, TENANT_B, f"/api/v1/rules/packs/tenant/{TENANT_B}/versions")
    assert own.status_code == 200 and own.json()["versions"][0]["version"] == 1
    view = await get(cenv, TENANT_B, "/api/v1/rules/packs/brand/bravo-house/versions/1")
    assert view.status_code == 200 and view.json()["layer"] == "brand"
    assert "binding" not in view.text and BRAND_B not in view.text
    missing_version = await get(cenv, TENANT_B, "/api/v1/rules/packs/brand/bravo-house/versions/9")
    assert envelope(missing_version) == (404, "PACK_NOT_FOUND", {})

    for tenant in (TENANT_A, TENANT_B):
        platform = await get(cenv, tenant, "/api/v1/rules/packs/global/uupk-id/versions/1")
        assert platform.status_code == 200 and platform.json()["rules"]


async def test_active_rules_only_list_own_packs(cenv):
    a = await get(cenv, TENANT_A, "/api/v1/rules/active")
    b = await get(cenv, TENANT_B, "/api/v1/rules/active")
    assert a.status_code == 200 and b.status_code == 200, (a.text, b.text)
    a_ids = {p["packId"] for p in a.json()["packs"]}
    b_ids = {p["packId"] for p in b.json()["packs"]}
    assert f"tenant/{TENANT_B}" in b_ids
    assert not {p for p in a_ids if p.startswith(("tenant/", "brand/"))}
    assert "t-umkm" not in json.dumps(a.json()) and "tenantId" not in a.text
    res = await get(cenv, TENANT_A, f"/api/v1/rules/active?brandId={BRAND_B}")
    assert envelope(res) == (404, "NOT_FOUND", {})


async def test_run_rules_snapshots_and_confirmations_of_other_tenants(cenv):
    run_id, major = await start_confirmed(cenv)
    await put_copy(cenv, run_id, [copy_findings(major)["MAJOR"]])
    missing_run = "r-01NOTAREALRUN000000000000"
    missing = await get(cenv, TENANT_B, f"/api/v1/runs/{missing_run}/rules")
    assert envelope(missing) == (404, "NOT_FOUND", {})
    res = await get(cenv, TENANT_B, f"/api/v1/runs/{run_id}/rules")
    assert envelope(res) == envelope(missing)

    body = {"ruleId": "UUPK-03", "findingFingerprint": "a1" * 8, "reasonId": REASON}
    async with cenv.client(TENANT_B) as client:
        res = await client.post(f"/api/v1/runs/{run_id}/rules/confirmations", json=body)
        gone = await client.post(f"/api/v1/runs/{missing_run}/rules/confirmations", json=body)
    assert envelope(res) == envelope(gone) == (404, "NOT_FOUND", {})

    ctx_b = cenv.ctx(TENANT_B)
    assert await cenv.repo.get_doc(ctx_b, f"rrs-{run_id}", "run_rules_snapshot") is None
    assert await ConfirmationService(cenv.repo).list(ctx_b, run_id, include_superseded=True) == []
    assert await ConfirmationService(cenv.repo).get(ctx_b, run_id, major["fingerprint"]) is None
    views = RulesViews.from_services(cenv.env.services)
    with pytest.raises(JrError) as err:
        await views.confirm(ctx_b, run_id, "UUPK-03", "a1" * 8, REASON, None)
    assert err.value.code == "NOT_FOUND"
    with pytest.raises(JrError) as err:
        await views.run_rules(ctx_b, run_id)
    assert err.value.code == "NOT_FOUND"

    assert cenv.repo.of(TENANT_B, DOC_TYPE) == []
    assert len(cenv.repo.of(TENANT_A, DOC_TYPE)) == 1
    b_audit = [a for a in cenv.env.audit.entries if a["tenantId"] == TENANT_B]
    assert not [a for a in b_audit if a["action"] == "rules.major_confirmed"]
    # The owner still sees the open finding and the confirmation.
    own = await get(cenv, TENANT_A, f"/api/v1/runs/{run_id}/rules")
    assert own.status_code == 200 and len(own.json()["openMajor"]) == 1


async def test_playbook_queries_carry_no_tenant_identifiers():
    kb = FakeKb()
    retriever = make_retriever(kb)
    ctx = SimpleNamespace(tenant_id=TENANT_A, user_id=USER_A)
    findings = [{"ruleId": "BPOM-FOOD-01", "evidence": {"quote": "menyembuhkan"}}]
    await retriever.guidance_for_findings(ctx, findings, "precheck")
    await retriever.retrieve("Apa aturan logo halal?", "low")
    blob = json.dumps(kb.bodies)
    assert kb.bodies
    for secret in (TENANT_A, USER_A, "t-umkm", "u-alpha", "menyembuhkan"):
        assert secret not in blob


@pytest.mark.parametrize("user", [(TENANT_A, USER_A), (TENANT_B, USER_B)])
async def test_campaign_tool_approval_is_refused(user):
    agent = FakeAgent(fixture("agent_streams.json")["approval"])
    svc = AskService(
        retriever=make_retriever(FakeKb(fixture("retrieve_low.json"))),
        gate=AllowAllGate(),
        usage=MemUsageRepository(),
        agent=agent,
        composer=None,
    )
    ctx = SimpleNamespace(tenant_id=user[0], user_id=user[1])
    req = PlaybookAskRequest(
        question="Boleh pakai logo halal?", history=[], locale="id", ruleId=None
    )
    plan = await svc.admit(ctx, req)
    events = [e async for e in svc.stream(ctx, plan)]
    refused = [e["data"]["tool"] for e in events if e["data"].get("toolStatus") == "refused"]
    assert "jagarupa_campaigns" in refused
    replies = [i for i in agent.inputs[1] if i.get("type") == "mcp_approval_response"]
    assert replies and not any(r["approve"] for r in replies)
    for sent in agent.inputs:
        assert user[0] not in json.dumps(sent) and user[1] not in json.dumps(sent)
