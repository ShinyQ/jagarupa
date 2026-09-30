"""Rebuild `kind: library` index entries from the Cosmos records (research R11).

Used after `--recreate-index` or to repair a tenant. Keyless (DefaultAzureCredential).
Usage: `uv run python -m scripts.reindex_library --tenant <tenantId>` or `--all`.
"""

from __future__ import annotations

import argparse
import asyncio
import sys

from app.core.config import get_settings


async def run(tenant: str | None, all_tenants: bool) -> int:
    from app.services import Services
    from app.tenancy.context import TenantContext

    settings = get_settings()
    services = Services.from_cosmos(settings)
    try:
        reconciler = services.library_reconciler
        assert reconciler is not None and services.library_repo is not None
        ids = [tenant] if tenant else await services.library_repo.system_tenants_with_library()
        total = 0
        for tenant_id in ids:
            record = await services.tenants.system_get_tenant(tenant_id)
            if record is None:
                print(f"skip {tenant_id}: unknown tenant")
                continue
            count = await reconciler.reindex_tenant(TenantContext.system_for(record))
            print(f"{tenant_id}: {count} assets re-indexed")
            total += count
        print(f"done: {total} assets across {len(ids)} tenants (all={all_tenants})")
        return 0
    finally:
        await services.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--tenant", help="tenant id, for example t-umkm-busari")
    group.add_argument("--all", action="store_true", help="every tenant with library documents")
    args = parser.parse_args(argv)
    return asyncio.run(run(args.tenant, args.all))


if __name__ == "__main__":
    sys.exit(main())
