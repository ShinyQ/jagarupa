"""Backfill `product.name` on campaign brand snapshots that predate it (017 polish).

Runs made before the snapshot stored the product name lose their title in History once their
SKU cluster is removed (for example after `reset_demo_library`). For each campaign run of the
tenant whose snapshot has no `product.name`, this sets it from the live SKU cluster name, or
from an explicit `--name <runId>=<name>` when the cluster no longer exists. Dry run by default.

Usage:
  uv run python -m scripts.backfill_snapshot_product_names [--tenant t-umkm-busari]
      [--name r-...=Keripik] [--confirm]
"""

from __future__ import annotations

import argparse
import asyncio
import sys

from app.core.config import DEMO_TENANT_ID, get_settings
from app.services import Services
from app.tenancy.context import TenantContext

CAMPAIGN_KINDS = {"campaign", "campaign_replay"}


def parse_names(values: list[str]) -> dict[str, str]:
    names: dict[str, str] = {}
    for value in values:
        run_id, sep, name = value.partition("=")
        if not sep or not run_id.startswith("r-") or not name.strip():
            raise SystemExit(f"--name must look like r-...=Product name (got {value!r})")
        names[run_id] = name.strip()[:80]
    return names


async def backfill(tenant_id: str, names: dict[str, str], confirm: bool) -> int:
    services = Services.from_cosmos(get_settings())
    try:
        tenant = await services.tenants.system_get_tenant(tenant_id)
        if tenant is None:
            print(f"{tenant_id}: tenant not found")
            return 1
        ctx = TenantContext.system_for(tenant)
        repo = services.campaign_deps.repo
        library = services.library_repo
        runs = await services.run_repo.list(ctx, 200)
        changed = 0
        for run in runs:
            if run.kind not in CAMPAIGN_KINDS:
                continue
            snapshot_id = (run.campaign or {}).get("brandSnapshotId")
            if not snapshot_id:
                continue
            snap = await repo.get_doc(ctx, snapshot_id, "campaign_brand_snapshot")
            if not snap or snap.get("runId") != run.id:
                continue
            product = dict(snap.get("product") or {})
            if product.get("name"):
                continue
            name = names.get(run.id)
            sku = product.get("skuClusterId") or (run.input or {}).get("productSkuClusterId")
            if name is None and sku:
                found = await library.get_cluster(ctx, sku)
                if found is not None and found[0].tenantId == ctx.tenant_id:
                    name = (found[0].name or "").strip()[:80] or None
            if not name:
                print(f"{run.id}: no name (cluster {sku} gone); pass --name {run.id}=<name>")
                continue
            print(f"{run.id}: product.name -> {name!r}" + ("" if confirm else " (dry run)"))
            if confirm:
                await repo.put_doc(ctx, {**snap, "product": {**product, "name": name}})
            changed += 1
        print(f"{tenant_id}: {changed} snapshot(s) {'updated' if confirm else 'to update'}")
        return 0
    finally:
        await services.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--tenant", default=DEMO_TENANT_ID)
    parser.add_argument("--name", action="append", default=[])
    parser.add_argument("--confirm", action="store_true")
    args = parser.parse_args()
    return asyncio.run(backfill(args.tenant, parse_names(args.name), args.confirm))


if __name__ == "__main__":
    sys.exit(main())
