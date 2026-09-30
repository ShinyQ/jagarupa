"""Operator: re-run the 011 save step for a finished run (T069, quickstart section 3).

Calls `save_asset` through `McpBackedServices` (MCP first, in-process fallback) for every
composed asset of the run; idempotent (same final asset ids and versions). Keyless: managed
identity or `az login`. Prints ids and codes only.

    uv run python -m scripts.replay_save --tenant t-umkm-busari r-01J...
"""

from __future__ import annotations

import argparse
import asyncio
import sys

from app.core.config import get_settings
from app.tenancy.context import TenantContext


async def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--tenant", required=True)
    parser.add_argument("run_id")
    args = parser.parse_args(argv)
    from app.services import Services

    services = Services.from_cosmos(get_settings())
    try:
        tenant = await services.tenants.system_get_tenant(args.tenant)
        if tenant is None or services.mcp_services is None:
            print("tenant not found or campaign library not configured")
            return 1
        ctx = TenantContext.system_for(tenant)
        composed = await services.campaign_library.repo.list_run_docs(
            ctx, args.run_id, "composed_asset"
        )
        if not composed:
            print("no composed assets for this run")
            return 1
        failed = 0
        for doc in composed:
            output, via = await services.mcp_services.save_asset(ctx, doc["id"], args.run_id)
            failed += 0 if output.get("ok") else 1
            print(
                f"{doc['id']} -> {output.get('finalAssetId') or '-'} v{output.get('version')} "
                f"{output.get('reviewStatus')} via={via} error={output.get('errorCode') or '-'}"
            )
        return 1 if failed else 0
    finally:
        await services.close()


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
