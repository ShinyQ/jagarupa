"""Restart recovery (FR-046, research R9): runs left `queued` or `running` by a previous process are
failed with `SYSTEM_RESTART`, refunded, and given a terminal event so streams end cleanly."""

from __future__ import annotations

import logging

from app.runs.service import RunService
from app.tenancy.context import TenantContext
from app.tenancy.repository import TenantRepository

logger = logging.getLogger(__name__)


async def recover_interrupted_runs(service: RunService, tenants: TenantRepository) -> int:
    recovered = 0
    for run in await service.runs.system_list_unfinished():
        if service.registry.get(run.tenantId, run.id) is not None:
            continue
        tenant = await tenants.system_get_tenant(run.tenantId)
        if tenant is None:
            logger.warning("Skipping run %s: tenant missing", run.id)
            continue
        ctx = TenantContext.system_for(tenant)
        try:
            settlement = await service.ledger.refund(
                ctx, run.id, run.credits.reserved, "system_restart"
            )
            await service.write_terminal(
                ctx, run, "failed", "system_restart", "SYSTEM_RESTART", settlement
            )
            recovered += 1
        except Exception:
            logger.exception("Recovery failed for run %s", run.id)
    if recovered:
        logger.info("Recovered %d interrupted runs", recovered)
    return recovered
