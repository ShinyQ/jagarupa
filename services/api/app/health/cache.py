"""In-process health cache (T016, research R1, FR-004, FR-011, FR-012).

`cachetools.TTLCache` keyed `sha256(tenantId|section|canonical query|definitionsVersion)`, so a
tenant's entry can never answer another tenant's request. Computation is single-flight per key.
A forced refresh recomputes only when the last compute for the key is older than
`refreshMinSeconds`; otherwise the cached value is returned with `cached=True`.
`ca-jr-api` runs one replica, so a process-local cache is correct.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from cachetools import TTLCache


def cache_key(tenant_id: str, section: str, query: dict[str, Any], definitions: str) -> str:
    canonical = json.dumps(query, sort_keys=True, separators=(",", ":"), default=str)
    raw = f"{tenant_id}|{section}|{canonical}|{definitions}"
    return hashlib.sha256(raw.encode()).hexdigest()


@dataclass
class _Entry:
    value: Any
    computed: float


class HealthCache:
    def __init__(
        self,
        max_entries: int = 512,
        refresh_min_seconds: float = 30,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._clock = clock
        self._max = max_entries
        self._refresh_min = refresh_min_seconds
        self._by_ttl: dict[float, TTLCache] = {}
        self._locks: dict[str, asyncio.Lock] = {}

    def _store(self, ttl: float) -> TTLCache:
        store = self._by_ttl.get(ttl)
        if store is None:
            store = TTLCache(maxsize=self._max, ttl=ttl, timer=self._clock)
            self._by_ttl[ttl] = store
        return store

    def peek(self, key: str, ttl: float) -> Any | None:
        entry = self._store(ttl).get(key)
        return entry.value if entry is not None else None

    def keys(self) -> list[str]:
        return [k for store in self._by_ttl.values() for k in list(store.keys())]

    async def get_or_compute(
        self,
        key: str,
        ttl: float,
        fn: Callable[[], Awaitable[Any]],
        *,
        force: bool = False,
    ) -> tuple[Any, bool]:
        """Return `(value, cached)`."""
        store = self._store(ttl)
        entry = store.get(key)
        if entry is not None and not (force and self._stale_enough(entry)):
            return entry.value, True
        lock = self._locks.setdefault(key, asyncio.Lock())
        async with lock:
            entry = store.get(key)
            if entry is not None and not (force and self._stale_enough(entry)):
                return entry.value, True
            value = await fn()
            store[key] = _Entry(value, self._clock())
        if not lock.locked():
            self._locks.pop(key, None)
        return value, False

    def _stale_enough(self, entry: _Entry) -> bool:
        return self._clock() - entry.computed >= self._refresh_min
