"""Playbook spans `jr.playbook.retrieve` and `jr.playbook.ask` (FR-085, constitution X).

Registry (016) `jagarupa.*` attributes only: ids, enums and numbers. No question, answer or passage
text ever reaches a span or a log line.
"""

from __future__ import annotations

import time
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from opentelemetry import trace

from app.telemetry.spans import canonical_attributes

_tracer = trace.get_tracer("jagarupa.api.playbook")

# Playbook short names and their canonical registry names (016); others map to `jagarupa.<name>`.
NAMES = {
    "status": "jagarupa.playbook.status",
    "knowledge_base": "jagarupa.playbook.knowledge_base",
    "effort": "jagarupa.playbook.effort",
    "mode": "jagarupa.playbook.mode",
    "model": "gen_ai.request.model",
    "fallback": "jagarupa.playbook.fallback",
    "documents": "jagarupa.playbook.documents",
    "dropped": "jagarupa.playbook.dropped",
    "rule_count": "jagarupa.playbook.rule_count",
    "question_length": "jagarupa.playbook.question_length",
    "language": "jagarupa.locale",
    "citations": "jagarupa.playbook.citations",
    "tool_calls": "jagarupa.playbook.tool_calls",
    "tool_refused": "jagarupa.playbook.tool_refused",
    "notices": "jagarupa.playbook.notices",
}
MAX_VALUE_CHARS = 64


def attrs(**values: Any) -> dict[str, Any]:
    named = {NAMES.get(key, f"jagarupa.{key}"): value for key, value in values.items()}
    return canonical_attributes(named, max_chars=MAX_VALUE_CHARS, allow_spaces=False)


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
