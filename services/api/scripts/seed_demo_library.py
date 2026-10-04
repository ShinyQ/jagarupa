"""Seed the demo starter library for `t-umkm-busari` (T069, FR-055, research R17).

Uses the normal ingest path: declare a batch, upload each file, commit (run kind
`library_ingest`, reason `seed`), wait for the run, then apply consent presets and the seed
overrides from the manifest. Idempotent: skips when the tenant already has seeded assets
(`lineage.source == seed`).

Seed overrides: a manifest entry may carry `category` and `productName`. They are applied as a
seller edit through `LibraryService.update_asset` (the PATCH asset path, If-Match on the current
etag), so the auto-categorisation of a fresh ingest is corrected the same way a seller would.
When the final category is a product category and a product (SKU cluster) with the same name
exists, the asset is moved there too. `--apply-overrides` only applies the overrides to the
existing seeded assets (matched by `lineage.fileName`); a second run changes nothing.

Usage: `uv run python -m scripts.seed_demo_library [--wait-seconds 300] [--apply-overrides]`
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import mimetypes
import sys
from pathlib import Path

from app.core.config import DEMO_TENANT_ID, DEMO_USER_ID, SERVICE_ROOT, get_settings
from app.core.errors import JrError
from app.library.models import (
    ConsentRequest,
    CreateBatchFile,
    CreateBatchRequest,
    LibraryAsset,
    UpdateAssetRequest,
)
from app.library.ports import AssetFilter
from app.services import Services
from app.tenancy.context import TenantContext

SEED_DIR = SERVICE_ROOT / "seed" / "library" / DEMO_TENANT_ID
TERMINAL = {"succeeded", "failed", "cancelled", "blocked"}
OVERRIDE_KEYS = ("category", "productName")


def load_manifest(folder: Path = SEED_DIR) -> list[dict]:
    manifest = folder / "manifest.json"
    if not manifest.exists():
        return []
    files = json.loads(manifest.read_text(encoding="utf-8")).get("files", [])
    return [f for f in files if (folder / f["file"]).is_file()]


async def seeded_count(services: Services, ctx: TenantContext) -> int:
    count, cursor = 0, None
    flt = AssetFilter(include_duplicates=True)
    while True:
        items, cursor = await services.library_repo.list_assets(ctx, flt, cursor, 60)
        count += sum(1 for asset, _ in items if asset.lineage.source == "seed")
        if not cursor:
            return count


def seller_ctx(tenant) -> TenantContext:
    return TenantContext.for_member(tenant, DEMO_USER_ID, ["owner"], False, "seed-library")


async def seeded_by_file(services: Services, ctx: TenantContext) -> dict[str, LibraryAsset]:
    """Live seeded assets by lineage file name (newest wins when a file was seeded twice)."""
    found: dict[str, LibraryAsset] = {}
    cursor = None
    flt = AssetFilter(include_duplicates=True)
    while True:
        items, cursor = await services.library_repo.list_assets(ctx, flt, cursor, 60)
        for asset, _ in items:
            if asset.lineage.source != "seed" or asset.status == "deleted":
                continue
            prior = found.get(asset.lineage.fileName)
            if prior is None or asset.createdAt > prior.createdAt:
                found[asset.lineage.fileName] = asset
        if not cursor:
            return found


def _patch(asset: LibraryAsset, entry: dict, clusters: dict[str, str], is_product) -> dict:
    wanted = {k: entry[k] for k in OVERRIDE_KEYS if k in entry}
    patch = {k: v for k, v in wanted.items() if getattr(asset, k) != v}
    category = wanted.get("category", asset.category)
    name = wanted.get("productName", asset.productName)
    target = clusters.get((name or "").casefold())
    if (
        target
        and is_product(category)
        and asset.duplicate.isPrimary
        and asset.skuClusterId != target
    ):
        patch["skuClusterId"] = target
    return patch


async def apply_overrides(services: Services, ctx: TenantContext, entries: list[dict]) -> int:
    """Apply manifest `category` / `productName` overrides as seller edits; returns failures."""
    lib, repo = services.library, services.library_repo
    by_file = await seeded_by_file(services, ctx)
    clusters = {c.name.casefold(): c.id for c, _ in await repo.list_clusters(ctx)}
    changed = unchanged = 0
    failures: list[tuple[str, str]] = []
    for entry in entries:
        if not any(k in entry for k in OVERRIDE_KEYS):
            continue
        asset = by_file.get(entry["file"])
        if asset is None:
            failures.append((entry["file"], "not_seeded"))
            continue
        for _ in range(3):
            found = await repo.get_asset(ctx, asset.id)
            if found is None or found[0].status == "deleted":
                failures.append((entry["file"], "missing"))
                break
            asset, etag = found
            patch = _patch(asset, entry, clusters, lib.config.is_product)
            if not patch:
                unchanged += 1
                break
            try:
                await lib.update_asset(ctx, asset.id, UpdateAssetRequest(**patch), etag)
            except JrError as exc:
                if exc.code == "LIBRARY_CONFLICT":
                    continue
                failures.append((entry["file"], exc.code))
                break
            changed += 1
            print(f"  {entry['file']}: {', '.join(f'{k}={v!r}' for k, v in patch.items())}")
            break
        else:
            failures.append((entry["file"], "LIBRARY_CONFLICT"))
    print(
        f"{DEMO_TENANT_ID}: overrides applied to {changed} assets, {unchanged} already correct, "
        f"failures: {failures or 'none'}"
    )
    return len(failures)


async def overrides_only() -> int:
    entries = load_manifest()
    services = Services.from_cosmos(get_settings())
    try:
        tenant = await services.tenants.system_get_tenant(DEMO_TENANT_ID)
        if tenant is None:
            print(f"{DEMO_TENANT_ID} missing: run scripts.seed_demo_tenants first")
            return 1
        return 1 if await apply_overrides(services, seller_ctx(tenant), entries) else 0
    finally:
        await services.close()


async def seed(wait_seconds: int) -> int:
    entries = load_manifest()
    if not entries:
        print(f"{DEMO_TENANT_ID}: no seed images listed in {SEED_DIR}/manifest.json; skipped")
        return 0
    settings = get_settings()
    services = Services.from_cosmos(settings)
    try:
        tenant = await services.tenants.system_get_tenant(DEMO_TENANT_ID)
        if tenant is None:
            print(f"{DEMO_TENANT_ID} missing: run scripts.seed_demo_tenants first")
            return 1
        ctx = TenantContext.system_for(tenant)
        existing = await seeded_count(services, ctx)
        if existing:
            print(f"{DEMO_TENANT_ID}: {existing} seeded assets already present; skipped")
            return 0

        blobs: dict[str, tuple[bytes, str, dict]] = {}
        files = []
        for n, entry in enumerate(entries):
            data = (SEED_DIR / entry["file"]).read_bytes()
            mime = mimetypes.guess_type(entry["file"])[0] or "image/jpeg"
            client_id = f"seed-{n}"
            blobs[client_id] = (data, mime, entry)
            files.append(
                CreateBatchFile(
                    clientId=client_id,
                    fileName=entry["file"],
                    mime=mime,
                    bytes=len(data),
                    sha256=hashlib.sha256(data).hexdigest(),
                    slot=entry.get("slot", "photo"),
                )
            )
        batch = await services.library.create_batch(
            ctx, CreateBatchRequest(files=files), source="seed"
        )
        assets: dict[str, dict] = {}
        for item in batch.items:
            if item.action != "upload" or not item.assetId:
                continue
            data, mime, entry = blobs[item.clientId]
            await services.library.put_file(ctx, batch.batchId, item.assetId, data, mime)
            assets[item.assetId] = entry
        accepted = await services.library.commit_batch(ctx, batch.batchId)
        print(f"{DEMO_TENANT_ID}: ingest run {accepted.runId} for {len(assets)} files")

        loop = asyncio.get_running_loop()
        deadline = loop.time() + wait_seconds
        while loop.time() < deadline:
            run = await services.runs.get(ctx, accepted.runId)
            if run.state in TERMINAL:
                break
            await asyncio.sleep(2)
        else:
            print("ingest still running; consent presets not applied")
            return 1

        for asset_id, entry in assets.items():
            consent = entry.get("consent")
            if consent not in ("granted", "declined"):
                continue
            view = await services.library.get_asset(ctx, asset_id)
            if view.people.get("consent") == "not_applicable":
                continue
            await services.library.set_consent(
                ctx,
                asset_id,
                ConsentRequest(consent=consent, attestation="library.consent.attest.v1"),
                view.etag,
            )
        failures = await apply_overrides(services, seller_ctx(tenant), entries)
        print(f"{DEMO_TENANT_ID}: seed finished ({run.state})")
        if failures:
            return 1
    finally:
        await services.close()
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wait-seconds", type=int, default=300)
    parser.add_argument(
        "--apply-overrides",
        action="store_true",
        help="only apply manifest category/productName overrides to existing seeded assets",
    )
    args = parser.parse_args()
    if args.apply_overrides:
        return asyncio.run(overrides_only())
    return asyncio.run(seed(args.wait_seconds))


if __name__ == "__main__":
    sys.exit(main())
