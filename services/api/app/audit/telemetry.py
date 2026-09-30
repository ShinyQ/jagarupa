"""Audit spans (T027, FR-054): `jr.audit.*` with `jagarupa.*` attributes only (ids, counts,
modes, sequence numbers); never person ids, notes or reasons."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from opentelemetry import trace

from app.core.telemetry import span


@contextmanager
def audit_span(name: str, tenant: str, **attrs: Any) -> Iterator[trace.Span]:
    with span(f"jr.audit.{name}", tenant=tenant, **attrs) as current:
        yield current
