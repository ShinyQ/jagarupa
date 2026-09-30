"""Library service behavior with doubles: upload validation, caps, optimistic concurrency,
delete with duplicate promotion, product and duplicate operations, reconciler passes."""

from __future__ import annotations

import io

import piexif
import pytest
from PIL import Image

from app.core.errors import JrError
from app.core.ids import iso
from app.library.models import MergeRequest, SplitRequest
from tests.conftest import wait_terminal
from tests.library.ai_fakes import make_jpeg
from tests.library.conftest import TENANT_A, LibEnv, seed_asset, seed_cluster, sha, upload


def declared(data: bytes, **over) -> dict:
    return {
        "clientId": "c0",
        "fileName": "a.jpg",
        "mime": "image/jpeg",
        "bytes": len(data),
        "sha256": sha(data),
        "slot": "photo",
        **over,
    }


def jpeg_with_gps() -> bytes:
    exif = piexif.dump(
        {
            "0th": {piexif.ImageIFD.Make: b"Phone"},
            "Exif": {piexif.ExifIFD.BodySerialNumber: b"SN-123"},
            "GPS": {piexif.GPSIFD.GPSLatitudeRef: b"S"},
        }
    )
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), (10, 200, 30)).save(buf, "JPEG", exif=exif)
    return buf.getvalue()


async def test_upload_validation(lib_env: LibEnv):
    image = make_jpeg(seed=1)
    async with lib_env.client(TENANT_A) as a:
        res = await a.post(
            "/api/v1/library/batches",
            json={"files": [declared(image, clientId=f"c{i}") for i in range(31)]},
        )
        assert res.status_code == 422 and res.json()["error"]["code"] == "LIBRARY_BATCH_TOO_LARGE"
        res = await a.post(
            "/api/v1/library/batches", json={"files": [declared(image, mime="image/gif")]}
        )
        assert res.status_code == 415
        res = await a.post(
            "/api/v1/library/batches", json={"files": [declared(image, bytes=20_000_000)]}
        )
        assert res.status_code == 413
        assert res.json()["error"]["details"] == {"fileName": "a.jpg", "max": 10485760}

        batch = (
            await a.post(
                "/api/v1/library/batches",
                json={"files": [declared(image), declared(image, clientId="c1")]},
            )
        ).json()
        first, second = batch["items"]
        assert first["action"] == "upload"
        assert second == {
            "clientId": "c1",
            "action": "exists",
            "assetId": None,
            "existingAssetId": first["assetId"],
            "reasonCode": None,
        }
        url = f"/api/v1/library/batches/{batch['batchId']}/files/{first['assetId']}"
        png = io.BytesIO()
        Image.new("RGB", (8, 8)).save(png, "PNG")
        res = await a.put(url, content=png.getvalue(), headers={"Content-Type": "image/jpeg"})
        assert res.status_code == 415
        res = await a.put(url, content=make_jpeg(seed=2), headers={"Content-Type": "image/jpeg"})
        assert res.status_code == 422 and res.json()["error"]["code"] == "LIBRARY_HASH_MISMATCH"
        res = await a.put(url, content=image, headers={"Content-Type": "image/jpeg"})
        assert res.status_code == 204
        res = await a.post(f"/api/v1/library/batches/{batch['batchId']}/commit")
        assert res.status_code == 202
        res = await a.post(f"/api/v1/library/batches/{batch['batchId']}/commit")
        assert res.status_code == 409 and res.json()["error"]["details"] == {"state": "committed"}


async def test_exif_gps_and_serial_removed_from_original(lib_env: LibEnv):
    image = jpeg_with_gps()
    async with lib_env.client(TENANT_A) as a:
        batch = await upload(a, [image], commit=False)
    stored = next(v for (c, _), v in lib_env.blobs.blobs.items() if c == "originals")
    exif = piexif.load(stored)
    assert not exif["GPS"]
    assert piexif.ExifIFD.BodySerialNumber not in exif["Exif"]
    assert exif["0th"][piexif.ImageIFD.Make] == b"Phone"
    record, _ = await lib_env.repo.get_asset(lib_env.ctx(TENANT_A), batch["assetIds"][0])
    assert record.fingerprint.sha256 == sha(image)
    assert record.files.original is not None


async def test_commit_marks_missing_files_failed(lib_env: LibEnv):
    images = [make_jpeg(seed=3), make_jpeg(seed=4)]
    async with lib_env.client(TENANT_A) as a:
        res = await a.post(
            "/api/v1/library/batches",
            json={"files": [declared(d, clientId=f"c{i}") for i, d in enumerate(images)]},
        )
        batch = res.json()
        ids = [i["assetId"] for i in batch["items"]]
        await a.put(
            f"/api/v1/library/batches/{batch['batchId']}/files/{ids[0]}",
            content=images[0],
            headers={"Content-Type": "image/jpeg"},
        )
        res = await a.post(f"/api/v1/library/batches/{batch['batchId']}/commit")
        assert res.status_code == 202
        body = res.json()
    assert body["assetIds"] == [ids[0]]
    ctx = lib_env.ctx(TENANT_A)
    missing, _ = await lib_env.repo.get_asset(ctx, ids[1])
    assert missing.status == "failed" and missing.failure.code == "upload_incomplete"
    run = lib_env.env.runs.runs[(TENANT_A, body["runId"])]
    assert run["kind"] == "library_ingest" and run["input"]["reason"] == "upload"


async def test_caps(lib_env: LibEnv):
    lib_env.library.config.caps.maxActiveAssets = 1
    try:
        await seed_asset(lib_env, TENANT_A)
        async with lib_env.client(TENANT_A) as a:
            res = await a.post("/api/v1/library/batches", json={"files": [declared(make_jpeg())]})
        assert res.status_code == 409
        assert res.json()["error"]["details"] == {"cap": "active", "limit": 1, "current": 1}
    finally:
        lib_env.library.config.caps.maxActiveAssets = 300


async def test_update_conflict_and_user_edits(lib_env: LibEnv):
    asset = await seed_asset(lib_env, TENANT_A, category="other")
    base = f"/api/v1/library/assets/{asset.id}"
    async with lib_env.client(TENANT_A) as a:
        view = (await a.get(base)).json()
        res = await a.patch(base, json={"productName": "Keripik"}, headers={"If-Match": "stale"})
        assert res.status_code == 412 and res.json()["error"]["code"] == "LIBRARY_CONFLICT"
        res = await a.patch(
            base,
            json={"productName": "Keripik", "category": "staff"},
            headers={"If-Match": view["etag"]},
        )
        assert res.status_code == 200, res.text
        body = res.json()
        assert res.headers["ETag"] == body["etag"]
        assert set(body["userEdited"]) == {"productName", "category"}
        assert body["people"]["consent"] == "unknown"
        res = await a.patch(
            base, json={"skuClusterId": "sku-0123456789AB"}, headers={"If-Match": body["etag"]}
        )
        assert res.status_code == 422
    doc = lib_env.search.docs[asset.id]
    assert doc["productName"] == "Keripik" and doc["consentStatus"] == "unknown"
    record, _ = await lib_env.repo.get_asset(lib_env.ctx(TENANT_A), asset.id)
    assert record.indexState == "current"


async def test_delete_promotes_next_duplicate(lib_env: LibEnv):
    primary = await seed_asset(lib_env, TENANT_A, group_id="g-1", score=90)
    dup = await seed_asset(
        lib_env,
        TENANT_A,
        status="duplicate",
        is_primary=False,
        group_id="g-1",
        primary_id=primary.id,
        index=False,
    )
    sku = await seed_cluster(lib_env, TENANT_A, "Sambal", [primary])
    ctx = lib_env.ctx(TENANT_A)
    _, etag = await lib_env.repo.get_asset(ctx, primary.id)
    await lib_env.library.delete_asset(ctx, primary.id, etag)

    tomb, _ = await lib_env.repo.get_asset(ctx, primary.id)
    assert tomb.status == "deleted" and tomb.purgeState == "done"
    assert tomb.productName is None and tomb.lineage.fileName == ""
    assert not [k for k in lib_env.blobs.blobs if f"/{primary.id}/" in k[1]]
    assert primary.id not in lib_env.search.docs
    promoted, _ = await lib_env.repo.get_asset(ctx, dup.id)
    assert promoted.status == "ready" and promoted.duplicate.isPrimary
    assert lib_env.search.docs[dup.id]["imageVector"]
    assert promoted.skuClusterId == sku.id
    cluster, _ = await lib_env.repo.get_cluster(ctx, sku.id)
    assert cluster.memberCount == 1 and cluster.coverAssetId == dup.id
    assert any(e["action"] == "library.asset_deleted" for e in lib_env.env.audit.entries)
    with pytest.raises(JrError) as exc:
        await lib_env.library.get_asset(ctx, primary.id)
    assert exc.value.code == "NOT_FOUND"


async def test_duplicate_override(lib_env: LibEnv):
    primary = await seed_asset(lib_env, TENANT_A, group_id="g-2")
    dup = await seed_asset(
        lib_env,
        TENANT_A,
        status="duplicate",
        is_primary=False,
        group_id="g-2",
        primary_id=primary.id,
        index=False,
    )
    ctx = lib_env.ctx(TENANT_A)
    from app.library.models import DuplicateOverrideRequest

    group = await lib_env.library.override_duplicate(
        ctx, dup.id, DuplicateOverrideRequest(action="make_primary")
    )
    assert group.primaryId == dup.id and set(group.memberIds) == {primary.id, dup.id}
    old, _ = await lib_env.repo.get_asset(ctx, primary.id)
    assert old.status == "duplicate" and old.duplicate.primaryId == dup.id
    assert primary.id not in lib_env.search.docs and dup.id in lib_env.search.docs

    group = await lib_env.library.override_duplicate(
        ctx, primary.id, DuplicateOverrideRequest(action="not_duplicate")
    )
    split, _ = await lib_env.repo.get_asset(ctx, primary.id)
    assert split.status == "ready" and split.duplicate.isPrimary
    assert split.duplicate.notDuplicateOf == [dup.id]
    other, _ = await lib_env.repo.get_asset(ctx, dup.id)
    assert primary.id in other.duplicate.notDuplicateOf


async def test_merge_split_and_rename(lib_env: LibEnv):
    a = await seed_asset(lib_env, TENANT_A, seed=1, product_name="Sambal Ijo")
    b = await seed_asset(lib_env, TENANT_A, seed=2, product_name="Sambal Ijo")
    c = await seed_asset(lib_env, TENANT_A, seed=3)
    s1 = await seed_cluster(lib_env, TENANT_A, "Sambal", [a, b])
    s2 = await seed_cluster(lib_env, TENANT_A, "Sambal lain", [c])
    ctx = lib_env.ctx(TENANT_A)
    lib = lib_env.library
    with pytest.raises(JrError) as exc:
        await lib.merge_skus(ctx, MergeRequest(targetId=s1.id, sourceIds=[s1.id]))
    assert exc.value.code == "LIBRARY_INVALID_OPERATION"
    merged = await lib.merge_skus(ctx, MergeRequest(targetId=s1.id, sourceIds=[s2.id]))
    assert merged.memberCount == 3 and merged.source == "user"
    assert await lib_env.repo.get_cluster(ctx, s2.id) is None
    with pytest.raises(JrError) as exc:
        await lib.split_sku(ctx, s1.id, SplitRequest(assetIds=[a.id, b.id, c.id]))
    assert exc.value.details == {"reason": "split_all"}
    new = await lib.split_sku(ctx, s1.id, SplitRequest(assetIds=[a.id, b.id]))
    assert new.name == "Sambal Ijo" and new.memberCount == 2
    rest, _ = await lib_env.repo.get_cluster(ctx, s1.id)
    assert rest.memberCount == 1 and rest.coverAssetId == c.id
    moved, _ = await lib_env.repo.get_asset(ctx, a.id)
    assert moved.skuClusterId == new.id and "skuClusterId" in moved.userEdited
    assert lib_env.search.docs[a.id]["skuClusterId"] == new.id
    actions = {e["action"] for e in lib_env.env.audit.entries}
    assert {"library.sku_merged", "library.sku_split"} <= actions


async def test_reconciler_repairs_stale_and_expires_batches(lib_env: LibEnv):
    asset = await seed_asset(lib_env, TENANT_A, index=False)
    ctx = lib_env.ctx(TENANT_A)
    record, etag = await lib_env.repo.get_asset(ctx, asset.id)
    record.indexState = "stale"
    await lib_env.repo.replace_asset(ctx, record, etag)
    async with lib_env.client(TENANT_A) as a:
        batch = await upload(a, [make_jpeg(seed=7)], commit=False)
    found, betag = await lib_env.repo.get_batch(ctx, batch["batchId"])
    found.expiresAt = iso()
    await lib_env.repo.replace_batch(ctx, found, betag)

    reconciler = lib_env.env.services.library_reconciler
    stats = await reconciler.run_once()
    assert stats["reindexed"] >= 1 and stats["expired"] == 1
    assert asset.id in lib_env.search.docs
    assert await lib_env.repo.get_asset(ctx, batch["assetIds"][0]) is None
    expired, _ = await lib_env.repo.get_batch(ctx, batch["batchId"])
    assert expired.state == "expired"
    assert not [k for k in lib_env.blobs.blobs if batch["assetIds"][0] in k[1]]


async def test_make_primary_carries_product_and_refuses_unusable(lib_env: LibEnv):
    from app.library.models import DuplicateOverrideRequest

    primary = await seed_asset(lib_env, TENANT_A, group_id="g-3")
    dup = await seed_asset(
        lib_env,
        TENANT_A,
        status="duplicate",
        is_primary=False,
        group_id="g-3",
        primary_id=primary.id,
        index=False,
    )
    bad = await seed_asset(
        lib_env,
        TENANT_A,
        status="failed",
        is_primary=False,
        group_id="g-3",
        primary_id=primary.id,
        index=False,
    )
    sku = await seed_cluster(lib_env, TENANT_A, "Sambal", [primary])
    ctx = lib_env.ctx(TENANT_A)
    with pytest.raises(JrError) as exc:
        await lib_env.library.override_duplicate(
            ctx, bad.id, DuplicateOverrideRequest(action="make_primary")
        )
    assert exc.value.code == "LIBRARY_ASSET_UNAVAILABLE"
    await lib_env.library.override_duplicate(
        ctx, dup.id, DuplicateOverrideRequest(action="make_primary")
    )
    new, _ = await lib_env.repo.get_asset(ctx, dup.id)
    assert new.skuClusterId == sku.id and new.status == "ready"
    failed, _ = await lib_env.repo.get_asset(ctx, bad.id)
    assert failed.status == "failed" and failed.duplicate.primaryId == dup.id
    cluster, _ = await lib_env.repo.get_cluster(ctx, sku.id)
    assert cluster.memberCount == 1 and cluster.coverAssetId == dup.id


async def test_commit_does_not_resurrect_deleted_records(lib_env: LibEnv):
    images = [make_jpeg(seed=11), make_jpeg(seed=12)]
    ctx = lib_env.ctx(TENANT_A)
    async with lib_env.client(TENANT_A) as a:
        batch = await upload(a, images[:1], commit=False)
        res = await a.post(
            "/api/v1/library/batches",
            json={"files": [declared(images[1], clientId="x")]},
        )
    # A tombstone inside an open batch (for example after a race with delete).
    other = res.json()
    found, betag = await lib_env.repo.get_batch(ctx, batch["batchId"])
    extra, _ = await lib_env.repo.get_batch(ctx, other["batchId"])
    found.items.append(extra.items[0])
    await lib_env.repo.replace_batch(ctx, found, betag)
    tomb_id = extra.items[0].assetId
    record, etag = await lib_env.repo.get_asset(ctx, tomb_id)
    record.status = "deleted"
    await lib_env.repo.replace_asset(ctx, record, etag)
    accepted = await lib_env.library.commit_batch(ctx, batch["batchId"])
    assert accepted.assetIds == batch["assetIds"]
    tomb, _ = await lib_env.repo.get_asset(ctx, tomb_id)
    assert tomb.status == "deleted" and tomb.failure is None


async def test_interrupted_ingest_is_failed_and_reingestable(lib_env: LibEnv):
    from app.library.lifecycle import INTERRUPTED

    asset = await seed_asset(lib_env, TENANT_A, status="processing")
    ctx = lib_env.ctx(TENANT_A)
    reconciler = lib_env.env.services.library_reconciler
    with pytest.raises(JrError) as exc:
        await lib_env.library.reingest(ctx, asset.id)
    assert exc.value.code == "LIBRARY_ASSET_UNAVAILABLE"

    # Latest run is terminal (cancelled before it started): reingest is allowed ...
    run_id = asset.lineage.runIds[-1]
    lib_env.env.runs.runs[(TENANT_A, run_id)] = {
        "id": run_id,
        "tenantId": TENANT_A,
        "type": "run",
        "kind": "library_ingest",
        "state": "cancelled",
        "input": {},
        "requestedBy": "u-alpha",
        "createdAt": iso(),
    }
    accepted = await lib_env.library.reingest(ctx, asset.id)
    assert accepted.assetIds == [asset.id]
    await wait_terminal(lib_env.env, TENANT_A, accepted.runId)
    # ... and the reconciler fails stuck records whose latest run already ended.
    stuck = await seed_asset(lib_env, TENANT_A, status="uploaded")
    lib_env.env.runs.runs[(TENANT_A, stuck.lineage.runIds[-1])] = {
        **lib_env.env.runs.runs[(TENANT_A, run_id)],
        "id": stuck.lineage.runIds[-1],
        "state": "failed",
    }
    stats = await reconciler.run_once()
    assert stats["interrupted"] >= 1
    record, _ = await lib_env.repo.get_asset(ctx, stuck.id)
    assert record.status == "failed" and record.failure.code == INTERRUPTED


async def test_workflow_marks_unfinished_assets_on_crash(lib_env: LibEnv, monkeypatch):
    from app.library.lifecycle import INTERRUPTED
    from app.library.pipeline import workflow

    def boom(state, count):
        raise RuntimeError("workflow crashed")

    monkeypatch.setattr(workflow, "build_workflow", boom)
    async with lib_env.client(TENANT_A) as a:
        batch = await upload(a, [make_jpeg(seed=21)])
    await wait_terminal(lib_env.env, TENANT_A, batch["runId"])
    record, _ = await lib_env.repo.get_asset(lib_env.ctx(TENANT_A), batch["assetIds"][0])
    assert record.status == "failed" and record.failure.code == INTERRUPTED


async def test_quarantined_primary_promotes_next_member(lib_env: LibEnv):
    primary = await seed_asset(lib_env, TENANT_A, group_id="g-q", seed=31)
    dup = await seed_asset(
        lib_env,
        TENANT_A,
        status="duplicate",
        is_primary=False,
        group_id="g-q",
        primary_id=primary.id,
        seed=32,
        index=False,
    )
    sku = await seed_cluster(lib_env, TENANT_A, "Sambal", [primary])
    ctx = lib_env.ctx(TENANT_A)
    lib_env.ai.safety.severity = 6
    accepted = await lib_env.library.reingest(ctx, primary.id)
    await wait_terminal(lib_env.env, TENANT_A, accepted.runId, timeout=20)
    old, _ = await lib_env.repo.get_asset(ctx, primary.id)
    assert old.status == "quarantined" and old.duplicate.groupId is None
    new, _ = await lib_env.repo.get_asset(ctx, dup.id)
    assert new.duplicate.isPrimary and new.status == "ready"
    assert new.skuClusterId == sku.id
    cluster, _ = await lib_env.repo.get_cluster(ctx, sku.id)
    assert cluster.memberCount == 1 and cluster.coverAssetId == dup.id
