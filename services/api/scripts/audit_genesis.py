"""Write `chain.genesis` for every tenant without a hash chain (T015, FR-046, research R8).

Idempotent per tenant: orders the entries written before the chain by `(createdAt, id)`, appends
`chain.genesis {count, digest}` as seq 1 and stamps nothing on the old entries. Run once after
the 010 deploy (post-provision step 62_audit_genesis); the api writes genesis lazily otherwise.

Usage: `uv run python -m scripts.audit_genesis [--tenant t-...]`
"""

from __future__ import annotations

import argparse
import asyncio
import sys

from app.audit.repository import CosmosAuditRepository
from app.audit.service import AuditService
from scripts.audit_tenants import connect, system_ctx, tenant_ids


async def main(tenant: str | None) -> int:
    db, container = connect()
    try:
        service = AuditService(CosmosAuditRepository(container))
        created = 0
        ids = [tenant] if tenant else await tenant_ids(container)
        for tenant_id in ids:
            if await service.ensure_genesis(system_ctx(tenant_id)):
                created += 1
        print(f"audit genesis: {created} created, {len(ids) - created} already chained")
    finally:
        await db.close()
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tenant", default=None)
    sys.exit(asyncio.run(main(parser.parse_args().tenant)))
