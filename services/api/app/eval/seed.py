"""Eval tenant seeder (feature 016 T018, FR-006, research R5).

Creates or updates the eval tenant `t-jr-eval` (plan `eval`, credit grant, no active member) from
a golden set version, the way the demo seed scripts do: product photos from the platform golden
prefix go through the normal 003 library ingestion (batch, upload, commit, `library_ingest` run),
the brand kit through a real 004 `brand_kit` run, and the regulated profile (halal certificate and
registrations on file) through the 004 service. Idempotent: products already mapped to a ready SKU
cluster are kept. The report lists every product with `runnable` and a reason; products whose
photos are pending or missing in Blob are not runnable (eval runs skip their briefs).
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from app.core.ids import iso
from app.eval.context import EVAL_USER_ID, EvalContext
from app.eval.golden import GoldenSet
from app.eval.repository import EvalRepository
from app.tenancy.models import Membership, Tenant

if TYPE_CHECKING:
    from app.eval.blobs import EvalBlobStore
    from app.services import Services
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)

TERMINAL = {"succeeded", "failed", "cancelled", "blocked"}
BRAND_CATEGORY = {
    "food": "makanan_olahan",
    "beverage": "minuman",
    "cosmetics": "kosmetik",
    "fashion": "fashion_batik",
    "craft": "kerajinan",
    "herbal": "minuman",
}


@dataclass
class SeedReport:
    datasetVersion: str
    tenantCreated: bool = False
    brandKit: str = "skipped"
    products: dict[str, dict[str, Any]] = field(default_factory=dict)

    @property
    def runnable(self) -> list[str]:
        return sorted(k for k, v in self.products.items() if v.get("runnable"))

    def lines(self) -> list[str]:
        out = [
            f"eval tenant seed {self.datasetVersion}: created={self.tenantCreated} "
            f"brandKit={self.brandKit} runnable={len(self.runnable)}/{len(self.products)}"
        ]
        for ref, row in sorted(self.products.items()):
            mark = "ok  " if row.get("runnable") else "SKIP"
            out.append(f"  {mark} {ref} {row.get('skuClusterId') or '-'} {row.get('reason') or ''}")
        return out


class EvalTenantSeeder:
    def __init__(
        self, services: Services, repo: EvalRepository, blobs: EvalBlobStore | None
    ) -> None:
        self.services = services
        self.repo = repo
        self.blobs = blobs
        self.settings = services.settings

    async def ensure_tenant(self) -> tuple[TenantContext, bool]:
        tenant_id = self.settings.eval_tenant_id
        existing = await self.services.tenants.system_get_tenant(tenant_id)
        if existing is not None:
            return EvalContext.for_tenant(existing, "eval-seed"), False
        now = iso()
        settings = self.services.catalog.default_settings("id")
        tenant = Tenant(
            tenant_id=tenant_id,
            display_name="JagaRupa Eval",
            plan="eval",
            settings=settings,
            created_at=now,
            updated_at=now,
            created_by=EVAL_USER_ID,
        )
        # The system actor holds no active membership: no request can ever act for this tenant.
        membership = Membership(
            tenant_id=tenant_id, user_id=EVAL_USER_ID, status="removed", created_at=now
        )
        created = await self.services.tenants.system_create_tenant(tenant, membership)
        ctx = EvalContext.for_tenant(tenant, "eval-seed")
        if created:
            grant = self.services.platform.plan("eval").grant_credits
            if grant:
                await self.services.ledger.grant(ctx, grant, "eval_grant")
            await self.services.audit.record(
                ctx,
                "tenant.created",
                target=f"tenant:{tenant_id}",
                after={"plan": "eval", "owner": EVAL_USER_ID},
                actor_provider="system",
            )
        return ctx, created

    async def upload_photos(self, golden: GoldenSet, folder: Any) -> list[str]:
        """Upload delivered photo files from `folder` to their platform blob paths."""
        if self.blobs is None:
            return []
        done = []
        for ref, photo in golden.photos.items():
            if not golden.photo_delivered(ref):
                continue
            path = folder / photo["blobPath"].rsplit("/", 1)[1]
            if not path.is_file():
                continue
            data = path.read_bytes()
            if hashlib.sha256(data).hexdigest() != photo["sha256"]:
                raise ValueError(f"{ref}: file sha256 differs from golden-set.yaml")
            await self.blobs.put(photo["blobPath"], data, "image/jpeg")
            done.append(ref)
        return done

    async def seed(self, golden: GoldenSet, wait_seconds: int = 300) -> SeedReport:
        ctx, created = await self.ensure_tenant()
        report = SeedReport(golden.version, tenantCreated=created)
        previous = ((await self.repo.get_seed(golden.version)) or {}).get("products") or {}
        pending: dict[str, tuple[bytes, dict[str, Any]]] = {}
        for ref, product in golden.products.items():
            kept = previous.get(ref) or {}
            if kept.get("runnable") and await self._still_ready(ctx, kept):
                report.products[ref] = kept
                continue
            if not golden.product_photos_delivered(ref):
                report.products[ref] = {"runnable": False, "reason": "photo_pending"}
                continue
            photo = golden.photos[product["photoRefs"][0]]
            data = await self.blobs.read(photo["blobPath"]) if self.blobs is not None else None
            if data is None or hashlib.sha256(data).hexdigest() != photo["sha256"]:
                report.products[ref] = {"runnable": False, "reason": "photo_missing_in_blob"}
                continue
            pending[ref] = (data, product)
        if pending:
            report.products.update(await self._ingest(ctx, pending, wait_seconds))
        report.brandKit = await self._brand_kit(ctx, golden, wait_seconds)
        await self._regulated(ctx, golden, report)
        await self.repo.put_seed(
            {"datasetVersion": golden.version, "products": report.products, "seededAt": iso()}
        )
        return report

    async def _still_ready(self, ctx: TenantContext, row: dict[str, Any]) -> bool:
        library = self.services.library
        if library is None or not row.get("assetId"):
            return False
        try:
            view = await library.get_asset(ctx, row["assetId"])
        except Exception:  # noqa: BLE001 - deleted or unreadable: seed again
            return False
        return (
            view.skuClusterId == row.get("skuClusterId")
            and (view.cutout or {}).get("status") == "ready"
        )

    async def _wait(self, ctx: TenantContext, run_id: str, seconds: int) -> str:
        loop = asyncio.get_running_loop()
        deadline = loop.time() + seconds
        while loop.time() < deadline:
            run = await self.services.runs.get(ctx, run_id)
            if run.state in TERMINAL:
                return run.state
            await asyncio.sleep(2)
        return "timeout"

    async def _ingest(
        self,
        ctx: TenantContext,
        pending: dict[str, tuple[bytes, dict[str, Any]]],
        wait_seconds: int,
    ) -> dict[str, dict[str, Any]]:
        from app.library.models import CreateBatchFile, CreateBatchRequest

        library = self.services.library
        if library is None:
            return {ref: {"runnable": False, "reason": "library_unavailable"} for ref in pending}
        files = [
            CreateBatchFile(
                clientId=ref,
                fileName=f"{ref}.jpg",
                mime="image/jpeg",
                bytes=len(data),
                sha256=hashlib.sha256(data).hexdigest(),
                slot="photo",
            )
            for ref, (data, _) in pending.items()
        ]
        batch = await library.create_batch(ctx, CreateBatchRequest(files=files), source="seed")
        assets: dict[str, str] = {}
        for item in batch.items:
            if item.assetId:
                assets[item.clientId] = item.assetId
            if item.action == "upload" and item.assetId:
                await library.put_file(
                    ctx, batch.batchId, item.assetId, pending[item.clientId][0], "image/jpeg"
                )
        accepted = await library.commit_batch(ctx, batch.batchId)
        state = await self._wait(ctx, accepted.runId, wait_seconds)
        out: dict[str, dict[str, Any]] = {}
        for ref in pending:
            asset_id = assets.get(ref)
            if asset_id is None:
                out[ref] = {"runnable": False, "reason": "not_ingested"}
                continue
            view = await library.get_asset(ctx, asset_id)
            ready = (view.cutout or {}).get("status") == "ready" and bool(view.skuClusterId)
            out[ref] = {
                "runnable": ready,
                "reason": None if ready else f"cutout_not_ready ({state})",
                "assetId": asset_id,
                "skuClusterId": view.skuClusterId,
            }
        return out

    async def _brand_kit(self, ctx: TenantContext, golden: GoldenSet, wait_seconds: int) -> str:
        brand = self.services.brand
        if brand is None:
            return "brand_unavailable"
        status = await brand.status(ctx)
        if status.activeVersion and status.activeVersion >= 1:
            return f"v{status.activeVersion}"
        if status.draft is None:
            sugg = await brand.suggest_inputs(ctx)
            if len(sugg.productAssetIds) < sugg.minProducts:
                return "not_enough_products"
            first = next(iter(golden.brands.values()))
            raw = {
                "logoAssetId": sugg.logoAssetId,
                "noLogo": sugg.logoAssetId is None,
                "productAssetIds": sugg.productAssetIds,
                "businessName": first["name"],
                "answers": {
                    "category": BRAND_CATEGORY.get(first["category"], "lainnya"),
                    "targetBuyer": "Pembeli online di kota besar Indonesia",
                    "toneWords": [first["brandKitSeed"]["voice"]],
                    "halal": "belum",
                    "registration": "pirt",
                    "channels": ["shopee", "instagram", "whatsapp"],
                },
                "replaceDraft": True,
                "reason": "seed",
            }
            accepted = await self.services.runs.start(
                ctx, "brand_kit", raw, permission="brand.write"
            )
            state = await self._wait(ctx, accepted.runId, wait_seconds)
            if state != "succeeded":
                return f"kit_run_{state}"
        draft = await brand.get_draft(ctx)
        summary = await brand.confirm_draft(ctx, draft.etag, origin_kind="seed")
        return f"v{summary.version}"

    async def _regulated(self, ctx: TenantContext, golden: GoldenSet, report: SeedReport) -> None:
        """Halal certificates and registrations on file for the seeded products (fictional)."""
        brand = self.services.brand
        if brand is None:
            return
        from app.brand.models import HalalCertificateIn, RegistrationIn, RegulatedProfilePut

        certs, regs = [], []
        for ref, product in golden.products.items():
            sku = (report.products.get(ref) or {}).get("skuClusterId")
            if not sku:
                continue
            cert = product.get("halalCertificate")
            if cert:
                certs.append(
                    HalalCertificateIn(
                        number=cert["number"],
                        issuer="BPJPH",
                        expiresAt=cert["validUntil"],
                        skuClusterIds=[sku],
                    )
                )
            if product.get("pirt"):
                regs.append(RegistrationIn(skuClusterId=sku, type="PIRT", number=product["pirt"]))
            elif product.get("bpomNumber"):
                regs.append(
                    RegistrationIn(skuClusterId=sku, type="BPOM_NA", number=product["bpomNumber"])
                )
        if not certs and not regs:
            return
        current = await brand.get_regulated(ctx)
        body = RegulatedProfilePut(halalCertificates=certs, registrations=regs, attestation=True)
        await brand.put_regulated(ctx, body, current.etag)
