"""Eval run progress events (feature 016 T033): persisted in Cosmos `events` (partition `/runId`
= the eval run id, 7 day TTL) with a monotonic `seq`, then fanned out to live subscribers, and
streamed as resumable SSE with `Last-Event-ID` like run events (001 research R7)."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Any

from sse_starlette import EventSourceResponse, ServerSentEvent

from app.core.ids import iso
from app.db.errors import Conflict
from app.eval.models import PLATFORM, TERMINAL_STATES
from app.runs.repository import EventRepository
from app.runs.sse import RETRY_MS, parse_last_event_id

EVAL_EVENT_TYPES = ("eval.brief_started", "eval.brief_done", "eval.budget", "eval.state")


def stream_key(eval_run_id: str) -> str:
    return f"er-{eval_run_id}"


def _envelope(doc: dict[str, Any]) -> dict[str, Any]:
    return {
        "v": 1,
        "id": str(doc["seq"]),
        "evalRunId": doc["evalRunId"],
        "seq": doc["seq"],
        "type": doc["type"],
        "ts": doc["ts"],
        "data": doc.get("data", {}),
    }


def is_terminal(env: dict[str, Any]) -> bool:
    return env["type"] == "eval.state" and env["data"].get("state") in TERMINAL_STATES


class EvalEventStore:
    def __init__(self, repo: EventRepository) -> None:
        self._repo = repo
        self._lock = asyncio.Lock()
        self._last: dict[str, int] = {}
        self._subs: dict[str, set[asyncio.Queue[dict[str, Any]]]] = {}

    async def append(self, eval_run_id: str, event_type: str, data: dict[str, Any]) -> dict:
        if event_type not in EVAL_EVENT_TYPES:
            raise ValueError(f"Unregistered eval event type {event_type}")
        key = stream_key(eval_run_id)
        async with self._lock:
            if key not in self._last:
                self._last[key] = await self._repo.last_seq(key)
            while True:
                seq = self._last[key] + 1
                doc = {
                    "id": f"{key}:{seq}",
                    "docType": "eval_event",
                    "type": event_type,
                    "runId": key,
                    "evalRunId": eval_run_id,
                    "tenantId": PLATFORM,
                    "seq": seq,
                    "v": 1,
                    "ts": iso(),
                    "data": data,
                }
                try:
                    await self._repo.create(doc)
                except Conflict:
                    self._last[key] = await self._repo.last_seq(key)
                    continue
                self._last[key] = seq
                break
        env = _envelope(doc)
        for queue in list(self._subs.get(key, ())):
            queue.put_nowait(env)
        return env

    async def replay(self, eval_run_id: str, after: int) -> list[dict[str, Any]]:
        docs = await self._repo.list_after(stream_key(eval_run_id), after)
        return [_envelope(d) for d in docs]

    def subscribe(self, eval_run_id: str) -> asyncio.Queue[dict[str, Any]]:
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self._subs.setdefault(stream_key(eval_run_id), set()).add(queue)
        return queue

    def unsubscribe(self, eval_run_id: str, queue: asyncio.Queue[dict[str, Any]]) -> None:
        subs = self._subs.get(stream_key(eval_run_id))
        if subs is not None:
            subs.discard(queue)
            if not subs:
                self._subs.pop(stream_key(eval_run_id), None)


async def open_eval_stream(
    store: EvalEventStore,
    eval_run_id: str,
    last_event_id: str | None,
    *,
    finished: bool,
    max_seconds: float,
    ping_seconds: int,
) -> EventSourceResponse:
    after = parse_last_event_id(last_event_id)
    queue = store.subscribe(eval_run_id)
    try:
        backlog = await store.replay(eval_run_id, after)
    except BaseException:
        store.unsubscribe(eval_run_id, queue)
        raise

    def to_sse(env: dict[str, Any], retry: int | None = None) -> ServerSentEvent:
        # Flat JSON data (openapi.eval.yaml): the event fields next to type, seq and ts.
        flat = {**env["data"], "type": env["type"], "seq": env["seq"], "ts": env["ts"]}
        return ServerSentEvent(
            data=json.dumps(flat, separators=(",", ":")),
            event=env["type"],
            id=env["id"],
            retry=retry,
        )

    async def generate() -> AsyncIterator[ServerSentEvent]:
        last = after
        try:
            first = True
            for env in backlog:
                yield to_sse(env, RETRY_MS if first else None)
                first = False
                last = env["seq"]
                if is_terminal(env):
                    return
            if first:
                yield ServerSentEvent(comment="connected", retry=RETRY_MS)
            if finished:
                return
            loop = asyncio.get_running_loop()
            deadline = loop.time() + max_seconds
            while (remaining := deadline - loop.time()) > 0:
                try:
                    env = await asyncio.wait_for(queue.get(), timeout=remaining)
                except TimeoutError:
                    return
                if env["seq"] <= last:
                    continue
                yield to_sse(env)
                last = env["seq"]
                if is_terminal(env):
                    return
        finally:
            store.unsubscribe(eval_run_id, queue)

    return EventSourceResponse(
        generate(),
        ping=ping_seconds,
        headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"},
    )
