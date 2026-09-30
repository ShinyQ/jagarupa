"""Latency reducer (T030, research R7, FR-028): created to ended p50/p95 of completed campaign
runs and queue wait (created to started) p50, nearest rank."""

from __future__ import annotations

from app.health.models import Latency
from app.health.reducers.percentiles import int_or_none, nearest_rank
from app.health.reducers.quality import RunQuality


def latency(per_run: dict[str, RunQuality]) -> Latency:
    runs = [rq for rq in per_run.values() if rq.completed and rq.latency_ms is not None]
    total = [rq.latency_ms for rq in runs if rq.latency_ms is not None]
    queue = [rq.queue_ms for rq in runs if rq.queue_ms is not None]
    return Latency(
        p50Ms=int_or_none(nearest_rank(total, 50)),
        p95Ms=int_or_none(nearest_rank(total, 95)),
        queueP50Ms=int_or_none(nearest_rank(queue, 50)),
        n=len(total),
    )
