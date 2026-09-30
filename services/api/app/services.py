"""Composition root: repositories plus the services built on them.

Production wires Cosmos repositories (`Services.from_cosmos`); tests pass in-process doubles of
the same repository protocols (`tests/conftest.py`). There is no runtime mock mode.
"""

from __future__ import annotations

import asyncio
import inspect
import logging
from dataclasses import dataclass, field
from typing import Any

from app.brand.ai import BrandModel
from app.brand.catalogs import catalogs as brand_catalogs
from app.brand.ports import BrandDeps
from app.brand.reconciler import BrandReconciler
from app.brand.repository import BrandRepository
from app.brand.service import BrandService
from app.brand.storage import BrandBlobStore
from app.core.caller_auth import CallerVerifier, EntraCallerVerifier
from app.core.config import Settings
from app.credits.ledger import CreditLedger
from app.credits.pricing import PlatformConfig
from app.credits.repository import CosmosLedgerRepository, LedgerRepository
from app.db.cosmos import CosmosDb
from app.guardrails.input_gate import AllowAllGate, InputGate
from app.images.catalog import ImageCatalog
from app.images.limiter import GateRegistry
from app.images.pricing import PriceTable, Pricing
from app.images.providers.registry import ProviderRegistry
from app.images.quality import ImagePolicy
from app.images.repository import GenerationRepository
from app.images.safety import ContentSafetyPort, ImageSafety
from app.images.scenes import SceneCatalog
from app.images.service import ImageService
from app.images.storage import ImageBlobStore
from app.images.usage import UsageRepository
from app.library.config import load_library_config
from app.library.ports import (
    AiClients,
    LibraryBlobStore,
    LibraryDeps,
    LibraryRepository,
    LibrarySearchIndex,
)
from app.library.reconciler import LibraryReconciler
from app.library.service import LibraryService
from app.queue.fair_queue import FairQueue
from app.runs.events import EventStore
from app.runs.kinds import self_test  # noqa: F401 - registers the self_test kind
from app.runs.kinds.base import Sleep, register
from app.runs.kinds.brand_kit import BrandKitKind
from app.runs.kinds.image_probe import ImageProbeKind
from app.runs.kinds.library_ingest import LibraryIngestKind
from app.runs.repository import (
    CosmosEventRepository,
    CosmosRunRepository,
    EventRepository,
    RunRepository,
)
from app.runs.service import RunService
from app.tenancy.audit import AuditRepository, AuditWriter, CosmosAuditRepository
from app.tenancy.repository import (
    CosmosTenantRepository,
    CosmosUserRepository,
    TenantRepository,
    UserRepository,
)
from app.tenancy.service import TenancyService

logger = logging.getLogger(__name__)


@dataclass
class Services:
    settings: Settings
    tenants: TenantRepository
    users: UserRepository
    run_repo: RunRepository
    event_repo: EventRepository
    ledger_repo: LedgerRepository
    audit_repo: AuditRepository
    caller_verifier: CallerVerifier
    gate: InputGate = field(default_factory=AllowAllGate)
    sleep: Sleep = asyncio.sleep
    closer: Any = None
    library_repo: LibraryRepository | None = None
    library_blobs: LibraryBlobStore | None = None
    library_search: LibrarySearchIndex | None = None
    library_ai: AiClients | None = None
    brand_repo: BrandRepository | None = None
    brand_blobs: BrandBlobStore | None = None
    brand_model: BrandModel | None = None
    image_generations: GenerationRepository | None = None
    image_usage: UsageRepository | None = None
    image_blobs: ImageBlobStore | None = None
    content_safety: ContentSafetyPort | None = None
    image_registry_options: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.platform = PlatformConfig.load(self.settings.platform_config_path)
        self.image_policy = ImagePolicy.load(self.settings.platform_config_path)
        self.catalog = ImageCatalog.load(self.settings)
        self.catalog.auto_fallback_default = self.image_policy.auto_fallback_default
        self.pricing = Pricing(
            PriceTable.load(self.settings.image_pricing_path), self.image_policy, self.catalog
        )
        self.audit = AuditWriter(self.audit_repo)
        self.ledger = CreditLedger(self.ledger_repo)
        self.events = EventStore(self.event_repo)
        self.queue = FairQueue(self.settings.run_global_concurrency)
        self.runs = RunService(
            runs=self.run_repo,
            events=self.events,
            ledger=self.ledger,
            queue=self.queue,
            gate=self.gate,
            audit=self.audit,
            platform=self.platform,
            settings=self.settings,
            sleep=self.sleep,
        )
        self.tenancy = TenancyService(
            tenants=self.tenants,
            users=self.users,
            ledger=self.ledger,
            audit=self.audit,
            catalog=self.catalog,
            platform=self.platform,
            settings=self.settings,
        )
        self.images: ImageService | None = None
        self._wire_images()
        self.brand: BrandService | None = None
        self.brand_deps: BrandDeps | None = None
        self.brand_reconciler: BrandReconciler | None = None
        self.library_deps: LibraryDeps | None = None
        self.library: LibraryService | None = None
        self.library_reconciler: LibraryReconciler | None = None
        if (
            self.library_repo is not None
            and self.library_blobs is not None
            and self.library_search is not None
            and self.library_ai is not None
        ):
            self.library_deps = LibraryDeps(
                settings=self.settings,
                config=load_library_config(str(self.settings.library_config_path)),
                repo=self.library_repo,
                blobs=self.library_blobs,
                search=self.library_search,
                ai=self.library_ai,
                audit=self.audit,
            )
            self.library = LibraryService(self.library_deps, self.runs)
            self.library_reconciler = LibraryReconciler(self.library_deps, self.tenants, self.runs)
            ingest_kind = LibraryIngestKind(self.library_deps)
            register(ingest_kind)
            self._wire_brand(ingest_kind)

    def _wire_images(self) -> None:
        """Feature 005: the image engine layer and the `image_probe` run kind."""
        if self.image_generations is None or self.image_usage is None or self.image_blobs is None:
            return
        safety = ImageSafety(self.content_safety, self.settings.content_safety_blocklist_names)
        self.images = ImageService(
            catalog=self.catalog,
            pricing=self.pricing,
            policy=self.image_policy,
            scenes=SceneCatalog.load(self.settings.image_probe_scenes_path),
            registry=ProviderRegistry(
                self.catalog,
                safety,
                timeout=self.image_policy.client_timeout_seconds,
                **self.image_registry_options,
            ),
            gates=GateRegistry(),
            generations=self.image_generations,
            usage=self.image_usage,
            blobs=self.image_blobs,
            audit=self.audit,
            safety=safety,
        )
        self.runs.images = self.images
        register(ImageProbeKind(self.images, self.platform))

    def _wire_brand(self, ingest_kind: LibraryIngestKind) -> None:
        """Feature 004: the brand slice needs the library (inputs, segmenter) and a model."""
        if (
            self.brand_repo is None
            or self.brand_blobs is None
            or self.brand_model is None
            or self.library_deps is None
        ):
            return
        self.brand_deps = BrandDeps(
            settings=self.settings,
            catalogs=brand_catalogs(),
            repo=self.brand_repo,
            blobs=self.brand_blobs,
            library=self.library_deps,
            model=self.brand_model,
            audit=self.audit,
            users=self.users,
        )
        self.brand = BrandService(self.brand_deps, self.runs)
        self.brand_reconciler = BrandReconciler(self.brand_deps, self.brand, self.tenants)
        register(BrandKitKind(self.brand_deps, self.brand))
        ingest_kind.after_success = self.brand.on_library_ingest_succeeded

    @classmethod
    def from_cosmos(cls, settings: Settings) -> Services:
        settings.require_runtime()
        from app.brand.ai import build_brand_model
        from app.brand.repository import CosmosBrandRepository
        from app.brand.storage import AzureBrandBlobStore
        from app.guardrails.image_safety import ContentSafetyScreen
        from app.images.repository import CosmosGenerationRepository
        from app.images.storage import AzureImageBlobStore
        from app.images.usage import CosmosUsageRepository
        from app.library.ai import build_ai_clients
        from app.library.repository import CosmosLibraryRepository
        from app.library.search.client import AzureLibrarySearchIndex
        from app.library.storage import BlobLibraryStore

        db = CosmosDb.connect(settings)
        content_safety = None
        if settings.azure_content_safety_endpoint:
            from azure.identity.aio import DefaultAzureCredential

            content_safety = ContentSafetyScreen(
                settings.azure_content_safety_endpoint, DefaultAzureCredential()
            )
        return cls(
            settings=settings,
            tenants=CosmosTenantRepository(db["tenants"]),
            users=CosmosUserRepository(db["users"]),
            run_repo=CosmosRunRepository(db["runs"]),
            event_repo=CosmosEventRepository(db["events"]),
            ledger_repo=CosmosLedgerRepository(db["usage_ledger"]),
            audit_repo=CosmosAuditRepository(db["audit"]),
            caller_verifier=EntraCallerVerifier(settings),
            closer=db,
            library_repo=CosmosLibraryRepository(db["assets"]),
            library_blobs=BlobLibraryStore(settings),
            library_search=AzureLibrarySearchIndex(settings),
            library_ai=build_ai_clients(settings),
            brand_repo=CosmosBrandRepository(db["brands"]),
            brand_blobs=AzureBrandBlobStore(settings),
            brand_model=build_brand_model(settings),
            image_generations=CosmosGenerationRepository(db["runs"]),
            image_usage=CosmosUsageRepository(db["usage_ledger"]),
            image_blobs=AzureImageBlobStore(settings),
            content_safety=content_safety,
        )

    async def close(self) -> None:
        if self.library_reconciler is not None:
            await self.library_reconciler.stop()
        if self.brand_reconciler is not None:
            await self.brand_reconciler.stop()
        await self.runs.shutdown()
        if self.images is not None:
            await self.images.registry.close()
        clients: list[Any] = [
            self.library_blobs,
            self.library_search,
            self.brand_blobs,
            self.image_blobs,
            self.content_safety,
        ]
        if self.library_ai is not None:
            clients.extend(vars(self.library_ai).values())
        for client in clients:
            closer = getattr(client, "close", None)
            if closer is None:
                continue
            try:
                result = closer()
                if inspect.isawaitable(result):
                    await result
            except Exception:  # noqa: BLE001 - best effort on shutdown
                logger.warning("closing %s failed", type(client).__name__)
        if self.closer is not None:
            await self.closer.close()
