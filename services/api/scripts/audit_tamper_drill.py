"""Tamper drill on a disposable test tenant (T065, SC for US6).

Seeds entries through the chained `AuditService`, alters one entry and deletes another directly
in Cosmos, runs full verification (expects `broken` at the altered position), then removes every
document of the drill tenant. Never touches a real tenant: the id is always `t-drill-<random>`.

Usage: `uv run python -m scripts.audit_tamper_drill`
"""

from __future__ import annotations

import asyncio
import secrets
import sys

from app.audit.repository import CosmosAuditRepository
from app.audit.service import AuditService
from app.audit.verify import ChainVerifier
from app.db.cosmos import hpk
from scripts.audit_tenants import connect, system_ctx


async def main() -> int:
    tenant_id = f"t-drill-{secrets.token_hex(4)}"
    db, container = connect()
    ctx = system_ctx(tenant_id)
    ok = False
    try:
        service = AuditService(CosmosAuditRepository(container))
        for i in range(10):
            await service.append(ctx, "settings.updated", f"drill:{i}", after={"i": i})
        intact = await ChainVerifier(service).verify(ctx, "full")
        entries = await service.repo.by_seq(ctx, 1, 20)
        altered = entries[4]
        await container.replace_item(altered["id"], {**altered, "after": {"i": 999}})
        deleted = entries[7]
        await container.delete_item(deleted["id"], partition_key=hpk(tenant_id, deleted["id"]))
        broken = await ChainVerifier(AuditService(CosmosAuditRepository(container))).verify(
            ctx, "full"
        )
        ok = (
            intact["status"] == "intact"
            and broken["status"] == "broken"
            and broken["firstBreakSeq"] == altered["seq"]
            and broken["breakKind"] == "content_changed"
        )
        verdict = "PASS" if ok else "FAIL"
        print(
            f"drill {tenant_id}: before={intact['status']} after={broken['status']} "
            f"at seq {broken['firstBreakSeq']} ({broken['breakKind']}) -> {verdict}"
        )
    finally:
        rows = container.query_items(
            "SELECT c.id FROM c WHERE c.tenantId = @t",
            parameters=[{"name": "@t", "value": tenant_id}],
            partition_key=[tenant_id],
        )
        async for row in rows:
            await container.delete_item(row["id"], partition_key=hpk(tenant_id, row["id"]))
        await db.close()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
