"""Approval spans (T027, FR-054, research R20): `jr.approval.*` with `jagarupa.*` attributes
only (ids, states, counts, durations); never person ids, notes or reasons."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from opentelemetry import metrics, trace

from app.core.telemetry import span

_meter = metrics.get_meter("jagarupa.api")
lead_time = _meter.create_histogram(
    "jr.approval.lead_time",
    unit="s",
    description="Seconds from request creation to the seller decision (013 dashboard).",
)


@contextmanager
def approval_span(name: str, tenant: str, **attrs: Any) -> Iterator[trace.Span]:
    with span(f"jr.approval.{name}", tenant=tenant, **attrs) as current:
        yield current


def record_lead_time(seconds: float, action: str) -> None:
    lead_time.record(max(0.0, seconds), {"jagarupa.action": action})
