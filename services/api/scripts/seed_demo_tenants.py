"""Idempotently seed the demo tenant `t-umkm-busari` (Bu Sari, plan `demo`, 200 credits) and the
demo identity `u-demo` with one owner membership (FR-008, FR-023). No customer data. New tenant
settings use the 002 engine ids and `imageAutoFallback: true` (feature 005). Re-seeding moves an
existing demo tenant to the default UI language `en` (constitution v2.2.0, XII).

Usage: `uv run python -m scripts.seed_demo_tenants`
"""

from __future__ import annotations

import asyncio
import sys

from app.core.config import DEMO_TENANT_ID, get_settings
from app.services import Services
from app.tenancy.service import IdentityClaims


async def seed() -> int:
    settings = get_settings()
    services = Services.from_cosmos(settings)
    try:
        created = await services.tenancy.ensure_demo_tenant()
        resolved = await services.tenancy.resolve(
            IdentityClaims("demo", "demo", "demo", "demo@jagarupa.local", True, "Juri Demo")
        )
        state = "created" if created else "already present"
        print(f"{DEMO_TENANT_ID}: {state}; {resolved.user_id} -> {resolved.active_tenant_id}")
        tenant = await services.tenants.system_get_tenant(DEMO_TENANT_ID)
        if tenant is not None:
            print(
                f"engines: default={tenant.settings.image_engine_default} "
                f"allowed={','.join(tenant.settings.image_engines_allowed)} "
                f"autoFallback={tenant.settings.image_auto_fallback}"
            )
    finally:
        await services.close()
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(seed()))
