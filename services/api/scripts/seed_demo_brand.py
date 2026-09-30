"""Seed the demo brand kit for `t-umkm-busari` (004 T058, research R19).

Runs a real `brand_kit` run over the seeded library (reason `seed`), confirms the draft as version
1 with `origin.kind seed` and writes the fictional regulated profile from
`seed/brand/t-umkm-busari.json`. Idempotent: skips when `activeVersion >= 1`. If the library seed
already auto-started a kit run, that run is awaited and its draft is confirmed instead.

Usage: `uv run python -m scripts.seed_demo_brand [--wait-seconds 300]`
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys

from app.brand.models import HalalCertificateIn, RegistrationIn, RegulatedProfilePut
from app.core.config import DEMO_TENANT_ID, DEMO_USER_ID, SERVICE_ROOT, get_settings
from app.services import Services
from app.tenancy.context import TenantContext

SEED_FILE = SERVICE_ROOT / "seed" / "brand" / f"{DEMO_TENANT_ID}.json"
TERMINAL = {"succeeded", "failed", "cancelled", "blocked"}


async def _wait(services: Services, ctx: TenantContext, run_id: str, seconds: int) -> str:
    loop = asyncio.get_running_loop()
    deadline = loop.time() + seconds
    while loop.time() < deadline:
        run = await services.runs.get(ctx, run_id)
        if run.state in TERMINAL:
            return run.state
        await asyncio.sleep(2)
    return "timeout"


async def seed(wait_seconds: int) -> int:
    data = json.loads(SEED_FILE.read_text(encoding="utf-8"))
    services = Services.from_cosmos(get_settings())
    try:
        brand_svc = services.brand
        if brand_svc is None:
            print("brand slice not configured; skipped")
            return 1
        tenant = await services.tenants.system_get_tenant(DEMO_TENANT_ID)
        if tenant is None:
            print(f"{DEMO_TENANT_ID} missing: run scripts.seed_demo_tenants first")
            return 1
        ctx = TenantContext.for_member(tenant, DEMO_USER_ID, ["owner"], False, "seed-brand")
        status = await brand_svc.status(ctx)
        if status.activeVersion and status.activeVersion >= 1:
            print(f"{DEMO_TENANT_ID}: brand kit v{status.activeVersion} already active; skipped")
        else:
            if status.activeKitRunId:
                await _wait(services, ctx, status.activeKitRunId, wait_seconds)
                status = await brand_svc.status(ctx)
            if status.draft is None:
                sugg = await brand_svc.suggest_inputs(ctx)
                if len(sugg.productAssetIds) < sugg.minProducts:
                    print(f"{DEMO_TENANT_ID}: not enough eligible products; seed the library first")
                    return 1
                raw = {
                    "logoAssetId": sugg.logoAssetId,
                    "noLogo": sugg.logoAssetId is None,
                    "productAssetIds": sugg.productAssetIds,
                    "businessName": data["businessName"],
                    "answers": data["answers"],
                    "replaceDraft": True,
                    "reason": "seed",
                }
                accepted = await services.runs.start(
                    ctx, "brand_kit", raw, permission="brand.write"
                )
                state = await _wait(services, ctx, accepted.runId, wait_seconds)
                if state != "succeeded":
                    print(f"{DEMO_TENANT_ID}: kit run ended {state}")
                    return 1
            draft = await brand_svc.get_draft(ctx)
            summary = await brand_svc.confirm_draft(ctx, draft.etag, origin_kind="seed")
            print(f"{DEMO_TENANT_ID}: brand kit v{summary.version} confirmed")
        reg = await brand_svc.get_regulated(ctx)
        if reg.revision == 0 and reg.products:
            skus = [p.skuClusterId for p in reg.products]
            spec = data["regulated"]
            cert = spec["halalCertificate"]
            body = RegulatedProfilePut(
                halalCertificates=[
                    HalalCertificateIn(
                        number=cert["number"],
                        issuer=cert["issuer"],
                        issuedAt=cert["issuedAt"],
                        expiresAt=cert["expiresAt"],
                        skuClusterIds=skus[: cert["products"]],
                    )
                ],
                registrations=[
                    RegistrationIn(
                        skuClusterId=skus[min(spec["registration"]["productIndex"], len(skus) - 1)],
                        type=spec["registration"]["type"],
                        number=spec["registration"]["number"],
                    )
                ],
                attestation=True,
            )
            saved = await brand_svc.put_regulated(ctx, body, reg.etag)
            print(f"{DEMO_TENANT_ID}: regulated profile revision {saved.revision}")
        return 0
    finally:
        await services.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wait-seconds", type=int, default=300)
    args = parser.parse_args()
    return asyncio.run(seed(args.wait_seconds))


if __name__ == "__main__":
    sys.exit(main())
