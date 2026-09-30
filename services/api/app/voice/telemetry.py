"""Voice telemetry (T016, FR-042, FR-051).

Spans `jr.voice.<step>` (`upload`, `transcribe`, `screen`, `map`, `confirm`) with whitelisted
attributes only. The redaction guard drops any attribute whose name mentions text or transcript,
any value longer than 64 characters and any value with spaces, so no transcript, quote or audio
metadata beyond numbers and codes can reach a span.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any

from opentelemetry import trace

if TYPE_CHECKING:
    from app.tenancy.context import TenantContext

_tracer = trace.get_tracer("jagarupa.api.voice")

PREFIX = "jr.voice."
VOICE_ATTRIBUTES = frozenset(
    {
        "jagarupa.tenant",
        "jagarupa.voice_brief",
        "jagarupa.locale",
        "jagarupa.duration_ms",
        "jagarupa.latency_ms",
        "jagarupa.deployment",
        "jagarupa.effort",
        "jagarupa.degraded",
        "jagarupa.outcome",
        "jagarupa.reason_code",
        "jagarupa.findings",
        "jagarupa.open_highlights",
        "jagarupa.speech_seconds",
        "jagarupa.retries",
        "jagarupa.sample",
        "jagarupa.chars",
        "gen_ai.usage.input_tokens",
        "gen_ai.usage.output_tokens",
        "gen_ai.usage.reasoning_tokens",
    }
)
MAX_VALUE_CHARS = 64


def safe_attributes(attrs: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in attrs.items():
        lowered = key.lower()
        if key not in VOICE_ATTRIBUTES or "text" in lowered or "transcript" in lowered:
            continue
        if value is None:
            continue
        if isinstance(value, bool | int | float):
            out[key] = value
            continue
        text = str(value)
        if len(text) > MAX_VALUE_CHARS or " " in text or "\n" in text or "://" in text:
            continue
        out[key] = text
    return out


def _names(kwargs: dict[str, Any]) -> dict[str, Any]:
    return {k.replace("__", "."): v for k, v in kwargs.items()}


@contextmanager
def voice_span(step: str, ctx: TenantContext, **attrs: Any) -> Iterator[Any]:
    base = {"jagarupa.tenant": ctx.tenant_id, **_names(attrs)}
    with _tracer.start_as_current_span(PREFIX + step) as span:
        for key, value in safe_attributes(base).items():
            span.set_attribute(key, value)
        yield span


def set_attrs(span: Any, **attrs: Any) -> None:
    for key, value in safe_attributes(_names(attrs)).items():
        span.set_attribute(key, value)
