"""T020 (FR-069, constitution II): tenant B cannot use tenant A's campaign data. Options never list
A's products; estimate and pre-check with A's product ids, A's run detail, candidate links, pick,
chips, pin, unpin and replay starts are all not found (404), and A's run events are not streamable
by B. Tenant ids never appear in responses."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from app.campaign import hooks
from app.core.ids import iso
from tests.campaign.conftest import TENANT_A, TENANT_B, build_campaign_env
from tests.campaign.test_campaign_api import seed_campaign_run


@pytest.fixture
async def cenv():
    hooks.reset()
    built = await build_campaign_env()
    yield built
    await built.env.services.runs.shutdown()
    hooks.reset()


def draft(**extra):
    return {"goal": "promo", "channels": ["ig_feed_4x5"], "languages": ["id"], **extra}


async def test_options_list_only_own_products(cenv):
    a_sku = cenv.products[TENANT_A]["sku"]
    async with cenv.client(TENANT_B) as client:
        body = (await client.get("/api/v1/campaigns/options")).json()
    skus = {p["skuClusterId"] for p in body["products"]}
    assert cenv.products[TENANT_B]["sku"] in skus and a_sku not in skus
    assert TENANT_A not in str(body) and TENANT_B not in str(body)


async def test_estimate_and_precheck_with_other_tenant_ids(cenv):
    a = cenv.products[TENANT_A]
    async with cenv.client(TENANT_B) as client:
        for path in ("/api/v1/campaigns/estimate", "/api/v1/campaigns/precheck"):
            res = await client.post(path, json=draft(productSkuClusterId=a["sku"]))
            assert res.status_code == 404, (path, res.text)
            res = await client.post(path, json=draft(productAssetId=a["assetId"]))
            assert res.status_code == 404, (path, res.text)
            res = await client.post(path, json=draft(tenantId=TENANT_A))
            assert res.status_code == 422
        res = await client.post(
            "/api/v1/runs",
            json={"kind": "campaign", "input": cenv.brief(TENANT_A)},
        )
        assert res.status_code == 422
        assert res.json()["error"]["code"] == "PRODUCT_NOT_READY"
    assert not [
        k for k, d in cenv.env.runs.runs.items() if d["kind"] == "campaign" and k[0] == TENANT_B
    ]


async def test_run_detail_links_pick_chips_are_not_found(cenv):
    seeded = await seed_campaign_run(cenv, TENANT_A, state="running")
    run_id, cands = seeded["runId"], seeded["candidates"]
    expires = iso(datetime.now(UTC) + timedelta(minutes=10))
    gate = cenv.deps.pick_gates.open(TENANT_A, run_id, cands, expires)
    async with cenv.client(TENANT_B) as client:
        assert (await client.get(f"/api/v1/runs/{run_id}/campaign")).status_code == 404
        res = await client.get(f"/api/v1/runs/{run_id}/candidates/{cands[0]}/link")
        assert res.status_code == 404
        res = await client.post(f"/api/v1/runs/{run_id}/pick", json={"candidateId": cands[0]})
        assert res.status_code == 404
        res = await client.post(
            f"/api/v1/runs/{run_id}/chips",
            json={"chips": [{"candidateId": cands[0], "chip": "ini_bagus"}]},
        )
        assert res.status_code == 404
        res = await client.get(f"/api/v1/runs/{run_id}/events")
        assert res.status_code == 404
        # B's own run cannot reach A's candidates either.
        own = await seed_campaign_run(cenv, TENANT_B)
        res = await client.get(f"/api/v1/runs/{own['runId']}/candidates/{cands[0]}/link")
        assert res.status_code == 404
    assert gate.awaiting
    doc = await cenv.repo.get_doc(cenv.ctx(TENANT_A), cands[0], "campaign_candidate")
    assert doc["chips"] == []
    assert not [a for a in cenv.env.audit.entries if a["action"] == "campaign.pick"]


async def test_pin_unpin_and_replay_are_not_found(cenv):
    seeded = await seed_campaign_run(cenv, TENANT_A)
    async with cenv.client(TENANT_A) as client:
        replay = (
            await client.post("/api/v1/campaigns/replays", json={"runId": seeded["runId"]})
        ).json()
    async with cenv.client(TENANT_B) as client:
        res = await client.post("/api/v1/campaigns/replays", json={"runId": seeded["runId"]})
        assert res.status_code == 404
        res = await client.delete(f"/api/v1/campaigns/replays/{replay['replayId']}")
        assert res.status_code == 404
        assert (await client.get("/api/v1/campaigns/replays")).json()["items"] == []
        res = await client.post(
            "/api/v1/runs",
            json={"kind": "campaign_replay", "input": {"replayId": replay["replayId"]}},
        )
        assert res.status_code == 404
    async with cenv.client(TENANT_A) as client:
        items = (await client.get("/api/v1/campaigns/replays")).json()["items"]
        assert [i["replayId"] for i in items] == [replay["replayId"]]
    assert all(t == TENANT_A for t, _ in cenv.repo.docs if _.startswith("rp-"))
