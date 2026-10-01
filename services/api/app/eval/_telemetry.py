"""Telemetry adapter of the eval slice. Uses the 016 canonical helper (`app.telemetry`:
`jr_span`, `mark_eval`) when installed, else the 001 tracer with the same canonical attribute
names. Custom events (`jr.eval.run`, `jr.eval.brief`, `jr.eval.gate`) go through the `app` logger
that Azure Monitor exports as customEvents."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from opentelemetry import trace

try:  # 016 canonical helper (registry-validated attributes)
    from app.telemetry.spans import jr_span as _jr_span
    from app.telemetry.spans import mark_eval as _mark_eval
    from app.telemetry.spans import set_canonical as _set_canonical
except ImportError:  # pragma: no cover - older trees without the helper
    _jr_span = _mark_eval = _set_canonical = None

_tracer = trace.get_tracer("jagarupa.api.eval")
_events = logging.getLogger("app.eval.events")


def _canonical(attrs: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in attrs.items():
        if value is None:
            continue
        name = key if "." in key else f"jagarupa.{key}"
        out[name] = value if isinstance(value, bool | int | float) else str(value)
    return out


@contextmanager
def eval_span(
    name: str, *, eval_run: str, golden_brief: str | None = None, **attrs: Any
) -> Iterator[Any]:
    """Span tagged with `jagarupa.eval_run` (and `jagarupa.golden_brief`); ids only."""
    if _jr_span is not None and _mark_eval is not None and _set_canonical is not None:
        with _jr_span(name) as current:
            _mark_eval(current, eval_run, golden_brief)
            _set_canonical(current, _canonical(attrs))
            yield current
        return
    base = {"eval_run": eval_run, "golden_brief": golden_brief, **attrs}
    with _tracer.start_as_current_span(name, attributes=_canonical(base)) as current:
        yield current


def custom_event(name: str, **attrs: Any) -> None:
    """customEvents row; dimensions keep their plain keys (`result`, `state`) for the A21 query."""
    dims = {k: v for k, v in attrs.items() if v is not None}
    _events.info(name, extra={"microsoft.custom_event.name": name, **dims})
