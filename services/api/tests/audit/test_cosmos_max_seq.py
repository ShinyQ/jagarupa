"""`CosmosAuditRepository.max_seq` reads a scalar `SELECT VALUE` row (regression: it used to run
the row through the dict cleaner and fail every chained append once a head existed)."""

from __future__ import annotations

from app.audit.repository import CosmosAuditRepository
from app.tenancy.context import TenantContext
from app.tenancy.models import Tenant


class _Container:
    def __init__(self, rows):
        self.rows = rows
        self.calls = []

    def query_items(self, sql, parameters, partition_key):
        self.calls.append((sql, parameters, partition_key))

        async def gen():
            for row in self.rows:
                yield row

        return gen()


def _ctx() -> TenantContext:
    return TenantContext.system_for(Tenant(tenant_id="_platform", display_name="platform"))


async def test_max_seq_reads_scalar_rows():
    container = _Container([7])
    assert await CosmosAuditRepository(container).max_seq(_ctx()) == 7
    assert container.calls[0][2] == ["_platform"]


async def test_max_seq_empty_or_null_is_zero():
    assert await CosmosAuditRepository(_Container([])).max_seq(_ctx()) == 0
    assert await CosmosAuditRepository(_Container([None])).max_seq(_ctx()) == 0
