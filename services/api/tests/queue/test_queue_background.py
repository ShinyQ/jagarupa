"""016 T019 (FR-013, SC-010): eval tickets run at background priority: dispatched only when no
live ticket waits, at most one background ticket active, never ahead of a live ticket."""

from __future__ import annotations

from app.queue.fair_queue import FairQueue, Ticket

EVAL = "t-jr-eval"


def _ticket(tenant: str, n: int) -> Ticket:
    return Ticket(run_id=f"r-{tenant}-{n}", tenant_id=tenant, max_active=2)


def test_background_waits_for_live_tickets_and_runs_one_at_a_time():
    queue = FairQueue(global_concurrency=2, background_tenants=[EVAL])
    live_a = _ticket("t-a", 1)
    queue.enqueue(live_a, 5)
    eval_1, eval_2 = _ticket(EVAL, 1), _ticket(EVAL, 2)
    queue.enqueue(eval_1, 5)
    queue.enqueue(eval_2, 5)
    assert eval_1.priority == "background" and live_a.priority == "normal"
    # A free slot and no live waiter: one background ticket starts, never two.
    assert eval_1.granted.is_set() and not eval_2.granted.is_set()
    live_b, live_c = _ticket("t-b", 1), _ticket("t-c", 1)
    queue.enqueue(live_b, 5)
    queue.enqueue(live_c, 5)
    # Both slots busy; the live waiters are ahead of the waiting eval ticket.
    assert (live_b.position, live_c.position, eval_2.position) == (1, 2, 3)
    queue.release(eval_1)
    assert live_b.granted.is_set() and not eval_2.granted.is_set()
    queue.release(live_a)
    assert live_c.granted.is_set() and not eval_2.granted.is_set()
    queue.release(live_b)
    assert eval_2.granted.is_set()


def test_live_ticket_is_never_queued_behind_background():
    queue = FairQueue(global_concurrency=1, background_tenants=[EVAL])
    eval_1 = _ticket(EVAL, 1)
    queue.enqueue(eval_1, 5)
    assert eval_1.granted.is_set()
    live = _ticket("t-a", 1)
    queue.enqueue(live, 5)
    assert live.position == 1
    eval_2 = _ticket(EVAL, 2)
    queue.enqueue(eval_2, 5)
    queue.release(eval_1)
    assert live.granted.is_set() and not eval_2.granted.is_set()
