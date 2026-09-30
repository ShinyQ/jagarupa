"""Playbook spans `jr.playbook.retrieve` and `jr.playbook.ask` (FR-085, constitution X).

Whitelisted `jagarupa.*` attributes only: ids, enums and numbers. No question, answer or passage
text ever reaches a span or a log line.
"""

from __future__ import annotations

import time
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from opentelemetry import trace

_tracer = trace.get_tracer("jagarupa.api.playbook")

ALLOWED = frozenset(
    {
        "jagarupa.tenant",
        "jagarupa.run",
        "jagarupa.stage",
        "jagarupa.knowledge_base",
        "jagarupa.effort",
        "jagarupa.mode",
        "jagarupa.model",
        "jagarupa.status",
        "jagarupa.fallback",
        "jagarupa.latency_ms",
        "jagarupa.documents",
        "jagarupa.dropped",
        "jagarupa.rule_ids",
        "jagarupa.cache_hits",
        "jagarupa.question_length",
        "jagarupa.language",
        "jagarupa.citations",
        "jagarupa.tool_calls",
        "jagarupa.tool_refused",
        "jagarupa.notices",
        "jagarupa.outcome",
        "jagarupa.reason_code",
    }
)
MAX_VALUE_CHARS = 64


def _clean(key: str, value: Any) -> Any:
    if key not in ALLOWED:
        raise ValueError(f"Span attribute '{key}' is not an allowed playbook attribute")
    if isinstance(value, bool | int | float):
        return value
    text = str(value)
    if len(text) > MAX_VALUE_CHARS or " " in text.strip() or "://" in text or "\n" in text:
        return "[redacted]"
    return text


def attrs(**values: Any) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in values.items():
        if value is None:
            continue
        name = "jagarupa." + key
        out[name] = _clean(name, value)
    return out


@contextmanager
def span(name: str, **values: Any) -> Iterator[trace.Span]:
    started = time.monotonic()
    with _tracer.start_as_current_span("jr.playbook." + name, attributes=attrs(**values)) as cur:
        try:
            yield cur
        finally:
            cur.set_attributes(attrs(latency_ms=int((time.monotonic() - started) * 1000)))


def set_attrs(current: trace.Span, **values: Any) -> None:
    current.set_attributes(attrs(**values))
