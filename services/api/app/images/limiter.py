"""Per-engine pacer, concurrency and weighted-fair waiters (FR-034 to FR-037, research R7).

`EngineGate` keeps, in memory (single api replica): a token bucket with capacity 1 refilled at
`rpm/60` per second plus a sliding log of start times (never more than `rpm` starts in any 60 s),
a concurrency bound, and waiters ordered by virtual finish time across tenants (start-time fair
queuing, equal weights; FIFO within a tenant). A throttling response pauses every waiter until
the retry hint plus jitter; three throttles within 2 minutes lower the pace to the observed rate
for 5 minutes. The synchronous core (`enqueue`, `try_grant`, `ready_at`) takes an explicit clock
so tests drive it deterministically; `acquire()` is the async wrapper used by `ImageService`.
016 (FR-013): waiters of background tenants (the eval tenant) are ordered after every live waiter,
so live image requests always take the next token first.
"""

from __future__ import annotations

import asyncio
import itertools
import math
import random
import time
from collections import deque
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

WINDOW_SECONDS = 60.0
THROTTLE_WINDOW_SECONDS = 120.0
THROTTLES_TO_LOWER = 3
LOWERED_SECONDS = 300.0
POSITION_DEBOUNCE_SECONDS = 5.0

Clock = Callable[[], float]
OnPosition = Callable[[int], Awaitable[None]]


@dataclass
class Waiter:
    tenant_id: str
    run_id: str
    weight: float
    vft: float
    seq: int
    enqueued_at: float
    granted: bool = False
    event: asyncio.Event | None = field(default=None, repr=False)
    background: bool = False

    @property
    def rank(self) -> tuple[int, float, int]:
        return (1 if self.background else 0, self.vft, self.seq)


class EngineGate:
    def __init__(
        self,
        engine_id: str,
        rpm: int,
        concurrency: int = 2,
        clock: Clock = time.monotonic,
        jitter: Callable[[], float] = lambda: random.uniform(0.0, 1.0),
        background_tenants: frozenset[str] = frozenset(),
    ) -> None:
        self.engine_id = engine_id
        self.background_tenants = background_tenants
        self.rpm = max(0, rpm)
        self.effective_rpm = self.rpm
        self.concurrency = max(1, concurrency)
        self.clock = clock
        self.jitter = jitter
        self.in_flight = 0
        self.paused_until = 0.0
        self.lowered_until = 0.0
        self.starts: deque[float] = deque()
        self.throttles: deque[float] = deque()
        self.waiters: list[Waiter] = []
        self._virtual = 0.0
        self._last_vft: dict[str, float] = {}
        self._seq = itertools.count()
        self._changed = asyncio.Event()

    # Synchronous core -------------------------------------------------------------------------

    def _trim(self, now: float) -> None:
        while self.starts and now - self.starts[0] >= WINDOW_SECONDS:
            self.starts.popleft()
        while self.throttles and now - self.throttles[0] >= THROTTLE_WINDOW_SECONDS:
            self.throttles.popleft()
        if self.lowered_until and now >= self.lowered_until:
            self.lowered_until = 0.0
            self.effective_rpm = self.rpm

    def enqueue(self, tenant_id: str, run_id: str, weight: float = 1.0) -> Waiter:
        start = max(self._virtual, self._last_vft.get(tenant_id, 0.0))
        vft = start + 1.0 / max(weight, 1e-6)
        self._last_vft[tenant_id] = vft
        waiter = Waiter(tenant_id, run_id, weight, vft, next(self._seq), self.clock())
        waiter.background = tenant_id in self.background_tenants
        self.waiters.append(waiter)
        self.waiters.sort(key=lambda w: w.rank)
        return waiter

    def cancel(self, waiter: Waiter) -> None:
        if waiter in self.waiters:
            self.waiters.remove(waiter)
            self._notify()

    def position(self, waiter: Waiter) -> int:
        try:
            return self.waiters.index(waiter) + 1
        except ValueError:
            return 0

    def ready_at(self, now: float) -> float:
        """Earliest time a new start may begin (ignoring waiters); inf when capacity is 0 or
        every concurrency slot is busy (a release wakes waiters)."""
        self._trim(now)
        if self.effective_rpm <= 0 or self.in_flight >= self.concurrency:
            return math.inf
        at = max(now, self.paused_until)
        if self.starts:
            at = max(at, self.starts[-1] + WINDOW_SECONDS / self.effective_rpm)
        if len(self.starts) >= self.effective_rpm:
            at = max(at, self.starts[len(self.starts) - self.effective_rpm] + WINDOW_SECONDS)
        return at

    def try_grant(self, now: float) -> Waiter | None:
        if not self.waiters or self.ready_at(now) > now:
            return None
        waiter = self.waiters.pop(0)
        waiter.granted = True
        self._virtual = max(self._virtual, waiter.vft - 1.0 / max(waiter.weight, 1e-6))
        self.starts.append(now)
        self.in_flight += 1
        self._notify()
        return waiter

    def release(self) -> None:
        self.in_flight = max(0, self.in_flight - 1)
        self._notify()

    def throttled(self, now: float, retry_after: float | None) -> None:
        self._trim(now)
        wait = retry_after if retry_after is not None else WINDOW_SECONDS / max(1, self.rpm)
        self.paused_until = max(self.paused_until, now + wait + self.jitter())
        self.throttles.append(now)
        if len(self.throttles) >= THROTTLES_TO_LOWER:
            observed = max(1, len(self.starts) - 1)
            self.effective_rpm = max(1, min(self.effective_rpm, observed))
            self.lowered_until = now + LOWERED_SECONDS
            self.throttles.clear()
        self._notify()

    def starts_in_window(self, now: float) -> int:
        self._trim(now)
        return len(self.starts)

    # Async wrapper ----------------------------------------------------------------------------

    def _notify(self) -> None:
        self._changed.set()
        self._changed = asyncio.Event()

    async def acquire(
        self,
        tenant_id: str,
        run_id: str,
        *,
        timeout: float,
        on_position: OnPosition | None = None,
        cancelled: Callable[[], bool] = lambda: False,
    ) -> Waiter | None:
        """Wait for a slot; None when `timeout` elapsed or the run was cancelled (the waiter is
        removed). The caller MUST call `release()` after the operation when granted."""
        waiter = self.enqueue(tenant_id, run_id)
        deadline = self.clock() + timeout
        last_position, last_emit = 0, -math.inf
        try:
            while True:
                now = self.clock()
                while self.try_grant(now) is not None:
                    pass
                if waiter.granted:
                    if cancelled():
                        self.release()
                        return None
                    return waiter
                if cancelled() or now >= deadline:
                    self.cancel(waiter)
                    return None
                position = self.position(waiter)
                if (
                    on_position is not None
                    and position != last_position
                    and (last_position == 0 or now - last_emit >= POSITION_DEBOUNCE_SECONDS)
                ):
                    last_position, last_emit = position, now
                    await on_position(position)
                changed = self._changed
                delay = min(self.ready_at(now), deadline) - now
                try:
                    await asyncio.wait_for(changed.wait(), timeout=max(0.01, min(delay, 1.0)))
                except TimeoutError:
                    pass
        except BaseException:
            if waiter.granted:
                self.release()
            else:
                self.cancel(waiter)
            raise


class GateRegistry:
    def __init__(
        self,
        clock: Clock = time.monotonic,
        jitter: Callable[[], float] = lambda: random.uniform(0.0, 1.0),
        background_tenants: tuple[str, ...] | frozenset[str] = (),
    ) -> None:
        self.clock = clock
        self.jitter = jitter
        self.background_tenants = frozenset(background_tenants)
        self._gates: dict[str, EngineGate] = {}

    def get(self, engine_id: str, rpm: int, concurrency: int) -> EngineGate:
        gate = self._gates.get(engine_id)
        if gate is None:
            gate = self._gates[engine_id] = EngineGate(
                engine_id,
                rpm,
                concurrency,
                self.clock,
                self.jitter,
                background_tenants=self.background_tenants,
            )
        return gate
