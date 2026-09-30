"""FR-019, FR-021: tenant-owned repository operations require a TenantContext and use the tenant
partition; only `system_` methods are exempt, and only recovery may query across partitions."""

from __future__ import annotations

import inspect

import pytest

from app.credits.repository import CosmosLedgerRepository, LedgerRepository
from app.runs.repository import CosmosRunRepository, RunRepository
from app.tenancy.audit import AuditRepository, CosmosAuditRepository
from app.tenancy.repository import CosmosTenantRepository, TenantRepository

TENANT_OWNED = [
    (TenantRepository, CosmosTenantRepository),
    (RunRepository, CosmosRunRepository),
    (LedgerRepository, CosmosLedgerRepository),
    (AuditRepository, CosmosAuditRepository),
]
CROSS_PARTITION_ALLOWED = {("CosmosRunRepository", "system_list_unfinished")}


def _public_methods(cls):
    return [
        (name, fn)
        for name, fn in inspect.getmembers(cls, inspect.isfunction)
        if not name.startswith("_")
    ]


@pytest.mark.parametrize(("protocol", "impl"), TENANT_OWNED, ids=lambda c: c.__name__)
def test_tenant_owned_methods_take_context_first(protocol, impl):
    for cls in (protocol, impl):
        for name, fn in _public_methods(cls):
            if name.startswith("system_"):
                continue
            params = list(inspect.signature(fn).parameters.values())
            assert len(params) >= 2 and params[1].name == "ctx", f"{cls.__name__}.{name}"
            annotation = params[1].annotation
            label = annotation if isinstance(annotation, str) else annotation.__name__
            assert label == "TenantContext", f"{cls.__name__}.{name}"


@pytest.mark.parametrize(("protocol", "impl"), TENANT_OWNED, ids=lambda c: c.__name__)
def test_queries_are_partition_scoped(protocol, impl):  # noqa: ARG001
    for name, fn in _public_methods(impl):
        source = inspect.getsource(fn)
        if "query_items(" not in source:
            continue
        if (impl.__name__, name) in CROSS_PARTITION_ALLOWED:
            continue
        assert "partition_key=[ctx.tenant_id]" in source, f"{impl.__name__}.{name}"
        assert "@t" in source and "ctx.tenant_id" in source


def test_point_reads_use_context_partition():
    for impl in (CosmosRunRepository, CosmosLedgerRepository):
        for name, fn in _public_methods(impl):
            source = inspect.getsource(fn)
            if "read_item(" in source:
                assert "hpk(ctx.tenant_id" in source, f"{impl.__name__}.{name}"
