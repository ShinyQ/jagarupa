"""Resumable run event stream (FR-043, research R7).

Ownership is checked first (404 for other tenants). The stream replays stored events with
`seq > Last-Event-ID`, then tails live events, pings every 15 s, sends `retry: 1000`, and closes
after the terminal event or after `RUN_STREAM_MAX_SECONDS` (about 200 s, under the 240 s ingress
cap). A run whose history expired (7 day TTL) returns 410.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Any

from sse_starlette import EventSourceResponse, ServerSentEvent

from app.core.errors import JrError
from app.runs.models import TERMINAL_EVENT_TYPES
from app.runs.service import RunService
from app.tenancy.context import TenantContext

RETRY_MS = 1000


def parse_last_event_id(raw: str | None) -> int:
    """Non-numeric or missing values mean a full replay (spec edge cases)."""
    try:
        value = int((raw or "").strip())
    except ValueError:
        return 0
    return max(value, 0)


def to_sse(env: dict[str, Any], retry: int | None = None) -> ServerSentEvent:
    return ServerSentEvent(
        data=json.dumps(env, separators=(",", ":")),
        event=env["type"],
        id=str(env["seq"]),
        retry=retry,
    )


async def open_stream(
    service: RunService,
    ctx: TenantContext,
    run_id: str,
    last_event_id: str | None,
    *,
    max_seconds: float,
    ping_seconds: int,
) -> EventSourceResponse:
    run = await service.get(ctx, run_id)
    after = parse_last_event_id(last_event_id)
    store = service.events
    queue = store.subscribe(run_id)
    try:
        backlog = await store.replay(run_id, after)
    except BaseException:
        store.unsubscribe(run_id, queue)
        raise
    if run.terminal and not backlog and after < run.lastSeq:
        store.unsubscribe(run_id, queue)
        raise JrError("RUN_HISTORY_EXPIRED")

    async def generate() -> AsyncIterator[ServerSentEvent]:
        last = after
        first = True
        try:
            for env in backlog:
                yield to_sse(env, RETRY_MS if first else None)
                first = False
                last = env["seq"]
                if env["type"] in TERMINAL_EVENT_TYPES:
                    return
            if first:
                yield ServerSentEvent(comment="connected", retry=RETRY_MS)
            if run.terminal and last >= run.lastSeq:
                return
            loop = asyncio.get_running_loop()
            deadline = loop.time() + max_seconds
            while True:
                remaining = deadline - loop.time()
                if remaining <= 0:
                    return
                try:
                    env = await asyncio.wait_for(queue.get(), timeout=remaining)
                except TimeoutError:
                    return
                if env["seq"] <= last:
                    continue
                yield to_sse(env)
                last = env["seq"]
                if env["type"] in TERMINAL_EVENT_TYPES:
                    return
        finally:
            store.unsubscribe(run_id, queue)

    return EventSourceResponse(
        generate(),
        ping=ping_seconds,
        headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"},
    )
