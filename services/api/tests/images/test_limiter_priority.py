"""016 T019 (FR-013): in the per-engine limiter, live image requests acquire tokens before waiting
eval (background) requests, whatever their arrival order."""

from __future__ import annotations

from app.images.limiter import GateRegistry


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def test_live_waiters_are_granted_before_background_waiters():
    clock = Clock()
    registry = GateRegistry(clock=clock, jitter=lambda: 0.0, background_tenants=("t-jr-eval",))
    gate = registry.get("gpt-image-2", rpm=60, concurrency=1)
    eval_1 = gate.enqueue("t-jr-eval", "r-e1")
    gate.enqueue("t-jr-eval", "r-e2")
    live = gate.enqueue("t-a", "r-a1")
    assert eval_1.background and not live.background
    assert gate.position(live) == 1
    order = []
    for _ in range(3):
        granted = gate.try_grant(clock.now)
        assert granted is not None
        order.append(granted.run_id)
        gate.release()
        clock.now += 1.0
    assert order == ["r-a1", "r-e1", "r-e2"]
