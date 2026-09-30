"""Composition root: repositories plus the services built on them.

Production wires Cosmos repositories (`Services.from_cosmos`); tests pass in-process doubles of
the same repository protocols (`tests/conftest.py`). There is no runtime mock mode.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any

from app.core.caller_auth import CallerVerifier, EntraCallerVerifier
from app.core.config import Settings
from app.credits.ledger import CreditLedger
from app.credits.pricing import PlatformConfig
from app.credits.repository import CosmosLedgerRepository, LedgerRepository
from app.db.cosmos import CosmosDb
from app.guardrails.input_gate import AllowAllGate, InputGate
from app.queue.fair_queue import FairQueue
from app.runs.events import EventStore
from app.runs.kinds import self_test  # noqa: F401 - registers the self_test kind
from app.runs.kinds.base import Sleep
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

    @classmethod
    def from_cosmos(cls, settings: Settings) -> Services:
        settings.require_runtime()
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
        )

    async def close(self) -> None:
        await self.runs.shutdown()
        if self.closer is not None:
            await self.closer.close()
