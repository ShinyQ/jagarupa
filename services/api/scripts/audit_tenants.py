"""Shared helpers for the 010 audit operator scripts: the audit container handle and the ids of
tenants that have audit entries (an operator cross-partition read, never used by the api)."""

from __future__ import annotations

from typing import Any

from app.core.config import get_settings
from app.db.cosmos import CosmosDb
from app.tenancy.context import TenantContext
from app.tenancy.models import Tenant


async def tenant_ids(container: Any) -> list[str]:
    rows = container.query_items("SELECT DISTINCT VALUE c.tenantId FROM c")
    return sorted([t async for t in rows if isinstance(t, str)])


def connect() -> tuple[CosmosDb, Any]:
    settings = get_settings()
    db = CosmosDb.connect(settings)
    return db, db["audit"]


def system_ctx(tenant_id: str) -> TenantContext:
    return TenantContext.system_for(Tenant(tenant_id=tenant_id, display_name=tenant_id))
