"""Health telemetry (T019, FR-051, constitution X).

`jr.health.<section>` spans carrying whitelisted `jagarupa.*` attributes only: tenant, section,
cache hit, record counts, truncation and duration, plus a `slow` flag and a log warning above 5 s.
No tier attribute (descope 2026-09-30), no filter values beyond ids, no content.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from opentelemetry import trace

logger = logging.getLogger(__name__)
_tracer = trace.get_tracer("jagarupa.api.health")
PREFIX = "jr.health."
SLOW_SECONDS = 5.0
HEALTH_ATTRIBUTES = frozenset(
    {
        "jagarupa.tenant",
        "jagarupa.section",
        "jagarupa.cache_hit",
        "jagarupa.records",
        "jagarupa.truncated",
        "jagarupa.duration_ms",
        "jagarupa.slow",
        "jagarupa.scope",
        "jagarupa.reason_code",
    }
)


def _clean(attrs: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in attrs.items():
        name = f"jagarupa.{key}"
        if name not in HEALTH_ATTRIBUTES:
            raise ValueError(f"Span attribute '{name}' is not an allowed health attribute")
        if value is None:
            continue
        out[name] = value if isinstance(value, bool | int | float) else str(value)[:64]
    return out


class HealthSpan:
    def __init__(self, span: trace.Span) -> None:
        self._span = span

    def set(self, **attrs: Any) -> None:
        self._span.set_attributes(_clean(attrs))


@contextmanager
def health_span(section: str, tenant: str | None, **attrs: Any) -> Iterator[HealthSpan]:
    started = time.monotonic()
    with _tracer.start_as_current_span(
        f"{PREFIX}{section}", attributes=_clean({"tenant": tenant, "section": section, **attrs})
    ) as current:
        wrapper = HealthSpan(current)
        try:
            yield wrapper
        finally:
            elapsed = time.monotonic() - started
            slow = elapsed > SLOW_SECONDS
            wrapper.set(duration_ms=int(elapsed * 1000), slow=slow)
            if slow:
                logger.warning("health section %s took %.1f s", section, elapsed)
