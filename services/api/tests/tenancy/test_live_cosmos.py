"""Live variant (T044): the same isolation guarantees against the real dev Cosmos (feature 002).
Skipped unless JR_LIVE_TESTS=1 with `az login` and services/api/.env filled from azd."""

from __future__ import annotations

import pytest

from app.core.config import DEMO_TENANT_ID, get_settings
from app.core.errors import JrError
from app.services import Services
from app.tenancy.context import TenantContext

pytestmark = pytest.mark.live


async def test_demo_tenant_seeded_and_runs_are_partition_scoped():
    services = Services.from_cosmos(get_settings())
    try:
        await services.tenancy.ensure_demo_tenant()
        tenant = await services.tenants.system_get_tenant(DEMO_TENANT_ID)
        assert tenant is not None and tenant.demo
        ctx = TenantContext.system_for(tenant)
        other = TenantContext.system_for(tenant.model_copy(update={"tenant_id": "t-live-other"}))
        for run in await services.run_repo.list(ctx, 5):
            assert await services.run_repo.get(other, run.id) is None
        with pytest.raises(JrError):
            await services.tenants.get(other)
    finally:
        await services.close()
