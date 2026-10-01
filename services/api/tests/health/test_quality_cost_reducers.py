"""T033: quality, refusals, safety, cost, credits, latency and value on the recorded fixtures
(expected values in tests/fixtures/health/README.md); responses validate against the frozen
schema and carry no tenant id."""

from __future__ import annotations

import pytest

from app.health.models import Fidelity
from app.health.reducers.percentiles import nearest_rank
from app.health.reducers.quality import fidelity
from tests.conftest import TENANT_A
from tests.health.env import PERIOD, validate


def _summary(body: dict) -> dict[str, dict]:
    return {m["metricId"]: m for m in body["summary"]}


async def test_tenant_snapshot_values(henv):
    env, _ = henv
    async with env.client_for(TENANT_A) as client:
        res = await client.get("/api/v1/brand-health", params=PERIOD)
    assert res.status_code == 200, res.text
    body = res.json()
    validate("TenantHealthSnapshot", body)
    assert "tenantId" not in res.text and TENANT_A not in res.text
    m = _summary(body)
    assert m["runs"]["value"] == 5 and m["runs"]["previous"] == 1 and m["runs"]["delta"] == 4
    assert m["first_pass"]["value"] == pytest.approx(0.6667) and m["first_pass"]["n"] == 3
    assert m["first_pass"]["smallN"] is True and m["first_pass"]["delta"] is None
    assert m["final"]["value"] == pytest.approx(0.6667) and m["final"]["target"] == 0.9
    assert m["avg_loops"]["value"] == pytest.approx(0.3333)
    assert m["rubric"]["value"] == 81.5 and m["slop"]["value"] == 74.75
    assert body["slopBands"] == {"below60": 0, "band60to74": 1, "pass75": 3}
    assert body["fidelity"] == {"rate": 0.6667, "n": 3, "excludedNonGenerated": 1}
    ref = body["refusals"]
    assert (ref["count"], ref["inputGate"], ref["precheck"], ref["n"]) == (2, 1, 1, 7)
    assert ref["rate"] == pytest.approx(0.2857)
    assert ref["topRules"] == [{"key": "HAL-01", "count": 1}]
    safety = body["safety"]
    assert safety["total"] == 2
    assert {c["key"]: c["count"] for c in safety["bySource"]} == {
        "image_content_safety": 1,
        "input_gate": 1,
    }
    cost = body["cost"]
    assert cost["runs"] == 5 and cost["incompleteRuns"] == 1
    assert cost["perRunUsd"] == pytest.approx(0.125) and cost["perRunIdr"] == 2238
    assert cost["totalUsd"] == pytest.approx(0.25) and cost["totalIdr"] == 4475
    assert cost["perAssetUsd"] == pytest.approx(0.083333) and cost["perAssetIdr"] == 1492
    assert cost["fxMin"] == cost["fxMax"] == 17900
    assert cost["estimate"] == {
        "comparedRuns": 2,
        "excludedRuns": 1,
        "meanDiffPct": 25.0,
        "overrunShare": 0.5,
    }
    assert body["credits"] == {
        "available": 9,
        "reserved": 0,
        "consumed": 11,
        "refunded": 2,
        "granted": 20,
    }
    assert body["latency"] == {"p50Ms": 90000, "p95Ms": 120000, "queueP50Ms": 5000, "n": 3}
    assert body["value"] == {
        "kind": "umkm_money_saved",
        "idr": 100525,
        "assetsMade": 3,
        "modelVersion": "value-1",
    }
    day = next(p for p in body["series"] if p["date"] == "2026-09-12")
    assert day["runs"] == 1 and day["firstPass"] == 0 and day["final"] == 0
    assert len(body["series"]) == 30 and body["truncated"] is False


async def test_filters_and_cache_flag(henv):
    env, _ = henv
    async with env.client_for(TENANT_A) as client:
        first = await client.get("/api/v1/brand-health", params=PERIOD)
        again = await client.get("/api/v1/brand-health", params={**PERIOD, "refresh": "true"})
        engine = await client.get(
            "/api/v1/brand-health", params={**PERIOD, "engineId": "flux-2-pro"}
        )
        channel = await client.get(
            "/api/v1/brand-health", params={**PERIOD, "channelId": "shopee_main"}
        )
    assert first.json()["cached"] is False
    assert again.json()["cached"] is True  # refresh within 30 s returns the cached snapshot
    assert _summary(engine.json())["runs"]["value"] == 0
    ch = channel.json()
    assert _summary(ch)["runs"]["value"] == 1  # only r-A2 composed for shopee_main
    assert ch["fidelity"]["n"] == 1 and ch["fidelity"]["rate"] == 0


@pytest.mark.parametrize(
    ("params", "code"),
    [
        ({"from": "2026-09-30", "to": "2026-09-01"}, "HEALTH_PERIOD_INVALID"),
        ({"from": "2026-05-01", "to": "2026-09-30"}, "HEALTH_PERIOD_INVALID"),
        ({"to": "2099-01-01"}, "HEALTH_PERIOD_INVALID"),
        ({"from": "not-a-date"}, "HEALTH_PERIOD_INVALID"),
        ({"channelId": "Bad Channel"}, "HEALTH_FILTER_INVALID"),
        ({"channelId": "no_such_channel"}, "HEALTH_FILTER_INVALID"),
        ({"engineId": "no-such-engine"}, "HEALTH_FILTER_INVALID"),
        ({"brandId": "x"}, "HEALTH_FILTER_INVALID"),
    ],
)
async def test_invalid_queries(henv, params, code):
    env, _ = henv
    async with env.client_for(TENANT_A) as client:
        res = await client.get("/api/v1/brand-health", params=params)
    assert res.status_code == 422
    assert res.json()["error"]["code"] == code


def test_percentiles_nearest_rank():
    assert nearest_rank([62000, 90000, 120000], 50) == 90000
    assert nearest_rank([62000, 90000, 120000], 95) == 120000
    assert nearest_rank([], 50) is None


def test_fidelity_ignores_fixed_and_non_generated():
    finals = [
        {
            "subjectId": "a",
            "verdict": {"findings": [{"ruleId": "SLP-C09", "status": "fixed_in_post"}]},
        },
        {"subjectId": "b", "verdict": {"findings": [{"ruleId": "PROD-02"}]}},
        {"subjectId": "c", "verdict": {"findings": [{"ruleId": "PROD-02"}]}},
    ]
    composed = [
        {"id": "a", "generationMode": "generate"},
        {"id": "b", "generationMode": "generate"},
        {"id": "c", "generationMode": "real_photo_only"},
    ]
    got = fidelity(finals, composed, frozenset({"SLP-C09", "PROD-02"}))
    assert got == Fidelity(rate=0.5, n=2, excludedNonGenerated=1)


async def test_seller_card(henv):
    env, _ = henv
    async with env.client_for(TENANT_A) as client:
        month = await client.get("/api/v1/brand-health/card")
        rolling = await client.get("/api/v1/brand-health/card", params={"period": "30d"})
    for res in (month, rolling):
        assert res.status_code == 200
        validate("SellerHealthCard", res.json())
    body = month.json()
    assert body["period"] == "month" and body["empty"] is False
    assert body["creditsAvailable"] == 9 and body["assetsMade"] == 3
    assert body["finalCompliance"] == {"passed": 2, "total": 3}
    assert body["moneySavedIdr"] == 100525 and body["modelVersion"] == "value-1"
    assert rolling.json()["period"] == "30d"


async def test_seller_card_empty_for_new_seller(henv):
    env, _ = henv
    from tests.conftest import TENANT_B

    env.services.health.sources.containers["runs"].docs.clear()
    async with env.client_for(TENANT_B, "u-bravo") as client:
        body = (await client.get("/api/v1/brand-health/card")).json()
    assert body["empty"] is True and body["creditsAvailable"] == 3
    assert body["moneySavedIdr"] is None and body["finalCompliance"] == {"passed": 0, "total": 0}
