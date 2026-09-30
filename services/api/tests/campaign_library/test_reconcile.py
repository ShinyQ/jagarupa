"""T040 (FR-047): the reconciler re-pushes `indexed: false` final assets and restores the 011
fields of `approved_campaign` entries from the primary records."""

from __future__ import annotations

import pytest

from tests.conftest import TENANT_A
from tests.tenancy.cross_tenant_tools import FIXTURES, build_tool_env

A = FIXTURES[TENANT_A]


@pytest.fixture
async def tools():
    built = await build_tool_env()
    yield built
    await built.env.services.runs.shutdown()


async def test_reconcile_repairs_final_and_approved_entries(tools):
    services = tools.env.services
    ctx = tools.env.ctx(TENANT_A)
    tools.search.fail = False
    outcome = await services.final_assets.save(ctx, A["composed"], f"{A['run']}:{A['composed']}")
    key = (TENANT_A, outcome.doc["id"])
    tools.repo.assets[key]["indexed"] = False
    tools.search.entries.pop(key, None)
    tools.search.entries.pop((TENANT_A, A["approved_base"]), None)
    repaired = await services.campaign_library.reconcile(ctx)
    assert repaired >= 2
    assert tools.repo.assets[key]["indexed"] is True
    assert tools.search.entries[key]["kind"] == "final"
    restored = tools.search.entries[(TENANT_A, A["approved_base"])]
    assert restored["approvedRole"] == "base" and restored["campaignId"] == A["campaign"]
    assert all(d["tenantId"] == TENANT_A for d in tools.search.upserts)
