"""Backfill `productName`, `finalScore` and `campaignLabel` on approved campaign entries (017).

Entries approved before 2026-10-04 lack `productName` (the card fell back to the raw label, such
as "Keripik Pedas - harbolnas 11 11") and carry `finalScore` 0 (the composed asset has no
`finalVerdictRef`, so the score was never read). This recomputes the fields with the current
`campaign_fields` for every non-deleted `approved_campaign` record of the tenant, writes the
changed ones and re-pushes the search documents (`reconcile`). Dry run by default.

Usage:
  uv run python -m scripts.backfill_approved_campaign_fields [--tenant t-umkm-busari] [--confirm]
"""

from __future__ import annotations

import argparse
import asyncio
import sys

from app.core.config import DEMO_TENANT_ID, get_settings
from app.services import Services
from app.tenancy.context import TenantContext

FIELDS = ("productName", "finalScore", "campaignLabel")


async def backfill(tenant_id: str, confirm: bool) -> int:
    services = Services.from_cosmos(get_settings())
    try:
        tenant = await services.tenants.system_get_tenant(tenant_id)
        if tenant is None:
            print(f"{tenant_id}: tenant not found")
            return 1
        ctx = TenantContext.system_for(tenant)
        library = services.campaign_library
        if library is None:
            print("campaign library is not wired")
            return 1
        changed = 0
        for record in await library.repo.list_approved(ctx):
            asset_id = record.get("composedAssetId")
            role = record.get("approvedRole")
            if not asset_id or role not in ("composed", "base"):
                continue
            fresh = await library.campaign_fields(
                ctx, asset_id, role, str(record.get("approvedAt") or "")
            )
            update = {k: fresh.get(k) for k in FIELDS if fresh.get(k) != record.get(k)}
            if not update:
                continue
            changed += 1
            print(f"{record['id']} ({role}, {record.get('channelId')}): {update}")
            if confirm:
                await library.repo.put_approved(ctx, {**record, **update})
        if confirm and changed:
            print(f"reconcile: {await library.reconcile(ctx)} index documents re-pushed")
        print(f"{changed} entries {'updated' if confirm else 'to update (dry run)'}")
        return 0
    finally:
        await services.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--tenant", default=DEMO_TENANT_ID)
    parser.add_argument("--confirm", action="store_true", help="write (default is a dry run)")
    args = parser.parse_args()
    sys.exit(asyncio.run(backfill(args.tenant, args.confirm)))


if __name__ == "__main__":
    main()
