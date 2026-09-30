"""Operator purge of audit entries past `retainUntil` (T064, FR-048, FR-049, research R16).

Default `--dry-run` lists what would be removed per tenant. Removal happens only with
`--execute` AND `purge.enabled: true` in `config/audit.yaml` (false in `dev`): entries with
`retainUntil < now` are deleted in `seq` order from the start of the chain (never a gap in the
middle), then `chain.checkpoint {fromSeq, toSeq, lastRemovedHash}` is appended so verification
starts after the removed range. This script is the only delete path and lives outside the api.
Operator Entra login (`az login`), keyless.

Usage: `uv run python -m scripts.audit_purge [--tenant t-...] [--execute]`
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from typing import Any

from app.audit.repository import SCAN_PAGE, CosmosAuditRepository
from app.audit.retention import purge_enabled
from app.audit.service import AuditService
from app.core.ids import iso
from app.db.cosmos import hpk
from scripts.audit_tenants import connect, system_ctx, tenant_ids


async def expired_prefix(repo: Any, ctx: Any, now: str) -> list[dict[str, Any]]:
    """Leading chain entries past retention (stops at the first entry still retained)."""
    out: list[dict[str, Any]] = []
    checkpoint = await repo.latest_checkpoint(ctx)
    start = int(((checkpoint or {}).get("after") or {}).get("toSeq") or 0) + 1
    while True:
        page = await repo.by_seq(ctx, start, start + SCAN_PAGE - 1)
        if not page:
            return out
        for entry in page:
            if entry.get("action") == "chain.checkpoint" or entry.get("retainUntil", "") >= now:
                return out
            out.append(entry)
        start = int(page[-1]["seq"]) + 1


async def purge_tenant(
    service: AuditService, delete: Any, tenant_id: str, execute: bool, now: str | None = None
) -> tuple[int, dict[str, Any] | None]:
    ctx = system_ctx(tenant_id)
    expired = await expired_prefix(service.repo, ctx, now or iso())
    if not expired or not execute:
        return len(expired), None
    for entry in expired:
        await delete(ctx, entry)
    checkpoint = await service.append(
        ctx,
        "chain.checkpoint",
        f"tenant:{tenant_id}",
        after={
            "fromSeq": int(expired[0]["seq"]),
            "toSeq": int(expired[-1]["seq"]),
            "lastRemovedHash": expired[-1]["hash"],
        },
        actor_provider="system",
    )
    return len(expired), checkpoint


async def main(tenant: str | None, execute: bool) -> int:
    if execute and not purge_enabled():
        print("purge.enabled is false in config/audit.yaml; running as a dry run")
        execute = False
    db, container = connect()

    async def delete(ctx: Any, entry: dict[str, Any]) -> None:
        await container.delete_item(entry["id"], partition_key=hpk(ctx.tenant_id, entry["id"]))

    try:
        service = AuditService(CosmosAuditRepository(container))
        ids = [tenant] if tenant else await tenant_ids(container)
        for tenant_id in ids:
            count, _ = await purge_tenant(service, delete, tenant_id, execute)
            verb = "removed" if execute else "would remove"
            print(f"{tenant_id}: {verb} {count} entries past retention")
    finally:
        await db.close()
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tenant", default=None)
    parser.add_argument("--execute", action="store_true", help="delete (needs purge.enabled)")
    parser.add_argument("--dry-run", action="store_true", help="default; listed for clarity")
    args = parser.parse_args()
    sys.exit(asyncio.run(main(args.tenant, args.execute and not args.dry_run)))
