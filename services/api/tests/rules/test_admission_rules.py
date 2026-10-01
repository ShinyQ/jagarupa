"""T027, T028, T020: the pre-check route returns PrecheckResultV8 from the packs; admission refuses
BLOCKER findings, requires a valid `majorConfirmations` reason per open MAJOR fingerprint and never
lets a BLOCKER be confirmed; a run pins its rule set (`run_rules_snapshot`), emits
`rules.resolved`, records pack versions and attaches disclaimers and directives to the copy; a
store that cannot load refuses with RULES_UNAVAILABLE; the 004 resolve reports resolved packs."""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import date

import pytest

from app.campaign import hooks
from tests.campaign.conftest import (
    TENANT_A,
    CampaignEnv,
    build_campaign_env,
    run_events,
    start_campaign,
    validate_event,
    wait_gate,
)
from tests.conftest import wait_terminal
from tests.doubles import ScriptedAdapter
from tests.rules.doubles import store_for

TODAY = date(2026, 10, 1)


@pytest.fixture
async def rules_env() -> AsyncIterator[CampaignEnv]:
    hooks.reset()
    ScriptedAdapter.scripts, ScriptedAdapter.calls = {}, []
    cenv = await build_campaign_env(rules_store=store_for())
    cenv.env.services.rules.today = lambda: TODAY
    yield cenv
    await cenv.env.services.runs.shutdown()
    hooks.reset()
    ScriptedAdapter.scripts, ScriptedAdapter.calls = {}, []


def campaign_runs(cenv: CampaignEnv) -> list[dict]:
    return [r for r in cenv.env.runs.runs.values() if r.get("kind") == "campaign"]


async def _precheck(cenv: CampaignEnv, **extra):
    body = {"goal": "promo", "channels": ["ig_feed_4x5"], "languages": ["id"]}
    body.update(extra)
    async with cenv.client() as client:
        return await client.post("/api/v1/campaigns/precheck", json=body)


async def _start(cenv: CampaignEnv, **brief):
    async with cenv.client() as client:
        return await client.post(
            "/api/v1/runs", json={"kind": "campaign", "input": cenv.brief(**brief)}
        )


async def test_precheck_route_v8(rules_env):
    res = await _precheck(rules_env, claims=["menyembuhkan asam urat", "handmade"])
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["canStart"] is False and body["adviceLabel"] is True
    assert {"global/uupk-id", "reg/halal-id"} <= {p["packId"] for p in body["packVersions"]}
    assert len(body["rulesFingerprint"]) == 16
    blocker = next(f for f in body["findings"] if f["ruleId"] == "BPOM-FOOD-01")
    assert (
        blocker["evidence"]["quote"].startswith("menyembuhkan") and blocker["field"] == "claims[0]"
    )
    major = next(f for f in body["findings"] if f["ruleId"] == "UUPK-03")
    assert body["confirmRequired"] == ["UUPK-03"]
    assert body["confirmRequiredFingerprints"] == [major["fingerprint"]]
    assert "claim_verified_by_seller" in major["confirmReasonIds"]


async def test_admission_blocker_and_major_confirmations(rules_env):
    cenv = rules_env
    res = await _start(cenv, claims=["bikin langsing"])
    assert res.status_code == 422
    error = res.json()["error"]
    assert error["code"] == "CLAIM_BLOCKED"
    assert error["details"]["findings"][0]["ruleId"] == "BPOM-FOOD-01"
    blocker_fp = error["details"]["fingerprints"][0]

    confirm_blocker = [
        {"ruleId": "BPOM-FOOD-01", "findingFingerprint": blocker_fp, "reasonId": "other",
         "reasonText": "Sudah dicek oleh ahli gizi kami."}
    ]  # fmt: skip
    res = await _start(cenv, claims=["bikin langsing"], majorConfirmations=confirm_blocker)
    assert res.json()["error"]["code"] == "RULE_NOT_OVERRIDABLE"
    assert res.json()["error"]["details"] == {"ruleId": "BPOM-FOOD-01", "severity": "BLOCKER"}

    res = await _start(cenv, claims=["handmade"], confirmedMajorRuleIds=["UUPK-03"])
    error = res.json()["error"]
    assert error["code"] == "CLAIM_CONFIRMATION_REQUIRED" and error["details"]["ruleIds"] == [
        "UUPK-03"
    ]
    fingerprint = error["details"]["fingerprints"][0]

    def confirm(reason: str, text: str | None = None) -> list[dict]:
        item = {"ruleId": "UUPK-03", "findingFingerprint": fingerprint, "reasonId": reason}
        if text:
            item["reasonText"] = text
        return [item]

    for bad in (confirm("not_offered"), confirm("other")):
        res = await _start(cenv, claims=["handmade"], majorConfirmations=bad)
        assert res.json()["error"]["code"] == "CONFIRMATION_REASON_INVALID"
    assert not campaign_runs(cenv)

    res = await _start(
        cenv, claims=["handmade"], majorConfirmations=confirm("claim_verified_by_seller")
    )
    assert res.status_code == 202, res.text
    run = cenv.env.runs.runs[(TENANT_A, res.json()["runId"])]
    recorded = run["campaign"]["claimConfirmations"]
    assert recorded[0]["findingFingerprint"] == fingerprint
    assert recorded[0]["reasonId"] == "claim_verified_by_seller"
    assert "reasonText" not in recorded[0]
    rules = run["campaign"]["rules"]
    assert rules["rulesFingerprint"] and rules["packVersions"]


async def test_run_pins_rules_and_attaches_copy_rules(rules_env):
    cenv = rules_env
    run_id = await start_campaign(cenv)
    gate = await wait_gate(cenv, run_id)
    gate.submit(gate.candidate_ids[0], "u-alpha")
    run = await wait_terminal(cenv.env, TENANT_A, run_id, timeout=30)
    assert run["state"] == "succeeded", run
    events = run_events(cenv, run_id)
    resolved = [e for e in events if e["type"] == "rules.resolved"]
    assert len(resolved) == 1
    validate_event(resolved[0])
    snapshot = cenv.repo.docs[(TENANT_A, f"rrs-{run_id}")]
    assert snapshot["type"] == "run_rules_snapshot"
    assert snapshot["summary"]["fingerprint"] == resolved[0]["data"]["fingerprint"]
    assert run["campaign"]["rules"]["snapshotId"] == f"rrs-{run_id}"
    copy = cenv.repo.of(TENANT_A, "campaign_copy")[0]
    assert {d["disclaimerId"] for d in copy["disclaimers"]} == {"UL-01"}
    assert copy["disclaimers"][0]["text"] == "Dibuat dengan AI"
    assert {d["type"] for d in copy["directives"]} >= {"ai_label"}
    audit = [a for a in cenv.env.audit.entries if a["action"] == "campaign.run_completed"][0]
    assert audit["after"]["rulesFingerprint"] == snapshot["summary"]["fingerprint"]
    assert audit["after"]["packVersions"]


async def test_store_unavailable_fails_closed():
    hooks.reset()
    store = store_for()
    store.repo.fail = True
    cenv = await build_campaign_env(rules_store=store)
    try:
        res = await _precheck(cenv, claims=["renyah"])
        assert res.status_code == 503 and res.json()["error"]["code"] == "RULES_UNAVAILABLE"
        res = await _start(cenv)
        assert res.status_code == 503 and res.json()["error"]["code"] == "RULES_UNAVAILABLE"
        assert not campaign_runs(cenv)
    finally:
        await cenv.env.services.runs.shutdown()
        hooks.reset()


async def test_brand_resolve_reports_pack_versions(rules_env):
    services = rules_env.env.services
    await services.rules_store.ensure_loaded()
    resolved = await services.brand.resolve(rules_env.ctx())
    refs = {r["packId"]: r for r in resolved["rules_packs"]}
    assert refs["global/uupk-id"]["resolved"] is True and refs["global/uupk-id"]["version"] == 2
    assert refs["reg/halal-id"]["resolved"] is True
    channel = [r for r in refs.values() if r["packId"].startswith("channel/")]
    assert channel and all(r["resolved"] is False for r in channel)


async def test_pack_reason_requiring_text(rules_env):
    """HAL-05 `product_exempt` (pack `requiresText`) needs reasonText; the finding says so."""
    from datetime import date as _date

    cenv = rules_env
    cenv.env.services.rules.today = lambda: _date(2026, 10, 20)
    res = await _precheck(cenv, productSkuClusterId=cenv.products[TENANT_A]["sku"])
    hal05 = next(f for f in res.json()["findings"] if f["ruleId"] == "HAL-05")
    assert hal05["severity"] == "MAJOR"
    assert set(hal05["confirmReasonsRequiringText"]) == {"product_exempt", "other"}
    base = {"ruleId": "HAL-05", "findingFingerprint": hal05["fingerprint"]}
    res = await _start(cenv, majorConfirmations=[{**base, "reasonId": "product_exempt"}])
    assert res.json()["error"]["code"] == "CONFIRMATION_REASON_INVALID"
    text = "Produk kami keripik tanpa bahan hewani, sudah dicek."
    res = await _start(
        cenv, majorConfirmations=[{**base, "reasonId": "product_exempt", "reasonText": text}]
    )
    assert res.status_code == 202, res.text
