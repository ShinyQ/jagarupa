"""T049 (US5, FR-046 to FR-051, FR-066): MAJOR confirmations are recorded with a reason at run
start and standalone, owner only, idempotent per (run, fingerprint), always `final`, audited
without the reason text; BLOCKER, MINOR and INFO findings are never confirmable; a changed finding
supersedes the old confirmation; demo sessions cannot confirm outside run start."""

from __future__ import annotations

import copy
import json
from collections.abc import AsyncIterator
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from app.campaign import hooks
from app.core.errors import JrError
from app.rules.confirmations import (
    DOC_TYPE,
    ConfirmationService,
    confirmation_id,
    validate_reason,
)
from app.rules.views import RulesViews
from tests.campaign.conftest import TENANT_A, CampaignEnv, build_campaign_env, wait_for
from tests.conftest import demo_client
from tests.doubles import ScriptedAdapter
from tests.rules.doubles import store_for

TODAY = date(2026, 10, 1)
CONTRACTS = Path(__file__).resolve().parents[4] / "contracts" / "rules"
REASON = "claim_verified_by_seller"


def schema(name: str) -> Draft202012Validator:
    return Draft202012Validator(json.loads((CONTRACTS / name).read_text(encoding="utf-8")))


CONFIRMATION = schema("rule-confirmation.v1.schema.json")
FINDING = schema("rule-finding.v1.schema.json")
RESOLVED = schema("resolved-rules.v1.schema.json")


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


async def precheck(cenv: CampaignEnv, claims: list[str]) -> dict:
    body = {"goal": "promo", "channels": ["ig_feed_4x5"], "languages": ["id"], "claims": claims}
    async with cenv.client() as client:
        res = await client.post("/api/v1/campaigns/precheck", json=body)
    assert res.status_code == 200, res.text
    return res.json()


async def start_confirmed(cenv: CampaignEnv) -> tuple[str, dict]:
    found = await precheck(cenv, ["handmade"])
    major = next(f for f in found["findings"] if f["ruleId"] == "UUPK-03")
    confirm = {"ruleId": "UUPK-03", "findingFingerprint": major["fingerprint"], "reasonId": REASON}
    async with cenv.client() as client:
        res = await client.post(
            "/api/v1/runs",
            json={
                "kind": "campaign",
                "input": cenv.brief(claims=["handmade"], majorConfirmations=[confirm]),
            },
        )
    assert res.status_code == 202, res.text
    run_id = res.json()["runId"]
    await wait_for(lambda: (TENANT_A, f"rrs-{run_id}") in cenv.repo.docs)
    return run_id, major


def confirmations(cenv: CampaignEnv) -> list[dict]:
    return cenv.repo.of(TENANT_A, DOC_TYPE)


def audit_entries(cenv: CampaignEnv) -> list[dict]:
    return [a for a in cenv.env.audit.entries if a["action"] == "rules.major_confirmed"]


def copy_findings(major: dict) -> dict[str, dict]:
    """A MAJOR, a BLOCKER and a MINOR copy finding derived from a real pre-check finding."""
    out = {}
    for severity, fp in (("MAJOR", "a1" * 8), ("BLOCKER", "b2" * 8), ("MINOR", "c3" * 8)):
        f = copy.deepcopy(major)
        f.update(severity=severity, fingerprint=fp, field="copy.id.caption")
        f["confirmable"] = severity == "MAJOR"
        if severity != "MAJOR":
            f.pop("confirmReasonIds", None)
            f["ruleId"] = {"BLOCKER": "BPOM-FOOD-01", "MINOR": "EPI-01"}[severity]
        out[severity] = f
    return out


async def put_copy(cenv: CampaignEnv, run_id: str, findings: list[dict]) -> None:
    await cenv.repo.put_doc(
        cenv.ctx(),
        {
            "id": "copy-01TESTCOPY0001",
            "type": "campaign_copy",
            "runId": run_id,
            "ruleFindings": findings,
        },
    )


async def post_confirm(cenv: CampaignEnv, run_id: str, **body) -> tuple[int, dict]:
    async with cenv.client() as client:
        res = await client.post(f"/api/v1/runs/{run_id}/rules/confirmations", json=body)
    return res.status_code, res.json()


async def get_rules(cenv: CampaignEnv, run_id: str, tenant: str = TENANT_A) -> tuple[int, dict]:
    async with cenv.client(tenant) as client:
        res = await client.get(f"/api/v1/runs/{run_id}/rules")
    return res.status_code, res.json()


async def test_precheck_confirmation_is_recorded_at_run_start(rules_env):
    cenv = rules_env
    run_id, major = await start_confirmed(cenv)
    [doc] = confirmations(cenv)
    assert doc["id"] == confirmation_id(run_id, major["fingerprint"])
    assert doc["stage"] == "precheck" and doc["status"] == "final"
    assert doc["confirmedRole"] == "owner" and doc["confirmedBy"] == "u-alpha"
    assert doc["packId"] == major["packId"] and doc["verified"] is False
    [entry] = audit_entries(cenv)
    assert entry["after"] == {
        "runId": run_id,
        "ruleId": "UUPK-03",
        "packId": major["packId"],
        "packVersion": major["packVersion"],
        "reasonId": REASON,
        "status": "final",
    }

    status, body = await get_rules(cenv, run_id)
    assert status == 200, body
    assert RESOLVED.is_valid(body["resolved"]), list(RESOLVED.iter_errors(body["resolved"]))
    assert body["openMajor"] == [] and body["adviceLabel"] is True
    [conf] = body["confirmations"]
    assert CONFIRMATION.is_valid(conf) and "superseded" not in conf and "tenantId" not in conf
    pre = [i for i in body["findings"] if i["stage"] == "precheck"]
    majors = [i for i in pre if i["finding"]["severity"] == "MAJOR"]
    assert [i["finding"]["ruleId"] for i in majors] == ["UUPK-03"]
    assert all(i["finding"]["severity"] in ("MINOR", "INFO") for i in pre if i not in majors)
    assert majors[0]["finding"]["confirmation"] == {
        "confirmationId": conf["confirmationId"],
        "status": "final",
    }
    for item in body["findings"]:
        assert FINDING.is_valid(item["finding"]), list(FINDING.iter_errors(item["finding"]))


async def test_standalone_confirmation_rules(rules_env):
    cenv = rules_env
    run_id, major = await start_confirmed(cenv)
    made = copy_findings(major)
    await put_copy(cenv, run_id, list(made.values()))
    _, body = await get_rules(cenv, run_id)
    assert [f["fingerprint"] for f in body["openMajor"]] == [made["MAJOR"]["fingerprint"]]

    for sev in ("BLOCKER", "MINOR"):
        f = made[sev]
        status, err = await post_confirm(
            cenv, run_id, ruleId=f["ruleId"], findingFingerprint=f["fingerprint"], reasonId="other",
            reasonText="Sudah dicek oleh tim kami.",
        )  # fmt: skip
        assert status == 409 and err["error"]["code"] == "RULE_NOT_OVERRIDABLE"
        assert err["error"]["details"] == {"ruleId": f["ruleId"], "severity": sev}
    # A BLOCKER rule of the pinned set is refused even with an unknown fingerprint.
    status, err = await post_confirm(
        cenv, run_id, ruleId="BPOM-FOOD-01", findingFingerprint="d4" * 8, reasonId="other",
        reasonText="Sudah dicek oleh tim kami.",
    )  # fmt: skip
    assert status == 409 and err["error"]["code"] == "RULE_NOT_OVERRIDABLE"
    status, err = await post_confirm(
        cenv, run_id, ruleId="UUPK-03", findingFingerprint="e5" * 8, reasonId=REASON
    )
    assert status == 409 and err["error"]["code"] == "FINDING_NOT_OPEN"

    fp = made["MAJOR"]["fingerprint"]
    for bad in ({"reasonId": "not_offered"}, {"reasonId": "other"}):
        status, err = await post_confirm(
            cenv, run_id, ruleId="UUPK-03", findingFingerprint=fp, **bad
        )
        assert status == 422 and err["error"]["code"] == "CONFIRMATION_REASON_INVALID"
    assert len(confirmations(cenv)) == 1 and len(audit_entries(cenv)) == 1

    status, first = await post_confirm(
        cenv, run_id, ruleId="UUPK-03", findingFingerprint=fp, reasonId="other",
        reasonText="Klaim sudah dicek dengan pemasok.",
    )  # fmt: skip
    assert status == 201, first
    assert CONFIRMATION.is_valid(first) and first["stage"] == "copy"
    assert first["status"] == "final" and first["reasonText"] == "Klaim sudah dicek dengan pemasok."
    status, again = await post_confirm(
        cenv, run_id, ruleId="UUPK-03", findingFingerprint=fp, reasonId=REASON
    )
    assert status == 201 and again == first
    assert len(confirmations(cenv)) == 2 and len(audit_entries(cenv)) == 2
    assert "reasonText" not in json.dumps(audit_entries(cenv))
    assert "pemasok" not in json.dumps(cenv.env.audit.entries)

    _, body = await get_rules(cenv, run_id)
    assert body["openMajor"] == []
    assert {c["stage"] for c in body["confirmations"]} == {"precheck", "copy"}


async def test_changed_finding_supersedes_old_confirmation(rules_env):
    cenv = rules_env
    run_id, major = await start_confirmed(cenv)
    made = copy_findings(major)
    await put_copy(cenv, run_id, [made["MAJOR"]])
    fp_old = made["MAJOR"]["fingerprint"]
    status, _ = await post_confirm(
        cenv, run_id, ruleId="UUPK-03", findingFingerprint=fp_old, reasonId=REASON
    )
    assert status == 201
    changed = {**made["MAJOR"], "fingerprint": "f6" * 8}
    await put_copy(cenv, run_id, [changed])
    _, body = await get_rules(cenv, run_id)
    assert [f["fingerprint"] for f in body["openMajor"]] == ["f6" * 8]
    status, _ = await post_confirm(
        cenv, run_id, ruleId="UUPK-03", findingFingerprint="f6" * 8, reasonId=REASON
    )
    assert status == 201
    stored = {d["findingFingerprint"]: d for d in confirmations(cenv)}
    assert stored[fp_old]["superseded"] is True and stored["f6" * 8]["superseded"] is False
    _, body = await get_rules(cenv, run_id)
    assert fp_old not in {c["findingFingerprint"] for c in body["confirmations"]}
    assert body["openMajor"] == []


async def test_demo_and_role_refusals(rules_env):
    cenv = rules_env
    run_id, major = await start_confirmed(cenv)
    async with demo_client(cenv.env) as client:
        res = await client.post(
            f"/api/v1/runs/{run_id}/rules/confirmations",
            json={"ruleId": "UUPK-03", "findingFingerprint": "a1" * 8, "reasonId": REASON},
        )
    assert res.status_code == 403 and res.json()["error"]["code"] == "DEMO_READ_ONLY"

    views = RulesViews.from_services(cenv.env.services)
    guest = replace(cenv.ctx(), roles=(), permissions=frozenset())
    with pytest.raises(JrError) as err:
        await views.confirm(guest, run_id, "UUPK-03", major["fingerprint"], REASON, None)
    assert err.value.code == "ROLE_FORBIDDEN"
    service = ConfirmationService(cenv.repo, None)
    with pytest.raises(JrError) as err:
        await service.create(guest, run_id, "copy", major, REASON, None)
    assert err.value.code == "ROLE_FORBIDDEN"


@pytest.mark.parametrize(
    ("reason_id", "text", "ok"),
    [
        ("claim_verified_by_seller", None, True),
        ("other", "x" * 10, True),
        ("other", "x" * 300, True),
        ("other", "x" * 9, False),
        ("other", "x" * 301, False),
        ("other", "   ", False),
        ("unknown_reason", None, False),
        ("exempt", None, False),
        ("exempt", "Produk kami dikecualikan.", True),
    ],
)
def test_reason_validation(reason_id, text, ok):
    finding = {"ruleId": "HAL-05", "confirmReasonIds": ["claim_verified_by_seller", "exempt"]}
    if ok:
        validate_reason(finding, reason_id, text, {"exempt"})
        return
    with pytest.raises(JrError) as err:
        validate_reason(finding, reason_id, text, {"exempt"})
    assert err.value.code == "CONFIRMATION_REASON_INVALID"
    assert err.value.details == {"ruleId": "HAL-05", "reasonId": reason_id}
