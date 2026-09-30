"""In-memory registry of active runs (FR-040). Single replica; persisted state lives in Cosmos."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from app.queue.fair_queue import Ticket

if TYPE_CHECKING:
    from app.tenancy.context import TenantContext


@dataclass
class ActiveRun:
    run_id: str
    tenant_id: str
    kind: str
    ctx: TenantContext
    ticket: Ticket
    cancel_requested: bool = False
    task: asyncio.Task[None] | None = None
    finalized: bool = False
    pending: tuple[Any, ...] | None = None
    started: bool = field(default=False)


class RunRegistry:
    def __init__(self) -> None:
        self._runs: dict[str, ActiveRun] = {}

    def add(self, run: ActiveRun) -> None:
        self._runs[run.run_id] = run

    def get(self, tenant_id: str, run_id: str) -> ActiveRun | None:
        active = self._runs.get(run_id)
        return active if active is not None and active.tenant_id == tenant_id else None

    def remove(self, run_id: str) -> None:
        self._runs.pop(run_id, None)

    def active(self) -> list[ActiveRun]:
        """Snapshot of every run tracked in memory (014 dispatcher idle and in-flight checks)."""
        return list(self._runs.values())

    def __len__(self) -> int:
        return len(self._runs)

    async def shutdown(self) -> None:
        tasks = [r.task for r in self._runs.values() if r.task is not None and not r.task.done()]
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
