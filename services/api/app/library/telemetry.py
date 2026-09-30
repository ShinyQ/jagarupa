"""Library telemetry helpers (T023): spans named `jagarupa.library.*` with whitelisted attributes.

Attributes are ids and counts only (tenant, run, assets, step, deployment, usage); no captions,
OCR text, file names or other free text ever reach a span.
"""

from __future__ import annotations

import time
from collections.abc import Iterator
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any

from opentelemetry import trace

from app.core.telemetry import set_attrs, span

if TYPE_CHECKING:
    from app.library.models import IngestUsage
    from app.tenancy.context import TenantContext

PREFIX = "jagarupa.library."


def span_name(name: str) -> str:
    return name if name.startswith(PREFIX) else PREFIX + name


@contextmanager
def library_span(
    name: str,
    ctx: TenantContext | None = None,
    *,
    run_id: str | None = None,
    **attrs: Any,
) -> Iterator[trace.Span]:
    """`jagarupa.library.<name>` span; records `latency_ms` on exit and `outcome` on error."""
    started = time.monotonic()
    base = {"tenant": ctx.tenant_id if ctx else None, "run": run_id, **attrs}
    with span(span_name(name), **base) as current:
        try:
            yield current
        except BaseException as exc:
            set_attrs(current, outcome="error", reason_code=type(exc).__name__)
            raise
        finally:
            set_attrs(current, latency_ms=int((time.monotonic() - started) * 1000))


def record_usage(current: trace.Span, usage: IngestUsage, *, deployment: str | None = None) -> None:
    """Usage per step (FR-008): model calls and tokens as span attributes."""
    calls = (
        usage.verbalizerCalls
        + usage.embedCalls
        + usage.visionCalls
        + usage.safetyCalls
        + usage.segmentations
    )
    set_attrs(
        current,
        deployment=deployment,
        usage_calls=calls,
        input_tokens=usage.inputTokens or None,
        output_tokens=usage.outputTokens or None,
        reasoning_tokens=usage.reasoningTokens or None,
        fallback=bool(usage.fallbackCalls) or None,
    )
