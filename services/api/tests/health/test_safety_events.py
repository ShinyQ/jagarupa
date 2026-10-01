"""T093 (FR-018): the safety events drill-down lists the deduplicated events with their run,
newest first, filtered by source and severity, paginated, tenant scoped and without text."""

from __future__ import annotations

from app.health.reducers.safety import (
    GUARDIAN,
    IMAGE,
    INPUT_GATE,
    safety,
    safety_event_records,
    safety_event_rows,
)
from tests.conftest import TENANT_A
from tests.health.doubles import assert_tenant_scoped
from tests.health.env import PERIOD, validate

URL = "/api/v1/brand-health/safety/events"
KW = {
    "image_actions": frozenset({"discarded", "needs_review"}),
    "gates": frozenset({"safety"}),
    "audit_actions": frozenset({"image.safety_discarded", "g1.blocked"}),
}


def _verdict(subject: str, severity: str, at: str) -> dict:
    return {
        "runId": "r-1",
        "subjectId": subject,
        "createdAt": at,
        "verdict": {"findings": [{"gate": "safety", "severity": severity, "ruleId": "SAF-01"}]},
    }


def test_rows_dedupe_and_carry_run_ids():
    generations = [
        {
            "id": "g-1",
            "runId": "r-1",
            "createdAt": "2026-09-10T00:00:10Z",
            "safety": {"action": "discarded", "worst": 4},
        }
    ]
    audit = [
        {
            "id": "a-1",
            "action": "image.safety_discarded",
            "createdAt": "2026-09-10T00:00:11Z",
            "after": {"runId": "r-1", "generationId": "g-1", "categories": {"Violence": 4}},
        },
        {"id": "a-2", "action": "g1.blocked", "createdAt": "2026-09-11T00:00:00Z", "after": {}},
    ]
    verdicts = [
        _verdict("ca-1", "MINOR", "2026-09-10T00:01:00Z"),
        _verdict("ca-1", "BLOCKER", "2026-09-10T00:02:00Z"),
    ]
    records = safety_event_records(generations, verdicts, audit, **KW)
    rows = safety_event_rows(records)
    assert rows == [
        {
            "occurredAt": "2026-09-11T00:00:00Z",
            "runId": None,
            "subjectId": "a-2",
            "source": INPUT_GATE,
            "severity": "BLOCKER",
        },
        {
            "occurredAt": "2026-09-10T00:01:00Z",
            "runId": "r-1",
            "subjectId": "ca-1",
            "source": GUARDIAN,
            "severity": "BLOCKER",
        },
        {
            "occurredAt": "2026-09-10T00:00:10Z",
            "runId": "r-1",
            "subjectId": "g-1",
            "source": IMAGE,
            "severity": "4",
        },
    ]
    assert safety(generations, verdicts, audit, **KW).total == len(rows)


async def test_safety_events_api(henv):
    env, sources = henv
    async with env.client_for(TENANT_A) as client:
        res = await client.get(URL, params=PERIOD)
        image = await client.get(URL, params={**PERIOD, "source": IMAGE})
        gate = await client.get(URL, params={**PERIOD, "severity": "BLOCKER"})
        paged = await client.get(URL, params={**PERIOD, "page": 2, "pageSize": 20})
        snapshot = await client.get("/api/v1/brand-health", params=PERIOD)
        bad_source = await client.get(URL, params={**PERIOD, "source": "other"})
        bad_size = await client.get(URL, params={**PERIOD, "pageSize": 30})
    assert res.status_code == 200, res.text
    body = res.json()
    validate("SafetyEventPage", body)
    assert body["total"] == snapshot.json()["safety"]["total"] == 2
    assert [(i["source"], i["runId"]) for i in body["items"]] == [
        (IMAGE, "r-A2"),
        (INPUT_GATE, None),
    ]
    assert [i["subjectId"] for i in image.json()["items"]] == ["g-A2c"]
    assert [i["source"] for i in gate.json()["items"]] == [INPUT_GATE]
    assert paged.json()["items"] == [] and paged.json()["total"] == 2
    assert bad_source.status_code == 422 and bad_size.status_code == 422
    for banned in ("reasonCode", "categories", "message", "brief"):
        assert banned not in res.text
    assert_tenant_scoped(sources, TENANT_A)
