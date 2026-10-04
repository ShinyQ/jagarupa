"""Replace the demo logo of `t-umkm-busari` in the library and in the active brand kit.

Library: uploads `seed/library/t-umkm-busari/logo.png` through the normal ingest path (batch with
slot `logo`, commit, `library_ingest` run with reason `seed`); a file whose sha256 is already in
the library is reused. Brand kit: when the active version uses another logo, a draft is made from
the active version, `BrandService.replace_draft_logo` rebuilds the logo variants from the new asset
in code (no kit run, no image model) and `confirm_draft` publishes the next version (origin
`edited`, audit `brand.kit_confirmed`). Afterwards the old seeded logo assets go through
`LibraryService.delete_asset` (If-Match on the current etag). Idempotent: a second run changes
nothing. Refuses when a kit draft already exists.

Usage: `uv run python -m scripts.replace_demo_logo [--wait-seconds 300] [--dry-run]`
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import sys

from app.core.config import DEMO_TENANT_ID, DEMO_USER_ID, get_settings
from app.library.models import CreateBatchFile, CreateBatchRequest, LibraryAsset
from app.library.ports import AssetFilter
from app.services import Services
from app.tenancy.context import TenantContext
from scripts.seed_demo_library import SEED_DIR, TERMINAL

LOGO_FILE = "logo.png"


async def _logos(services: Services, ctx: TenantContext) -> list[LibraryAsset]:
    out, cursor = [], None
    flt = AssetFilter(include_duplicates=True)
    while True:
        items, cursor = await services.library_repo.list_assets(ctx, flt, cursor, 60)
        out += [a for a, _ in items if a.slot == "logo" and a.status != "deleted"]
        if not cursor:
            return out


async def _upload(services: Services, ctx: TenantContext, data: bytes, wait: int) -> str | None:
    sha = hashlib.sha256(data).hexdigest()
    batch = await services.library.create_batch(
        ctx,
        CreateBatchRequest(
            files=[
                CreateBatchFile(
                    clientId="seed-logo",
                    fileName=LOGO_FILE,
                    mime="image/png",
                    bytes=len(data),
                    sha256=sha,
                    slot="logo",
                )
            ]
        ),
        source="seed",
    )
    item = batch.items[0]
    if item.action == "exists":
        return item.existingAssetId
    if item.action != "upload" or not item.assetId:
        print(f"upload refused: {item.reasonCode}")
        return None
    await services.library.put_file(ctx, batch.batchId, item.assetId, data, "image/png")
    accepted = await services.library.commit_batch(ctx, batch.batchId)
    print(f"{DEMO_TENANT_ID}: ingest run {accepted.runId} for {LOGO_FILE} ({item.assetId})")
    loop = asyncio.get_running_loop()
    deadline = loop.time() + wait
    while loop.time() < deadline:
        run = await services.runs.get(ctx, accepted.runId)
        if run.state in TERMINAL:
            print(f"  ingest {run.state}")
            return item.assetId if run.state == "succeeded" else None
        await asyncio.sleep(2)
    print("  ingest still running; try again later")
    return None


async def replace(wait: int, dry_run: bool) -> int:
    data = (SEED_DIR / LOGO_FILE).read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    services = Services.from_cosmos(get_settings())
    try:
        tenant = await services.tenants.system_get_tenant(DEMO_TENANT_ID)
        if tenant is None or not tenant.demo:
            print(f"refusing: {DEMO_TENANT_ID} missing or not a demo tenant")
            return 2
        ctx = TenantContext.for_member(tenant, DEMO_USER_ID, ["owner"], False, "replace-logo")
        lib, brand = services.library, services.brand
        logos = await _logos(services, ctx)
        current = next((a for a in logos if a.fingerprint.sha256 == sha), None)
        status = await brand.status(ctx)
        print(
            f"{DEMO_TENANT_ID}: logos {[(a.id, a.lineage.fileName) for a in logos]}, "
            f"new file in library: {current.id if current else 'no'}, "
            f"active kit v{status.activeVersion}, draft: {bool(status.draft)}"
        )
        if dry_run:
            return 0
        new_id = current.id if current else await _upload(services, ctx, data, wait)
        if new_id is None:
            return 1

        if status.activeVersion is not None:
            active = await brand.get_version(ctx, status.activeVersion)
            if (active.kit["profile"].get("logo") or {}).get("assetId") == new_id:
                print(f"  kit v{status.activeVersion} already uses {new_id}")
            elif status.draft is not None:
                print("refusing: a brand kit draft exists; confirm or discard it first")
                return 1
            else:
                draft = await brand.create_draft_from_active(ctx)
                draft = await brand.replace_draft_logo(ctx, new_id, draft.etag)
                print(f"  draft logo quality: {draft.profile['logo']['quality']}")
                summary = await brand.confirm_draft(ctx, draft.etag)
                print(f"  kit v{summary.version} confirmed (origin {summary.origin.kind})")

        for old in logos:
            if old.id == new_id or old.lineage.source != "seed":
                continue
            found = await services.library_repo.get_asset(ctx, old.id)
            if found and found[0].status != "deleted":
                await lib.delete_asset(ctx, old.id, found[1])
                print(f"  deleted old logo asset {old.id}")
        return 0
    finally:
        await services.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wait-seconds", type=int, default=300)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    return asyncio.run(replace(args.wait_seconds, args.dry_run))


if __name__ == "__main__":
    sys.exit(main())
