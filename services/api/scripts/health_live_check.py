"""Live check of the brand health dashboard on `dev` (feature 013, T050, T087, SC-002, SC-003).

Runs in-process against the `dev` Cosmos account (keyless, `az login` or managed identity) with the
production `HealthService`; starts no image runs and writes nothing except the operator view audit
entry when `--ops` is set. Checks:

- tenancy: as `t-umkm-busari`, the brand id of the second seller tenant answers `BRAND_NOT_FOUND`
  and the two option lists share no brand id;
- values: dashboard run count and credits equal direct Cosmos reads for both tenants;
- eval tile and seller card load;
- timings: cold and cached snapshot (SC-002: p95 3 s cold, 1 s cached) and operator overview.

    uv run python -m scripts.health_live_check --tenant-b t-umkm-other [--days 30] [--ops]

Environment: read through `app.core.config.Settings` (`AZURE_COSMOS_ENDPOINT`,
`AZURE_COSMOS_DATABASE`, `APP_ENV`, ...); `JR_LIVE_TENANT_B` is the default for
`--tenant-b`. Without a second tenant the tenancy checks are skipped with a notice.
Exits 1 on any failed check.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
import time
from typing import Any

from app.core.config import DEMO_TENANT_ID
from app.core.errors import JrError

COLD_MAX_S = 3.0
WARM_MAX_S = 1.0


class Report:
    def __init__(self) -> None:
        self.rows: list[tuple[str, bool, str]] = []

    def check(self, name: str, ok: bool, detail: str = "") -> None:
        self.rows.append((name, ok, detail))
        print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}")

    @property
    def failed(self) -> bool:
        return any(not ok for _, ok, _ in self.rows)


def build(settings: Any) -> tuple[Any, Any, Any, Any]:
    from app.channels.catalog import catalog as channel_catalog
    from app.db.cosmos import CosmosDb
    from app.health.config import HealthConfig
    from app.health.ops import OperatorHealthService
    from app.health.reducers.cost import FxTable
    from app.health.service import HealthService
    from app.health.sources import CosmosHealthSources
    from app.images.catalog import ImageCatalog
    from app.images.pricing import PriceTable
    from app.tenancy.audit import AuditWriter, CosmosAuditRepository
    from app.tenancy.repository import CosmosTenantRepository

    db = CosmosDb.connect(settings)
    config = HealthConfig.from_settings(settings)
    table = PriceTable.load(settings.image_pricing_path)
    fx = FxTable(
        table.price_table_version,
        float(table.fx_idr_per_usd),
        {table.price_table_version: float(table.fx_idr_per_usd)},
    )
    sources = CosmosHealthSources(
        db["runs"],
        db["usage_ledger"],
        db["audit"],
        db["brands"],
        db["tenants"],
        max_docs=config.metrics.max_docs,
    )
    audit = AuditWriter(CosmosAuditRepository(db["audit"]))
    health = HealthService(
        sources, config, fx, ImageCatalog.load(settings), channel_catalog(), audit
    )
    ops = OperatorHealthService(health, sources, audit, settings)
    return db, health, ops, CosmosTenantRepository(db["tenants"])


async def direct_counts(db: Any, tenant_id: str, start: str, end: str) -> tuple[int, int | None]:
    runs = db["runs"].query_items(
        "SELECT VALUE COUNT(1) FROM c WHERE c.tenantId = @t AND c.type = 'run' "
        "AND (c.kind = 'campaign' OR c.kind = 'campaign_replay') "
        "AND c.createdAt >= @from AND c.createdAt < @to",
        parameters=[
            {"name": "@t", "value": tenant_id},
            {"name": "@from", "value": start},
            {"name": "@to", "value": end},
        ],
        partition_key=[tenant_id],
    )
    count = [n async for n in runs]
    balance = db["usage_ledger"].query_items(
        "SELECT c.available FROM c WHERE c.tenantId = @t AND c.type = 'credit_balance'",
        parameters=[{"name": "@t", "value": tenant_id}],
        partition_key=[tenant_id],
    )
    docs = [d async for d in balance]
    return int(count[0] if count else 0), (int(docs[0]["available"]) if docs else None)


async def run(tenant_b: str | None, days: int, with_ops: bool) -> int:
    from app.core.config import get_settings
    from app.health.ops import OpsContext, platform_context
    from app.tenancy.context import TenantContext

    settings = get_settings()
    db, health, ops, tenants = build(settings)
    report = Report()
    try:
        contexts = {}
        for tenant_id in (DEMO_TENANT_ID, *([tenant_b] if tenant_b else [])):
            tenant = await tenants.system_get_tenant(tenant_id)
            if tenant is None:
                report.check(f"tenant {tenant_id} exists", False)
                return 1
            contexts[tenant_id] = TenantContext.system_for(tenant)
        a = contexts[DEMO_TENANT_ID]
        today = health.today()
        frm = (today.fromordinal(today.toordinal() - days + 1)).isoformat()

        # Tenancy (needs a second seller tenant)
        if tenant_b is None:
            print("SKIP  tenancy checks: set JR_LIVE_TENANT_B or --tenant-b for a second tenant")
            options_b = None
        else:
            options_b = await health.options(contexts[tenant_b])
        options_a = await health.options(a)
        brands_b = {o.id for o in options_b.brands} if options_b else set()
        brands_a = {o.id for o in options_a.brands}
        if options_b is not None:
            report.check("option brand lists disjoint", not (brands_a & brands_b))
        for foreign in sorted(brands_b):
            try:
                await health.parse(a, frm, None, foreign)
                report.check("foreign brand refused", False, foreign)
            except JrError as exc:
                report.check("foreign brand refused", exc.code == "BRAND_NOT_FOUND", exc.code)

        # Values and timings
        for tenant_id, ctx in contexts.items():
            query = await health.parse(ctx, frm, None)
            started = time.monotonic()
            snap = await health.tenant_snapshot(ctx, query, force=True)
            cold = time.monotonic() - started
            started = time.monotonic()
            await health.tenant_snapshot(ctx, query)
            warm = time.monotonic() - started
            runs, available = await direct_counts(
                db, tenant_id, query.window.start, query.window.end
            )
            got = {m.metricId: m.value for m in snap.summary}
            report.check(f"{tenant_id} runs", got["runs"] == runs, f"{got['runs']} vs {runs}")
            report.check(
                f"{tenant_id} credits",
                available is None or snap.credits.available == available,
                f"{snap.credits.available} vs {available}",
            )
            report.check(f"{tenant_id} cold snapshot", cold <= COLD_MAX_S, f"{cold:.2f} s")
            report.check(f"{tenant_id} cached snapshot", warm <= WARM_MAX_S, f"{warm:.3f} s")
            card = await health.seller_card(ctx, "month")
            same = card.creditsAvailable == snap.credits.available
            report.check(f"{tenant_id} seller card", same)
            report.check(f"{tenant_id} no tenant id", "tenantId" not in snap.model_dump_json())
        tile = await health.eval_tile(a)
        report.check("eval tile", True, "latest present" if tile.latest else "empty state")

        if with_ops:
            user = os.environ.get("JR_LIVE_OPS_USER", "u-live-check")
            ctx = OpsContext(user, "live-check", platform_context(user, "live-check"))
            started = time.monotonic()
            overview = await ops.overview(ctx, ops.parse(frm, None, None, None), force=True)
            elapsed = time.monotonic() - started
            report.check("operator overview", overview.tenantsIncluded >= 1, f"{elapsed:.2f} s")
    finally:
        await db.close()
    return 1 if report.failed else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Brand health live check on dev")
    parser.add_argument("--tenant-b", default=os.environ.get("JR_LIVE_TENANT_B", ""))
    parser.add_argument("--days", type=int, default=30)
    parser.add_argument("--ops", action="store_true", help="also time the operator overview")
    args = parser.parse_args(argv)
    tenant_b = args.tenant_b or None
    if tenant_b is not None and not tenant_b.startswith("t-"):
        parser.error("--tenant-b (or JR_LIVE_TENANT_B) must be a seller tenant id")
    return asyncio.run(run(tenant_b, args.days, args.ops))


if __name__ == "__main__":
    sys.exit(main())
