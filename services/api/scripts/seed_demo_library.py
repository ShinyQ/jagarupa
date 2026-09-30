"""Seed the demo starter library for `t-umkm-busari` (T069, FR-055, research R17).

Uses the normal ingest path: declare a batch, upload each file, commit (run kind
`library_ingest`, reason `seed`), wait for the run, then apply consent presets from the manifest.
Idempotent: skips when the tenant already has seeded assets (`lineage.source == seed`).

Usage: `uv run python -m scripts.seed_demo_library [--wait-seconds 300]`
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import mimetypes
import sys
from pathlib import Path

from app.core.config import DEMO_TENANT_ID, SERVICE_ROOT, get_settings
from app.library.models import ConsentRequest, CreateBatchFile, CreateBatchRequest
from app.library.ports import AssetFilter
from app.services import Services
from app.tenancy.context import TenantContext

SEED_DIR = SERVICE_ROOT / "seed" / "library" / DEMO_TENANT_ID
TERMINAL = {"succeeded", "failed", "cancelled", "blocked"}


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
        print(f"{DEMO_TENANT_ID}: seed finished ({run.state})")
    finally:
        await services.close()
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wait-seconds", type=int, default=300)
    args = parser.parse_args()
    return asyncio.run(seed(args.wait_seconds))


if __name__ == "__main__":
    sys.exit(main())
