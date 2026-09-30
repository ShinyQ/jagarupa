"""T067 (FR-047, FR-048): every library write requires `library.write`; demo sessions may upload,
edit, set consent and run product operations, but delete is refused with DEMO_READ_ONLY."""

from __future__ import annotations

import pytest

from app.core.config import DEMO_TENANT_ID, DEMO_USER_ID
from app.core.errors import JrError
from app.library.models import (
    ConsentRequest,
    CreateBatchFile,
    CreateBatchRequest,
    DuplicateOverrideRequest,
    MergeRequest,
    SplitRequest,
    UpdateAssetRequest,
    UpdateSkuRequest,
)
from app.tenancy.context import TenantContext
from app.tenancy.models import Tenant
from tests.library.ai_fakes import make_jpeg
from tests.library.conftest import TENANT_A, LibEnv, seed_asset, seed_cluster, sha, upload


def read_only_ctx(lib: LibEnv) -> TenantContext:
    tenant = Tenant.model_validate(lib.env.tenants.tenants[TENANT_A])
    return TenantContext(
        tenant_id=TENANT_A,
        user_id="u-viewer",
        tenant=tenant,
        roles=("viewer",),
        permissions=frozenset({"library.read"}),
    )


async def test_every_write_requires_library_write(lib_env: LibEnv):
    asset = await seed_asset(lib_env, TENANT_A)
    other = await seed_asset(lib_env, TENANT_A, seed=2)
    sku = await seed_cluster(lib_env, TENANT_A, "Sambal", [asset, other])
    sku2 = await seed_cluster(lib_env, TENANT_A, "Sambal 2", [])
    ctx = read_only_ctx(lib_env)
    lib = lib_env.library
    image = make_jpeg()
    request = CreateBatchRequest(
        files=[
            CreateBatchFile(
                clientId="c",
                fileName="a.jpg",
                mime="image/jpeg",
                bytes=len(image),
                sha256=sha(image),
                slot="photo",
            )
        ]
    )
    writes = [
        lib.create_batch(ctx, request),
        lib.put_file(ctx, "lb-0123456789AB", asset.id, image, "image/jpeg"),
        lib.commit_batch(ctx, "lb-0123456789AB"),
        lib.reingest(ctx, asset.id),
        lib.update_asset(ctx, asset.id, UpdateAssetRequest(productName="x"), "1"),
        lib.delete_asset(ctx, asset.id, "1"),
        lib.set_consent(
            ctx,
            asset.id,
            ConsentRequest(consent="granted", attestation="library.consent.attest.v1"),
            "1",
        ),
        lib.confirm_safety(ctx, asset.id, "1"),
        lib.override_duplicate(ctx, asset.id, DuplicateOverrideRequest(action="make_primary")),
        lib.merge_skus(ctx, MergeRequest(targetId=sku.id, sourceIds=[sku2.id])),
        lib.update_sku(ctx, sku.id, UpdateSkuRequest(name="x"), "1"),
        lib.split_sku(ctx, sku.id, SplitRequest(assetIds=[asset.id])),
    ]
    for call in writes:
        with pytest.raises(JrError) as exc:
            await call
        assert exc.value.code == "ROLE_FORBIDDEN"
    # Reads stay available with library.read only.
    assert (await lib.list_assets(ctx)).items
    assert (await lib.get_asset(ctx, asset.id)).canEdit is False


async def test_demo_session_policy(lib_env: LibEnv):
    env = lib_env.env
    asset = await seed_asset(lib_env, DEMO_TENANT_ID, people=1, consent="unknown")
    other = await seed_asset(lib_env, DEMO_TENANT_ID, seed=3)
    sku = await seed_cluster(lib_env, DEMO_TENANT_ID, "Sambal", [asset])
    sku2 = await seed_cluster(lib_env, DEMO_TENANT_ID, "Sambal 2", [other])
    async with env.client_for(DEMO_TENANT_ID, DEMO_USER_ID, demo=True) as demo:
        uploaded = await upload(demo, [make_jpeg(seed=9)])
        assert uploaded["runId"].startswith("r-")

        base = f"/api/v1/library/assets/{asset.id}"
        view = (await demo.get(base)).json()
        assert view["canEdit"] is True
        res = await demo.patch(base, json={"tags": ["pedas"]}, headers={"If-Match": view["etag"]})
        assert res.status_code == 200, res.text
        res = await demo.put(
            f"{base}/consent",
            json={"consent": "granted", "attestation": "library.consent.attest.v1"},
            headers={"If-Match": res.headers["ETag"]},
        )
        assert res.status_code == 200, res.text
        assert res.json()["people"]["consent"] == "granted"

        res = await demo.post(
            "/api/v1/library/skus/merge", json={"targetId": sku.id, "sourceIds": [sku2.id]}
        )
        assert res.status_code == 200, res.text

        res = await demo.delete(base, headers={"If-Match": res.headers.get("ETag", "x")})
        assert res.status_code == 403
        assert res.json()["error"]["code"] == "DEMO_READ_ONLY"
    assert (await lib_env.repo.get_asset(lib_env.ctx(DEMO_TENANT_ID), asset.id))[
        0
    ].status == "ready"
    refusals = [e for e in env.audit.entries if e["action"] == "demo.refused"]
    assert refusals and refusals[-1]["target"].startswith("DELETE /api/v1/library/assets/")

    with pytest.raises(JrError) as exc:
        await lib_env.library.delete_asset(lib_env.ctx(DEMO_TENANT_ID, demo=True), asset.id, "1")
    assert exc.value.code == "DEMO_READ_ONLY"
