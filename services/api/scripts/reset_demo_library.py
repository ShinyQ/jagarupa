"""Reset the demo starter library for `t-umkm-busari` so a new photo set can be seeded.

Lists every library asset of the demo tenant (primaries, near duplicates, quarantined, failed and
orphaned uploads; tombstones are only counted) plus its product (SKU) clusters and prints a
summary. Default is a dry run. With `--confirm` each asset goes through the normal
`LibraryService.delete_asset` path (If-Match on the current etag, tombstone, blob and search purge,
audit record, cluster refresh). Clusters left without members afterwards are removed through the
same cluster refresh; anything still left is reported. Runs, campaign results and audit records are
never touched. Idempotent: a second run finds nothing to delete.

Usage: `uv run python -m scripts.reset_demo_library [--tenant t-umkm-busari] [--confirm]`
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from collections import Counter

from app.core.config import DEMO_TENANT_ID, get_settings
from app.core.errors import JrError
from app.library.models import LibraryAsset
from app.services import Services
from app.tenancy.context import TenantContext

ALL_LIVE = "c.type = 'library_asset' AND c.status != 'deleted'"
TOMBSTONES = "c.type = 'library_asset' AND c.status = 'deleted'"


async def _assets(services: Services, ctx: TenantContext, where: str) -> list[LibraryAsset]:
    # The repository list hides orphaned uploads, so read the partition with the repo helper.
    return await services.library_repo._assets(ctx, where)  # noqa: SLF001


def _order(asset: LibraryAsset) -> tuple[int, str]:
    # Non-primary duplicates first so deleting a primary does not promote a doomed sibling.
    return (1 if asset.duplicate.isPrimary else 0, asset.createdAt)


def _summary(assets: list[LibraryAsset], clusters: dict[str, str], tombstones: int) -> None:
    print(f"{DEMO_TENANT_ID}: {len(assets)} live library assets, {tombstones} tombstones")
    by_status = Counter(a.status for a in assets)
    by_source = Counter(a.lineage.source for a in assets)
    print(f"  by status: {dict(sorted(by_status.items()))}")
    print(f"  by source: {dict(sorted(by_source.items()))}")
    print(f"  duplicates (non-primary): {sum(1 for a in assets if not a.duplicate.isPrimary)}")
    for a in sorted(assets, key=lambda x: x.createdAt):
        sku = clusters.get(a.skuClusterId or "", a.skuClusterId or "-")
        dup = "" if a.duplicate.isPrimary else f" dup-of={a.duplicate.primaryId}"
        print(
            f"  {a.id} {a.slot:5} {a.status:12} {a.category:16} sku={sku}{dup} "
            f"file={a.lineage.fileName or '-'} src={a.lineage.source}"
        )
    print(f"  product clusters: {len(clusters)}")
    for sku_id, name in sorted(clusters.items(), key=lambda kv: kv[1].lower()):
        print(f"    {sku_id} {name}")


async def reset(tenant_id: str, confirm: bool) -> int:
    if tenant_id != DEMO_TENANT_ID:
        print(f"refusing: only the demo tenant {DEMO_TENANT_ID} may be reset (got {tenant_id})")
        return 2
    services = Services.from_cosmos(get_settings())
    try:
        if services.library is None or services.library_repo is None:
            print("library slice not configured; nothing to do")
            return 1
        tenant = await services.tenants.system_get_tenant(DEMO_TENANT_ID)
        if tenant is None:
            print(f"{DEMO_TENANT_ID} missing; nothing to do")
            return 1
        if not tenant.demo:
            print(f"refusing: {DEMO_TENANT_ID} is not flagged as a demo tenant")
            return 2
        ctx = TenantContext.system_for(tenant)
        lib, repo = services.library, services.library_repo

        assets = await _assets(services, ctx, ALL_LIVE)
        tombstones = len(await _assets(services, ctx, TOMBSTONES))
        clusters = {c.id: c.name for c, _ in await repo.list_clusters(ctx)}
        _summary(assets, clusters, tombstones)
        if not confirm:
            print("dry run: nothing deleted (pass --confirm to delete)")
            return 0

        deleted, failed = 0, []
        for asset in sorted(assets, key=_order):
            for _ in range(3):
                found = await repo.get_asset(ctx, asset.id)
                if found is None or found[0].status == "deleted":
                    break
                try:
                    await lib.delete_asset(ctx, asset.id, found[1])
                    deleted += 1
                    break
                except JrError as exc:
                    if exc.code != "LIBRARY_CONFLICT":
                        failed.append((asset.id, exc.code))
                        break
            else:
                failed.append((asset.id, "LIBRARY_CONFLICT"))
        print(f"deleted {deleted} assets; failures: {failed or 'none'}")

        # Empty clusters are removed by the same refresh delete_asset uses; this sweeps clusters
        # that had no live members to begin with (or were merge stubs).
        for cluster, _ in await repo.list_clusters(ctx):
            await lib._refresh_cluster(ctx, cluster.id)  # noqa: SLF001
        leftover_assets = await _assets(services, ctx, ALL_LIVE)
        leftover_clusters = await repo.list_clusters(ctx)
        print(
            f"left: {len(leftover_assets)} live assets, {len(leftover_clusters)} clusters"
            + "".join(
                f"\n  cluster {c.id} {c.name} members={c.memberCount}" for c, _ in leftover_clusters
            )
        )
        return 0 if not failed and not leftover_assets else 1
    finally:
        await services.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tenant", default=DEMO_TENANT_ID)
    parser.add_argument("--confirm", action="store_true", help="delete (default is a dry run)")
    args = parser.parse_args()
    return asyncio.run(reset(args.tenant, args.confirm))


if __name__ == "__main__":
    sys.exit(main())
