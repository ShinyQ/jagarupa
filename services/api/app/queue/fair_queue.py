"""Weighted fair queue across tenants (FR-051, research R11).

Virtual-time weighted fair queuing: each ticket gets `finish = max(vt, last_finish[tenant]) +
1/weight`; the eligible ticket (its tenant below `maxActiveRuns`) with the smallest finish time is
dispatched when a global slot is free. Waiting tickets are told their 1-based position.
In-process only (single api replica); queued runs are failed on restart (R9).
"""

from __future__ import annotations

import asyncio
import itertools
from dataclasses import dataclass, field

from app.core.errors import JrError


@dataclass(eq=False)
class Ticket:
    run_id: str
    tenant_id: str
    weight: float = 1.0
    max_active: int = 1
    finish: float = 0.0
    order: int = 0
    position: int = 0
    granted: asyncio.Event = field(default_factory=asyncio.Event)
    changed: asyncio.Event = field(default_factory=asyncio.Event)
    state: str = "new"  # new, waiting, active, done


class FairQueue:
    def __init__(self, global_concurrency: int = 2) -> None:
        self.global_concurrency = global_concurrency
        self._waiting: list[Ticket] = []
        self._active: dict[str, set[Ticket]] = {}
        self._last_finish: dict[str, float] = {}
        self._vt = 0.0
        self._counter = itertools.count(1)

    @property
    def active_total(self) -> int:
        return sum(len(s) for s in self._active.values())

    def waiting_count(self, tenant_id: str) -> int:
        return sum(1 for t in self._waiting if t.tenant_id == tenant_id)

    def active_count(self, tenant_id: str) -> int:
        return len(self._active.get(tenant_id, ()))

    def enqueue(self, ticket: Ticket, max_queued: int) -> int:
        """Place a ticket; returns 0 when it starts at once, else its waiting position."""
        can_start_now = (
            not self._waiting
            and self.active_total < self.global_concurrency
            and self.active_count(ticket.tenant_id) < ticket.max_active
        )
        if not can_start_now and self.waiting_count(ticket.tenant_id) >= max_queued:
            raise JrError("QUEUE_FULL", details={"maxQueuedRuns": max_queued})
        start = max(self._vt, self._last_finish.get(ticket.tenant_id, 0.0))
        ticket.finish = start + 1.0 / ticket.weight
        ticket.order = next(self._counter)
        self._last_finish[ticket.tenant_id] = ticket.finish
        ticket.state = "waiting"
        self._waiting.append(ticket)
        self._dispatch()
        return ticket.position

    def release(self, ticket: Ticket) -> None:
        if ticket.state == "active":
            self._active.get(ticket.tenant_id, set()).discard(ticket)
        elif ticket.state == "waiting":
            self._waiting.remove(ticket)
        ticket.state = "done"
        ticket.changed.set()
        self._dispatch()

    cancel = release

    def _dispatch(self) -> None:
        while self.active_total < self.global_concurrency:
            eligible = [t for t in self._waiting if self.active_count(t.tenant_id) < t.max_active]
            if not eligible:
                break
            chosen = min(eligible, key=lambda t: (t.finish, t.order))
            self._waiting.remove(chosen)
            self._vt = max(self._vt, chosen.finish - 1.0 / chosen.weight)
            chosen.state = "active"
            chosen.position = 0
            self._active.setdefault(chosen.tenant_id, set()).add(chosen)
            chosen.granted.set()
            chosen.changed.set()
        ordered = sorted(self._waiting, key=lambda t: (t.finish, t.order))
        for index, ticket in enumerate(ordered, start=1):
            if ticket.position != index:
                ticket.position = index
                ticket.changed.set()
