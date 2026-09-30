"""T046: rolling window, concurrency, weighted-fair grants, throttle pause and recovery."""

from __future__ import annotations

from app.images.limiter import EngineGate


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def _gate(rpm=5, concurrency=2) -> tuple[EngineGate, Clock]:
    clock = Clock()
    return EngineGate("gpt-image-2", rpm, concurrency, clock=clock, jitter=lambda: 0.5), clock


def test_rolling_window_and_concurrency():
    gate, clock = _gate(rpm=5, concurrency=2)
    for i in range(12):
        gate.enqueue("t-a", f"r-{i}")
    starts = []
    while clock.now < 180:
        granted = gate.try_grant(clock.now)
        if granted:
            starts.append(clock.now)
            assert gate.in_flight <= 2
            gate.release()
        clock.now += 0.5
    for t in starts:
        assert sum(1 for s in starts if t <= s < t + 60) <= 5
    held = [gate.enqueue("t-a", "x"), gate.enqueue("t-a", "y"), gate.enqueue("t-a", "z")]
    clock.now += 100
    gate.try_grant(clock.now)
    clock.now += 100
    gate.try_grant(clock.now)
    clock.now += 100
    assert gate.try_grant(clock.now) is None and gate.in_flight == 2
    assert held[2] in gate.waiters


def test_weighted_fair_grants_waiting_tenant_within_three():
    gate, clock = _gate(rpm=1000, concurrency=10)
    for i in range(6):
        gate.enqueue("t-busy", f"b{i}")
    small = gate.enqueue("t-umkm", "u0")
    order = []
    for _ in range(4):
        clock.now += 1
        order.append(gate.try_grant(clock.now).tenant_id)
    assert "t-umkm" in order[:3]
    assert small.granted


def test_explicit_weights_order():
    gate, clock = _gate(rpm=1000, concurrency=10)
    for i in range(4):
        gate.enqueue("t-1", f"a{i}", weight=1)
        gate.enqueue("t-3", f"b{i}", weight=3)
    grants = []
    for _ in range(4):
        clock.now += 1
        grants.append(gate.try_grant(clock.now).tenant_id)
    assert grants.count("t-3") >= 3


def test_throttle_pauses_then_lowers_and_recovers():
    gate, clock = _gate(rpm=5)
    gate.throttled(clock.now, 10)
    gate.enqueue("t-a", "r1")
    assert gate.try_grant(clock.now + 5) is None
    clock.now = 11
    assert gate.try_grant(clock.now) is not None
    gate.release()
    gate.throttled(clock.now, 1)
    gate.throttled(clock.now, 1)
    assert gate.effective_rpm < 5
    clock.now += 301
    gate.ready_at(clock.now)
    assert gate.effective_rpm == 5


def test_cancel_removes_waiter():
    gate, _ = _gate()
    waiter = gate.enqueue("t-a", "r1")
    gate.cancel(waiter)
    assert gate.position(waiter) == 0 and not gate.waiters


async def test_cancelled_waiter_granted_by_release_is_not_returned():
    import asyncio

    gate = EngineGate("e", rpm=60000, concurrency=1)
    first = await gate.acquire("t-a", "r1", timeout=1)
    assert first is not None
    flag = {"c": False}
    task = asyncio.create_task(gate.acquire("t-b", "r2", timeout=5, cancelled=lambda: flag["c"]))
    await asyncio.sleep(0.05)
    flag["c"] = True
    gate.release()
    assert await task is None
    assert gate.in_flight == 0
