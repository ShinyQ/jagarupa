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

from app.core.caller_auth import CallerVerifier, EntraCallerVerifier
from app.core.config import Settings
from app.credits.ledger import CreditLedger
from app.credits.pricing import PlatformConfig
from app.credits.repository import CosmosLedgerRepository, LedgerRepository
from app.db.cosmos import CosmosDb
from app.guardrails.input_gate import AllowAllGate, InputGate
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
from app.runs.kinds.library_ingest import LibraryIngestKind
from app.runs.repository import (
    CosmosEventRepository,
    CosmosRunRepository,
    EventRepository,
    RunRepository,
)
from app.runs.service import RunService
from app.tenancy.audit import AuditRepository, AuditWriter, CosmosAuditRepository
from app.tenancy.engines import EngineCatalog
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

    def __post_init__(self) -> None:
        self.platform = PlatformConfig.load(self.settings.platform_config_path)
        self.catalog = EngineCatalog.load(self.settings.image_engines_path, self.settings)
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
            register(LibraryIngestKind(self.library_deps))

    @classmethod
    def from_cosmos(cls, settings: Settings) -> Services:
        settings.require_runtime()
        from app.library.ai import build_ai_clients
        from app.library.repository import CosmosLibraryRepository
        from app.library.search.client import AzureLibrarySearchIndex
        from app.library.storage import BlobLibraryStore

        db = CosmosDb.connect(settings)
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
        )

    async def close(self) -> None:
        if self.library_reconciler is not None:
            await self.library_reconciler.stop()
        await self.runs.shutdown()
        clients: list[Any] = [self.library_blobs, self.library_search]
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
