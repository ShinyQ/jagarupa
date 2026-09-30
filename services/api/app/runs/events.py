"""Run event store (FR-041, FR-042, research R7, R8).

Events are persisted before delivery with `seq = last + 1` under a per-run lock; the document id
`<runId>:<seq>` makes duplicates impossible. Live subscribers get events after persistence.
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import TYPE_CHECKING, Any

from app.core.ids import iso
from app.db.errors import Conflict
from app.runs.models import EVENT_TYPES, TERMINAL_EVENT_TYPES
from app.runs.repository import EventRepository

if TYPE_CHECKING:
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)

MAX_PAYLOAD_BYTES = 16 * 1024
ENVELOPE_VERSION = 1


def envelope(doc: dict[str, Any]) -> dict[str, Any]:
    """Client envelope (run-event.v1); `tenantId` is never sent to clients."""
    return {
        "v": doc.get("v", ENVELOPE_VERSION),
        "id": str(doc["seq"]),
        "runId": doc["runId"],
        "seq": doc["seq"],
        "type": doc["type"],
        "ts": doc["ts"],
        "data": doc.get("data", {}),
    }


class EventStore:
    def __init__(self, repo: EventRepository) -> None:
        self._repo = repo
        self._locks: dict[str, asyncio.Lock] = {}
        self._last: dict[str, int] = {}
        self._subscribers: dict[str, set[asyncio.Queue[dict[str, Any]]]] = {}
        # Exactly one terminal event per run: a second terminal append returns the first.
        self._terminal: dict[str, dict[str, Any]] = {}

    def last_seq(self, run_id: str) -> int:
        return self._last.get(run_id, 0)

    async def append(
        self, ctx: TenantContext, run_id: str, event_type: str, data: dict[str, Any]
    ) -> dict[str, Any]:
        if event_type not in EVENT_TYPES:
            raise ValueError(f"Unregistered event type {event_type}")
        if len(json.dumps(data, separators=(",", ":")).encode()) > MAX_PAYLOAD_BYTES:
            raise ValueError("Event payload exceeds 16 KB; send references, not content")
        lock = self._locks.setdefault(run_id, asyncio.Lock())
        async with lock:
            if run_id not in self._last:
                await self._load(run_id)
            if event_type in TERMINAL_EVENT_TYPES and run_id in self._terminal:
                return self._terminal[run_id]
            while True:
                seq = self._last[run_id] + 1
                doc = {
                    "id": f"{run_id}:{seq}",
                    "docType": "run_event",
                    "type": event_type,
                    "runId": run_id,
                    "tenantId": ctx.tenant_id,
                    "seq": seq,
                    "v": ENVELOPE_VERSION,
                    "ts": iso(),
                    "data": data,
                }
                try:
                    await self._repo.create(doc)
                except Conflict:
                    await self._load(run_id)
                    if event_type in TERMINAL_EVENT_TYPES and run_id in self._terminal:
                        return self._terminal[run_id]
                    continue
                self._last[run_id] = seq
                break
            env = envelope(doc)
            if event_type in TERMINAL_EVENT_TYPES:
                self._terminal[run_id] = env
        for queue in list(self._subscribers.get(run_id, ())):
            queue.put_nowait(env)
        return env

    async def _load(self, run_id: str) -> None:
        """Load the last seq (and a stored terminal event) after a restart or a conflict."""
        last = await self._repo.last_seq(run_id)
        self._last[run_id] = last
        if last and run_id not in self._terminal:
            for doc in await self._repo.list_after(run_id, last - 1):
                if doc["type"] in TERMINAL_EVENT_TYPES:
                    self._terminal[run_id] = envelope(doc)

    def terminal(self, run_id: str) -> dict[str, Any] | None:
        return self._terminal.get(run_id)

    async def replay(self, run_id: str, after_seq: int) -> list[dict[str, Any]]:
        return [envelope(doc) for doc in await self._repo.list_after(run_id, after_seq)]

    def subscribe(self, run_id: str) -> asyncio.Queue[dict[str, Any]]:
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self._subscribers.setdefault(run_id, set()).add(queue)
        return queue

    def unsubscribe(self, run_id: str, queue: asyncio.Queue[dict[str, Any]]) -> None:
        subs = self._subscribers.get(run_id)
        if subs is not None:
            subs.discard(queue)
            if not subs:
                self._subscribers.pop(run_id, None)

    def forget(self, run_id: str) -> None:
        """Drop in-memory state for a finished run with no subscribers."""
        if run_id not in self._subscribers:
            self._locks.pop(run_id, None)
