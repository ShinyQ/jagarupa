"""SC-009, FR-051: weighted fairness, per-tenant caps, QUEUE_FULL and waiting positions."""

from __future__ import annotations

import pytest

from app.core.errors import JrError
from app.queue.fair_queue import FairQueue, Ticket


def _drain(queue: FairQueue, tickets: list[Ticket]) -> list[str]:
    """Release active tickets one at a time and record dispatch order by tenant."""
    order: list[str] = []
    active = [t for t in tickets if t.granted.is_set()]
    order.extend(t.tenant_id for t in active)
    released: set[int] = set()
    while len(released) < len(tickets):
        current = next(t for t in tickets if t.granted.is_set() and id(t) not in released)
        released.add(id(current))
        before = {id(t) for t in tickets if t.granted.is_set()}
        queue.release(current)
        order.extend(t.tenant_id for t in tickets if t.granted.is_set() and id(t) not in before)
    return order


def _max_consecutive_other(order: list[str], tenant: str, start: int) -> int:
    worst = run = 0
    for item in order[start:]:
        if item == tenant:
            break
        run += 1
        worst = max(worst, run)
    return worst


@pytest.mark.parametrize(("weight_a", "weight_b"), [(1, 1), (1, 3), (3, 1)])
def test_no_tenant_waits_behind_more_than_two_runs_of_another(weight_a, weight_b):
    queue = FairQueue(global_concurrency=1)
    tickets: list[Ticket] = []
    for i in range(6):
        t = Ticket(run_id=f"a{i}", tenant_id="A", weight=weight_a, max_active=1)
        queue.enqueue(t, max_queued=10)
        tickets.append(t)
    b = Ticket(run_id="b0", tenant_id="B", weight=weight_b, max_active=1)
    queue.enqueue(b, max_queued=10)
    tickets.append(b)
    order = _drain(queue, tickets)
    index_b = order.index("B")
    assert index_b - 1 <= 2, order  # the first A run was already active when B arrived


def test_per_tenant_concurrency_and_queue_cap():
    queue = FairQueue(global_concurrency=4)
    first = Ticket(run_id="a0", tenant_id="A", max_active=1)
    assert queue.enqueue(first, max_queued=2) == 0
    assert first.granted.is_set()
    second = Ticket(run_id="a1", tenant_id="A", max_active=1)
    third = Ticket(run_id="a2", tenant_id="A", max_active=1)
    assert queue.enqueue(second, max_queued=2) == 1
    assert queue.enqueue(third, max_queued=2) == 2
    assert not second.granted.is_set()
    with pytest.raises(JrError) as err:
        queue.enqueue(Ticket(run_id="a3", tenant_id="A", max_active=1), max_queued=2)
    assert err.value.code == "QUEUE_FULL" and err.value.details == {"maxQueuedRuns": 2}
    other = Ticket(run_id="b0", tenant_id="B", max_active=1)
    queue.enqueue(other, max_queued=2)
    assert other.granted.is_set()


def test_positions_update_and_cancel_removes_waiting():
    queue = FairQueue(global_concurrency=1)
    running = Ticket(run_id="x", tenant_id="X")
    queue.enqueue(running, 5)
    waiting = [Ticket(run_id=f"t{i}", tenant_id=f"T{i}") for i in range(3)]
    for t in waiting:
        queue.enqueue(t, 5)
    assert [t.position for t in waiting] == [1, 2, 3]
    queue.cancel(waiting[0])
    assert [t.position for t in waiting[1:]] == [1, 2]
    queue.release(running)
    assert waiting[1].granted.is_set() and waiting[2].position == 1
