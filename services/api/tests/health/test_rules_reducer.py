"""T043: rules table and occurrences (dedupe per run, fixed in post is not a final violation,
seller confirmations, BLOCKER never confirmed, links, RULE_NOT_FOUND)."""

from __future__ import annotations

from app.health.reducers.rules import occurrences, rule_rows
from tests.conftest import TENANT_A
from tests.health.env import PERIOD, validate


def _run(run_id: str, confirmations: list[dict] | None = None) -> dict:
    return {
        "id": run_id,
        "kind": "campaign",
        "state": "succeeded",
        "createdAt": "2026-09-10T00:00:00Z",
        "image": {"servedEngine": "gpt-image-2"},
        "campaign": {"claimConfirmations": confirmations or []},
    }


def _verdict(run_id: str, stage: str, findings: list[dict], at: str) -> dict:
    return {
        "runId": run_id,
        "stage": stage,
        "subjectId": f"ca-{run_id}",
        "createdAt": at,
        "verdict": {"findings": findings},
    }


def test_dedupe_keeps_final_stage_per_run():
    runs = [_run("r-1")]
    verdicts = [
        _verdict(
            "r-1", "in_loop", [{"ruleId": "PROD-01", "severity": "MAJOR"}], "2026-09-10T00:01Z"
        ),
        _verdict(
            "r-1",
            "final",
            [{"ruleId": "PROD-01", "severity": "MAJOR", "status": "fixed_in_post"}],
            "2026-09-10T00:02Z",
        ),
    ]
    occs = occurrences(runs, verdicts, [])
    assert len(occs) == 1 and occs[0].stage == "final" and occs[0].status == "fixed_in_post"
    row = rule_rows(occs, [])[0]
    assert row.occurrences == 1 and row.fixedInPostShare == 1.0 and row.delta == 1


def test_confirmations_never_blocker():
    runs = [_run("r-1", [{"ruleId": "HAL-02", "at": "2026-09-10T00:00Z"}])]
    confirmations = [{"runId": "r-1", "ruleId": "HAL-09", "severity": "BLOCKER"}]
    occs = occurrences(runs, [], confirmations)
    assert [(o.rule_id, o.status, o.stage) for o in occs] == [("HAL-02", "confirmed", "precheck")]


async def test_rules_and_occurrences_api(henv):
    env, _ = henv
    async with env.client_for(TENANT_A) as client:
        rules = await client.get("/api/v1/brand-health/rules", params=PERIOD)
        occ = await client.get("/api/v1/brand-health/rules/SLP-C07/occurrences", params=PERIOD)
        prod = await client.get("/api/v1/brand-health/rules/PROD-01/occurrences", params=PERIOD)
        unknown = await client.get("/api/v1/brand-health/rules/ZZZ-99/occurrences", params=PERIOD)
        bad = await client.get("/api/v1/brand-health/rules/not-a-rule/occurrences")
        size = await client.get("/api/v1/brand-health/rules", params={"pageSize": 7})
    assert rules.status_code == 200
    body = rules.json()
    validate("RulePage", body)
    rows = {r["ruleId"]: r for r in body["items"]}
    assert [r["ruleId"] for r in body["items"]] == ["HAL-02", "PROD-01", "SLP-C07"]
    assert rows["HAL-02"]["confirmations"] == 1 and rows["HAL-02"]["severity"] == "MAJOR"
    assert rows["PROD-01"]["previousOccurrences"] == 1 and rows["PROD-01"]["delta"] == 0
    assert rows["PROD-01"]["packId"] == "umkm-food" and rows["PROD-01"]["packVersions"] == [3]
    assert rows["SLP-C07"]["fixedInPostShare"] == 1.0
    validate("OccurrencePage", occ.json())
    item = occ.json()["items"][0]
    assert item["runId"] == "r-A1" and item["composedAssetId"] == "ca-A1"
    assert item["auditRecordId"] == "aar-A1" and item["stage"] == "final"
    assert item["brandName"] == "Kopi Alpha" and item["status"] == "fixed_in_post"
    assert prod.json()["items"][0]["status"] == "open"
    assert prod.json()["items"][0]["composedAssetId"] == "ca-A2"
    assert unknown.status_code == 404 and unknown.json()["error"]["code"] == "RULE_NOT_FOUND"
    assert bad.status_code == 404 and bad.json()["error"]["code"] == "RULE_NOT_FOUND"
    assert size.status_code == 422
    assert "SECRET" not in rules.text + occ.text
