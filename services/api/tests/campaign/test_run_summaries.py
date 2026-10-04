"""017 polish: seller summary fields on `listRuns` and `getRun` (heroThumbUrl, title, occasion,
channels, verdictStatus). Additive and fail soft; tenant isolation through the caller context."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from app.campaign.models import new_id
from app.core.ids import iso
from app.runs.models import Run, RunCredits
from tests.campaign.conftest import TENANT_A, TENANT_B, CampaignEnv
from tests.campaign.test_campaign_api import seed_campaign_run
from tests.library.conftest import seed_asset

SUMMARY = ("heroThumbUrl", "title", "occasion", "channels", "verdictStatus")


async def store_result(cenv: CampaignEnv, seeded: dict[str, Any], tenant_id: str = TENANT_A):
    """Persist the result document and the run's campaign block like the engine's save step."""
    ctx = cenv.ctx(tenant_id)
    run_id = seeded["runId"]
    result = seeded["result"]
    await cenv.repo.put_doc(
        ctx, {**result, "id": result["resultId"], "type": "campaign_result", "runId": run_id}
    )
    run = await cenv.env.runs.get(ctx, run_id)
    assert run is not None
    run.campaign = {**(run.campaign or {}), "resultId": result["resultId"], "outcome": "passed"}
    await cenv.env.runs.update(ctx, run)


async def list_items(cenv: CampaignEnv, tenant_id: str = TENANT_A) -> dict[str, dict[str, Any]]:
    async with cenv.client(tenant_id) as client:
        res = await client.get("/api/v1/runs")
    assert res.status_code == 200, res.text
    return {item["runId"]: item for item in res.json()["items"]}


async def bare_run(cenv: CampaignEnv, tenant_id: str, kind: str, input_: dict, **extra) -> str:
    ctx = cenv.ctx(tenant_id)
    run_id = f"r-{new_id('x')[2:]}"
    run = Run(
        id=run_id,
        tenantId=tenant_id,
        kind=kind,
        input=input_,
        requestedBy=ctx.user_id,
        state=extra.pop("state", "succeeded"),
        credits=RunCredits(),
        createdAt=iso(datetime(2026, 10, 12, 4, 0, tzinfo=UTC)),
    )
    for key, value in extra.items():
        setattr(run, key, value)
    await cenv.env.runs.create(ctx, run)
    return run_id


async def test_campaign_run_summary_from_result(campaign_env):
    seeded = await seed_campaign_run(campaign_env)
    await store_result(campaign_env, seeded)
    items = await list_items(campaign_env)
    item = items[seeded["runId"]]
    chosen = seeded["result"]["candidateId"]
    assert item["heroThumbUrl"].startswith("https://blob.test/assets/")
    assert f"{TENANT_A}/runs/{seeded['runId']}/candidates/{chosen}." in item["heroThumbUrl"]
    assert item["title"] == "Sambal Bawang"
    assert item["occasion"] == "harbolnas_12_12"
    assert item["channels"] == ["ig_feed_4x5"]
    assert item["verdictStatus"] == "passed"

    async with campaign_env.client() as client:
        res = await client.get(f"/api/v1/runs/{seeded['runId']}")
    assert res.status_code == 200
    single = res.json()
    assert {k: single[k] for k in SUMMARY} == {k: item[k] for k in SUMMARY}


async def test_campaign_run_without_result_uses_best_candidate(campaign_env):
    # No stored result or pick: the picked candidate (status rank) is the hero; no outcome yet.
    seeded = await seed_campaign_run(campaign_env)
    item = (await list_items(campaign_env))[seeded["runId"]]
    assert f"/candidates/{seeded['candidates'][1]}." in item["heroThumbUrl"]
    assert item["verdictStatus"] is None
    assert item["title"] == "Sambal Bawang"


async def test_verdict_status_mapping(campaign_env):
    review = await seed_campaign_run(campaign_env)
    await store_result(campaign_env, review)
    ctx = campaign_env.ctx(TENANT_A)
    run = await campaign_env.env.runs.get(ctx, review["runId"])
    run.campaign = {**run.campaign, "outcome": "needs_review"}
    await campaign_env.env.runs.update(ctx, run)
    doc = await campaign_env.repo.get_doc(ctx, review["result"]["resultId"], "campaign_result")
    await campaign_env.repo.put_doc(ctx, {**doc, "outcome": "needs_review"})
    blocked = await bare_run(
        campaign_env, TENANT_A, "campaign", campaign_env.brief(TENANT_A), state="blocked"
    )
    items = await list_items(campaign_env)
    assert items[review["runId"]]["verdictStatus"] == "review"
    assert items[blocked]["verdictStatus"] == "blocked"
    assert items[blocked]["heroThumbUrl"] is None


async def test_approved_review_run_reads_approved(campaign_env):
    """2026-10-04: approved "check first" promos kept showing "Needs a look" in History."""
    seeded = await seed_campaign_run(campaign_env)
    await store_result(campaign_env, seeded)
    ctx = campaign_env.ctx(TENANT_A)
    run = await campaign_env.env.runs.get(ctx, seeded["runId"])
    run.campaign = {**run.campaign, "outcome": "needs_review"}
    await campaign_env.env.runs.update(ctx, run)
    doc = await campaign_env.repo.get_doc(ctx, seeded["result"]["resultId"], "campaign_result")
    await campaign_env.repo.put_doc(ctx, {**doc, "outcome": "needs_review"})
    approvals = campaign_env.env.services.approval_repo
    request = {
        "id": "ap-01M42Y39R7SSSK0TYS5YC9HFEJ",
        "type": "approval_request",
        "tenantId": TENANT_A,
        "runId": seeded["runId"],
        "state": "pending",
        "createdAt": "2026-10-12T04:00:00Z",
    }
    await approvals.create(ctx, request)
    assert (await list_items(campaign_env))[seeded["runId"]]["verdictStatus"] == "review"
    _, etag = await approvals.get(ctx, request["id"])
    await approvals.replace(ctx, {**request, "state": "approved"}, etag)
    assert (await list_items(campaign_env))[seeded["runId"]]["verdictStatus"] == "approved"
    # Another tenant's approval of the same run id is never read.
    other = campaign_env.ctx(TENANT_B)
    assert await approvals.by_run(other, seeded["runId"]) is None


async def test_other_tenant_thumbs_never_appear(campaign_env):
    other = await seed_campaign_run(campaign_env, TENANT_B)
    await store_result(campaign_env, other, TENANT_B)
    # A tenant A run whose stored pick, result and product point at tenant B's documents.
    brief = campaign_env.brief(TENANT_A)
    brief["productSkuClusterId"] = campaign_env.products[TENANT_B]["sku"]
    forged = await bare_run(
        campaign_env,
        TENANT_A,
        "campaign",
        brief,
        campaign={
            "pick": {"state": "received", "candidateId": other["candidates"][0]},
            "resultId": other["result"]["resultId"],
            "outcome": "passed",
        },
    )
    items = await list_items(campaign_env)
    assert other["runId"] not in items
    item = items[forged]
    assert item["heroThumbUrl"] is None
    assert item["title"] is None
    assert item["verdictStatus"] == "passed"
    async with campaign_env.client() as client:
        text = (await client.get("/api/v1/runs")).text
    assert TENANT_B not in text
    assert all(cid not in text for cid in other["candidates"])

    items_b = await list_items(campaign_env, TENANT_B)
    assert f"{TENANT_B}/runs/{other['runId']}/" in items_b[other["runId"]]["heroThumbUrl"]
    assert TENANT_A not in items_b[other["runId"]]["heroThumbUrl"]


async def test_summary_failures_leave_fields_null(campaign_env, monkeypatch, caplog):
    seeded = await seed_campaign_run(campaign_env)
    await store_result(campaign_env, seeded)

    async def broken_link(ctx, ref):
        raise RuntimeError("storage down")

    monkeypatch.setattr(campaign_env.storage, "read_link", broken_link)
    items = await list_items(campaign_env)
    item = items[seeded["runId"]]
    assert all(item[k] is None for k in SUMMARY)
    assert item["state"] == "succeeded"
    assert "run summary skipped" in caplog.text

    async def broken_get(ctx, doc_id, doc_type):
        raise RuntimeError("cosmos down")

    monkeypatch.setattr(campaign_env.repo, "get_doc", broken_get)
    async with campaign_env.client() as client:
        res = await client.get(f"/api/v1/runs/{seeded['runId']}")
    assert res.status_code == 200
    assert all(res.json()[k] is None for k in SUMMARY)


async def test_library_ingest_and_other_kinds(campaign_env):
    asset = await seed_asset(campaign_env.brand_env.lib, TENANT_A)
    ingest = await bare_run(
        campaign_env,
        TENANT_A,
        "library_ingest",
        {"batchId": f"lb-{new_id('x')[2:]}", "assetIds": [asset.id], "reason": "upload"},
    )
    probe = await bare_run(campaign_env, TENANT_A, "self_test", {})
    items = await list_items(campaign_env)
    assert f"library/{asset.id}/thumb.webp" in items[ingest]["heroThumbUrl"]
    assert items[ingest]["title"] is None and items[ingest]["verdictStatus"] is None
    assert all(items[probe][k] is None for k in SUMMARY)


async def test_title_falls_back_to_brand_snapshot_when_cluster_is_gone(campaign_env):
    # After a library reset the SKU cluster is deleted; the run keeps its product name from the
    # brand snapshot frozen on the run. A snapshot of another run is never used.
    ctx = campaign_env.ctx(TENANT_A)
    brief = {**campaign_env.brief(TENANT_A), "productSkuClusterId": "sku-gone"}
    run_id = await bare_run(campaign_env, TENANT_A, "campaign", brief)
    other_id = await bare_run(campaign_env, TENANT_A, "campaign", brief)
    for rid, name in ((run_id, "Nastar Lebaran"), (other_id, "Other Product")):
        snap_id = new_id("brand_snapshot")
        await campaign_env.repo.put_doc(
            ctx,
            {
                "id": snap_id,
                "type": "campaign_brand_snapshot",
                "runId": rid,
                "product": {"name": name},
                "createdAt": iso(),
            },
        )
        run = await campaign_env.env.runs.get(ctx, rid)
        stale = snap_id if rid == run_id else None
        run.campaign = {**(run.campaign or {}), "brandSnapshotId": stale or snap_id}
        await campaign_env.env.runs.update(ctx, run)
    # Point the second run at the first run's snapshot: the run check must reject it.
    first = await campaign_env.env.runs.get(ctx, run_id)
    second = await campaign_env.env.runs.get(ctx, other_id)
    second.campaign = {**second.campaign, "brandSnapshotId": first.campaign["brandSnapshotId"]}
    await campaign_env.env.runs.update(ctx, second)

    items = await list_items(campaign_env)
    assert items[run_id]["title"] == "Nastar Lebaran"
    assert items[other_id]["title"] is None
