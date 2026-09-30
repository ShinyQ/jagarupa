"""Composer end to end without Azure (T029, T030, T031, T038, T045, T064): a campaign with social,
Mode A and food channels composes exact files, emits schema-valid events, stores composed-asset v1
records, and the listing pack stays locked until approval, then exports a ZIP. Tenant B sees
nothing of tenant A."""

from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

from jsonschema import Draft202012Validator
from PIL import Image

from tests.campaign.conftest import (
    TENANT_A,
    TENANT_B,
    run_events,
    start_campaign,
    validate_event,
    validate_result,
    wait_gate,
)
from tests.conftest import wait_terminal

CONTRACTS = Path(__file__).resolve().parents[4] / "contracts"
ASSET_SCHEMA = json.loads((CONTRACTS / "composer/composed-asset.v1.schema.json").read_text())
PACK_SCHEMA = json.loads((CONTRACTS / "composer/listing-pack.v1.schema.json").read_text())
CHANNELS = ["ig_feed_4x5", "wa_status_9x16", "shopee_main", "gofood_menu"]
SIZES = {
    "ig_feed_4x5": (1080, 1350),
    "wa_status_9x16": (1080, 1920),
    "shopee_main": (1200, 1200),
    "gofood_menu": (1200, 900),
}


async def _run(cenv) -> str:
    run_id = await start_campaign(cenv, channels=CHANNELS, showHalalMark=False)
    gate = await wait_gate(cenv, run_id)
    gate.submit(gate.candidate_ids[0], "u-alpha", [])
    run = await wait_terminal(cenv.env, TENANT_A, run_id, timeout=60)
    assert run["state"] == "succeeded", run
    return run_id


def _asset_doc_view(doc: dict) -> dict:
    keys = ASSET_SCHEMA["properties"].keys()
    return {k: v for k, v in doc.items() if k in keys}


async def test_campaign_composes_listing_pack(composer_env):
    cenv = composer_env
    run_id = await _run(cenv)
    events = run_events(cenv, run_id)
    for env in events:
        validate_event(env)
    ready = [e["data"] for e in events if e["type"] == "composer.asset_ready"]
    assert sorted(r["channelId"] for r in ready) == sorted(CHANNELS)
    done = [e["data"] for e in events if e["type"] == "composer.completed"]
    assert len(done) == 1 and done[0]["catalogVersion"] >= 1
    result = events[-1]["data"]["result"]
    validate_result(result)
    assert result["composition"] == "done"

    docs = {d["channelId"]: d for d in cenv.repo.of(TENANT_A, "composed_asset")}
    assert set(docs) == set(CHANNELS)
    validator = Draft202012Validator(ASSET_SCHEMA)
    storage = cenv.composer_storage
    ctx = cenv.ctx(TENANT_A)
    # The seeded library photo is 320x400: too small for GoFood 1200x900 within the 1.25x cap.
    food = docs.pop("gofood_menu")
    assert food["status"] == "missing" and food["missingReason"] == "source_too_small"
    assert not [e.message for e in validator.iter_errors(_asset_doc_view(food))]
    for channel, doc in docs.items():
        errors = [e.message for e in validator.iter_errors(_asset_doc_view(doc))]
        assert not errors, (channel, errors)
        assert doc["status"] in ("composed", "blocked"), (channel, doc.get("findings"))
        data = await storage.read(ctx, doc["file"]["ref"])
        with Image.open(io.BytesIO(data)) as im:
            assert im.size == SIZES[channel]
            assert not im.getexif().get_ifd(0x8825)
    assert set(result["composedAssetIds"]) == {d["id"] for d in docs.values()}
    assert ready[[r["channelId"] for r in ready].index("gofood_menu")]["reasonCode"] == (
        "source_too_small"
    )

    ig = docs["ig_feed_4x5"]
    assert ig["metadata"]["digitalSourceType"] == "compositeSynthetic"
    roles = {b["role"] for b in ig["layout"]}
    assert {"headline", "price", "ai_label", "product"} <= roles
    for box in ig["layout"]:
        x, y, w, h = box["box"]
        assert 0 <= x and 0 <= y and x + w <= 1.0001 and y + h <= 1.0001
        if box["role"] in ("ai_label", "registration", "disclaimer"):
            assert box["contrast"] >= 4.5
    price = next(b for b in ig["layout"] if b["role"] == "price")
    assert price["text"] == "Rp20.000"  # exact brief value, never model text
    mode_a = docs["shopee_main"]
    assert mode_a["metadata"]["digitalSourceType"] == "none"
    assert [b["role"] for b in mode_a["layout"]] == ["product"]
    assert mode_a["lineage"]["rawGenerationIds"] == []
    run_doc = cenv.env.runs.runs[(TENANT_A, run_id)]
    assert run_doc["campaign"]["composer"]["catalogVersion"] >= 1

    # Listing pack: previews readable, exports locked until approval.
    async with cenv.client(TENANT_A) as client:
        view = (await client.get(f"/api/v1/runs/{run_id}/listing-pack")).json()
        Draft202012Validator(PACK_SCHEMA).validate(view)
        assert view["approval"] == "pending_approval"
        assert all(not c["exportable"] for c in view["cards"])
        asset_id = ig["id"]
        base = f"/api/v1/runs/{run_id}/listing-pack"
        res = await client.get(f"{base}/assets/{asset_id}/link", params={"purpose": "preview"})
        assert res.status_code == 200 and res.json()["fileName"] == "ig_feed_4x5.jpg"
        res = await client.get(f"{base}/assets/{asset_id}/link", params={"purpose": "download"})
        assert res.status_code == 403 and res.json()["error"]["code"] == "EXPORT_LOCKED"
        res = await client.get(f"{base}/zip", params={"purpose": "download"})
        assert res.status_code == 403

    # Cross-tenant: tenant B gets 404 for everything of tenant A (T064).
    async with cenv.client(TENANT_B) as client:
        base = f"/api/v1/runs/{run_id}/listing-pack"
        assert (await client.get(base)).status_code == 404
        res = await client.get(f"{base}/assets/{ig['id']}/link", params={"purpose": "preview"})
        assert res.status_code == 404
        assert (await client.get(f"{base}/zip", params={"purpose": "download"})).status_code == 404

    # Approval (010 writes it on the 006 result): exports unlock; the ZIP is reused by hash.
    result_doc = cenv.repo.of(TENANT_A, "campaign_result")[0]
    result_doc["approval"] = "approved"
    await cenv.repo.put_doc(ctx, result_doc)
    for asset in cenv.repo.of(TENANT_A, "composed_asset"):
        if asset.get("status") == "composed":
            await cenv.repo.put_doc(ctx, {**asset, "approved": True})
    async with cenv.client(TENANT_A) as client:
        base = f"/api/v1/runs/{run_id}/listing-pack"
        view = (await client.get(base)).json()
        exportable = {c["channelId"] for c in view["cards"] if c["exportable"]}
        assert exportable
        first = await client.get(f"{base}/zip", params={"purpose": "download"})
        assert first.status_code == 200, first.text
        writes = storage.writes
        second = await client.get(f"{base}/zip", params={"purpose": "share"})
        assert second.status_code == 200 and storage.writes == writes
    export = cenv.repo.of(TENANT_A, "listing_pack_export")[0]
    data = await storage.read(ctx, export["zipRef"])
    names = zipfile.ZipFile(io.BytesIO(data)).namelist()
    assert "README_upload.txt" in names and "caption_id.txt" in names
    assert {f"{c}.jpg" for c in exportable} <= set(names)
    actions = [e["action"] for e in cenv.env.audit.entries if e["tenantId"] == TENANT_A]
    assert "listing_pack.download_zip" in actions and "listing_pack.share_started" in actions
    assert actions.count("composer.asset_composed") >= len(CHANNELS)


async def test_recompose_only_affected_assets(composer_env):
    from app.campaign import hooks
    from app.campaign.hooks.base import ComposeRun
    from app.campaign.models import CampaignBrief, Candidate, CopyPack, Finding

    cenv = composer_env
    run_id = await _run(cenv)
    ctx = cenv.ctx(TENANT_A)
    before = {d["channelId"]: d for d in cenv.repo.of(TENANT_A, "composed_asset")}
    result = cenv.repo.of(TENANT_A, "campaign_result")[0]
    cand = next(
        c for c in cenv.repo.of(TENANT_A, "campaign_candidate") if c["id"] == result["candidateId"]
    )
    copy_doc = cenv.repo.of(TENANT_A, "campaign_copy")[0]
    brand = await hooks.get("brand_knowledge").resolve(ctx, cenv.products[TENANT_A]["sku"])
    brief = CampaignBrief.model_validate(cenv.env.runs.runs[(TENANT_A, run_id)]["input"])
    finding = Finding(
        ruleId="SLP-C06",
        severity="MINOR",
        fix="post",
        targetAgent="composer",
        messageKey="findings.SLP-C06",
    )
    hook = hooks.get("composer")
    out = await hook.recompose(
        ctx,
        candidate=Candidate.model_validate(cand),
        copy=CopyPack.model_validate(copy_doc),
        brand=brand,
        post_fixes=[finding],
        composed_asset_ids=[before["ig_feed_4x5"]["id"]],
        run=ComposeRun(run_id=run_id, brief=brief, product=dict(cenv.products[TENANT_A])),
    )
    after = {d["channelId"]: d for d in cenv.repo.of(TENANT_A, "composed_asset")}
    assert after["ig_feed_4x5"]["attempt"] == 2
    assert after["ig_feed_4x5"]["id"] == before["ig_feed_4x5"]["id"]
    assert (
        after["ig_feed_4x5"]["file"]["contentHash"] != before["ig_feed_4x5"]["file"]["contentHash"]
    )
    assert "SLP-C06" in after["ig_feed_4x5"]["postFixesApplied"]
    assert after["shopee_main"] == before["shopee_main"]
    assert set(out.asset_ids) >= {before["ig_feed_4x5"]["id"], before["shopee_main"]["id"]}
