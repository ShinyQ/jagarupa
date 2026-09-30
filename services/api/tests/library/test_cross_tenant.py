"""Cross-tenant suite (T037, T047, T062, T065; FR-049, FR-050, SC-006).

Tenant A's batch, asset and product ids used by tenant B behave exactly like unknown ids (404
NOT_FOUND) and change nothing; lists, search and similarity never return other-tenant ids; content
hash matches never cross tenants; every index query carries the tenant filter.
"""

from __future__ import annotations

import pytest

from tests.library.ai_fakes import make_jpeg
from tests.library.conftest import (
    TENANT_A,
    TENANT_B,
    LibEnv,
    seed_asset,
    seed_cluster,
    sha,
    upload,
)


def assert_not_found(res) -> None:
    assert res.status_code == 404, res.text
    assert res.json()["error"]["code"] == "NOT_FOUND"


def assert_tenant_filters(lib: LibEnv) -> None:
    assert lib.search.filters, "expected index queries"
    for flt in lib.search.filters:
        assert flt.startswith("tenantId eq 't-") and " and kind eq 'library'" in flt, flt


async def test_batch_put_and_commit_with_other_tenant_ids(lib_env: LibEnv):
    image = make_jpeg(seed=1)
    async with lib_env.client(TENANT_A) as a, lib_env.client(TENANT_B) as b:
        batch = await upload(a, [image], commit=False)
        asset_id = batch["assetIds"][0]
        before = lib_env.repo.snapshot(TENANT_A)

        own = await upload(b, [make_jpeg(seed=2)], commit=False)
        url = f"/api/v1/library/batches/{batch['batchId']}/files/{asset_id}"
        assert_not_found(await b.put(url, content=image, headers={"Content-Type": "image/jpeg"}))
        mixed = f"/api/v1/library/batches/{own['batchId']}/files/{asset_id}"
        assert_not_found(await b.put(mixed, content=image, headers={"Content-Type": "image/jpeg"}))
        assert_not_found(await b.post(f"/api/v1/library/batches/{batch['batchId']}/commit"))

        assert lib_env.repo.snapshot(TENANT_A) == before
        res = await a.post(f"/api/v1/library/batches/{batch['batchId']}/commit")
        assert res.status_code == 202


async def test_content_hash_exists_never_matches_other_tenant(lib_env: LibEnv):
    image = make_jpeg(seed=3)
    declared = {
        "clientId": "c0",
        "fileName": "a.jpg",
        "mime": "image/jpeg",
        "bytes": len(image),
        "sha256": sha(image),
        "slot": "photo",
    }
    async with lib_env.client(TENANT_A) as a, lib_env.client(TENANT_B) as b:
        first = await upload(a, [image])
        again = (await a.post("/api/v1/library/batches", json={"files": [declared]})).json()
        assert again["items"][0]["action"] == "exists"
        assert again["items"][0]["existingAssetId"] == first["assetIds"][0]

        other = (await b.post("/api/v1/library/batches", json={"files": [declared]})).json()
        assert other["items"][0]["action"] == "upload"
        assert other["items"][0]["assetId"] != first["assetIds"][0]


async def test_list_and_search_only_return_own_assets(lib_env: LibEnv):
    a_assets = [await seed_asset(lib_env, TENANT_A, seed=i) for i in range(3)]
    b_assets = [await seed_asset(lib_env, TENANT_B, seed=i) for i in range(2)]
    a_ids = {x.id for x in a_assets}
    b_ids = {x.id for x in b_assets}
    async with lib_env.client(TENANT_B) as b:
        listed = (await b.get("/api/v1/library/assets", params={"groupBy": "category"})).json()
        assert {i["id"] for i in listed["items"]} == b_ids
        assert listed["groups"] == [{"key": "product", "label": "product", "count": 2}]

        found = (await b.get("/api/v1/library/assets", params={"q": "sambal"})).json()
        assert found["items"] and {i["id"] for i in found["items"]} <= b_ids
        assert not a_ids & {i["id"] for i in found["items"]}
    assert all(f.startswith(f"tenantId eq '{TENANT_B}'") for f in lib_env.search.filters)


async def test_asset_operations_with_other_tenant_ids(lib_env: LibEnv):
    primary = await seed_asset(lib_env, TENANT_A, group_id="g-1", seed=1)
    duplicate = await seed_asset(
        lib_env,
        TENANT_A,
        status="duplicate",
        is_primary=False,
        group_id="g-1",
        primary_id=primary.id,
        seed=1,
    )
    flagged = await seed_asset(lib_env, TENANT_A, status="needs_review", safety="needs_review")
    await seed_asset(lib_env, TENANT_B)
    before = lib_env.repo.snapshot(TENANT_A)
    index_before = dict(lib_env.search.docs)
    audit_before = len(lib_env.env.audit.entries)
    etag = {"If-Match": "1"}
    base = "/api/v1/library/assets"
    async with lib_env.client(TENANT_B) as b:
        for asset_id in (primary.id, duplicate.id, flagged.id):
            assert_not_found(await b.get(f"{base}/{asset_id}"))
            assert_not_found(
                await b.patch(f"{base}/{asset_id}", json={"productName": "x"}, headers=etag)
            )
            assert_not_found(await b.delete(f"{base}/{asset_id}", headers=etag))
            assert_not_found(
                await b.put(
                    f"{base}/{asset_id}/consent",
                    json={"consent": "granted", "attestation": "library.consent.attest.v1"},
                    headers=etag,
                )
            )
            assert_not_found(await b.post(f"{base}/{asset_id}/safety-confirm", headers=etag))
            assert_not_found(await b.post(f"{base}/{asset_id}/reingest"))
            for action in ("not_duplicate", "make_primary"):
                assert_not_found(
                    await b.post(f"{base}/{asset_id}/duplicate-override", json={"action": action})
                )
            assert_not_found(await b.get(f"{base}/{asset_id}/similar"))
    assert lib_env.repo.snapshot(TENANT_A) == before
    assert lib_env.search.docs == index_before
    assert len(lib_env.env.audit.entries) == audit_before


async def test_product_operations_with_other_tenant_ids(lib_env: LibEnv):
    a1 = await seed_asset(lib_env, TENANT_A, seed=1)
    a2 = await seed_asset(lib_env, TENANT_A, seed=2)
    a_sku = await seed_cluster(lib_env, TENANT_A, "Sambal A", [a1, a2])
    b1 = await seed_asset(lib_env, TENANT_B, seed=3)
    b2 = await seed_asset(lib_env, TENANT_B, seed=4)
    b_sku = await seed_cluster(lib_env, TENANT_B, "Sambal B", [b1])
    b_sku2 = await seed_cluster(lib_env, TENANT_B, "Sambal B2", [b2])
    before = lib_env.repo.snapshot(TENANT_A)
    base = "/api/v1/library/skus"
    async with lib_env.client(TENANT_B) as b:
        assert_not_found(
            await b.post(f"{base}/merge", json={"targetId": a_sku.id, "sourceIds": [b_sku.id]})
        )
        assert_not_found(
            await b.post(f"{base}/merge", json={"targetId": b_sku.id, "sourceIds": [a_sku.id]})
        )
        assert_not_found(await b.post(f"{base}/{a_sku.id}/split", json={"assetIds": [a1.id]}))
        assert_not_found(await b.post(f"{base}/{b_sku.id}/split", json={"assetIds": [a1.id]}))
        assert_not_found(
            await b.patch(f"{base}/{a_sku.id}", json={"name": "x"}, headers={"If-Match": "1"})
        )
        assert_not_found(
            await b.patch(
                f"/api/v1/library/assets/{b1.id}",
                json={"skuClusterId": a_sku.id},
                headers={
                    "If-Match": (await lib_env.repo.get_asset(lib_env.ctx(TENANT_B), b1.id))[1]
                },
            )
        )
        listed = (await b.get(base)).json()["items"]
        assert {c["id"] for c in listed} == {b_sku.id, b_sku2.id}
        merged = await b.post(
            f"{base}/merge", json={"targetId": b_sku.id, "sourceIds": [b_sku2.id]}
        )
        assert merged.status_code == 200 and merged.json()["memberCount"] == 2
    assert lib_env.repo.snapshot(TENANT_A) == before


async def test_similar_never_returns_other_tenant_ids(lib_env: LibEnv):
    a_query = await seed_asset(lib_env, TENANT_A, seed=5)
    a_other = await seed_asset(lib_env, TENANT_A, seed=6)
    # Tenant B holds pixel-identical images: the nearest neighbours in a shared index.
    b_twins = [await seed_asset(lib_env, TENANT_B, seed=5) for _ in range(3)]
    async with lib_env.client(TENANT_A) as a:
        res = await a.get(f"/api/v1/library/assets/{a_query.id}/similar")
        assert res.status_code == 200, res.text
        body = res.json()
    ids = {i["id"] for i in body["items"]}
    assert body["mode"] == "hybrid"
    assert ids == {a_other.id}
    assert not ids & {x.id for x in b_twins}
    result = await lib_env.library.find_similar(
        lib_env.ctx(TENANT_A),
        asset_id=None,
        text="sambal bawang",
        categories=None,
        composition_eligible=False,
    )
    assert result.mode == "text_only"
    assert {i.id for i in result.items} <= {a_query.id, a_other.id}
    assert_tenant_filters(lib_env)


async def test_read_links_are_tenant_scoped(lib_env: LibEnv):
    asset = await seed_asset(lib_env, TENANT_A)
    async with lib_env.client(TENANT_A) as a:
        view = (await a.get(f"/api/v1/library/assets/{asset.id}")).json()
    assert view["links"]["thumb"].startswith(f"https://blob.test/library/{TENANT_A}/library/")
    assert "tenantId" not in view and "files" not in view
    with pytest.raises(Exception) as exc:
        await lib_env.blobs.read_link(lib_env.ctx(TENANT_B), asset.files.thumb)
    assert getattr(exc.value, "code", "") == "NOT_FOUND"


@pytest.mark.live
async def test_live_cross_tenant_search_on_dev():
    """Live variant (JR_LIVE_TESTS=1): runs the same assertions against the real `assets-idx`
    and Cosmos `assets` with two dev test tenants."""
    pytest.skip("requires dev test tenants provisioned by feature 002")


@pytest.mark.live
async def test_live_similar_isolation_on_dev():
    pytest.skip("requires dev test tenants provisioned by feature 002")
