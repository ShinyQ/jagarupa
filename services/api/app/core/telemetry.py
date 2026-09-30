"""OpenTelemetry setup and a span helper that only accepts `jagarupa.*` attributes (R18, FR-062).

Attributes never carry free-text input, emails, tokens or session contents: `span()` accepts only
the whitelisted keys below.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from opentelemetry import trace

from app.core.config import Settings

logger = logging.getLogger(__name__)

ALLOWED_ATTRIBUTES = {
    "tenant",
    "run",
    "run_kind",
    "outcome",
    "engine",
    "credits",
    "queue_position",
    "demo",
    "gate_version",
    "reason_code",
    # Smart Asset Library (feature 003): counts and ids only, never free text.
    "assets",
    "step",
    "deployment",
    "usage_calls",
    "latency_ms",
    "input_tokens",
    "output_tokens",
    "reasoning_tokens",
    "fallback",
    # Auto brand kit (feature 004): ids, versions and model settings, never kit text.
    "kit_version",
    "stage",
    "effort",
    # Campaign planner (feature 014): plan id and counts, never brief text or moment names.
    "plan",
    "items",
    # Approval and audit (feature 010): ids, states, counts and durations, never notes or reasons.
    "approval",
    "state",
    "action",
    "round",
    "open_items",
    "wait_seconds",
    "records",
    "mode",
    "status",
    "seq",
}

_tracer = trace.get_tracer("jagarupa.api")


def configure_telemetry(settings: Settings) -> None:
    if not settings.applicationinsights_connection_string:
        logger.info("APPLICATIONINSIGHTS_CONNECTION_STRING not set; telemetry export disabled.")
        return
    from azure.monitor.opentelemetry import configure_azure_monitor

    configure_azure_monitor(
        connection_string=settings.applicationinsights_connection_string,
        logger_name="app",
    )


def _attributes(attrs: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in attrs.items():
        if key not in ALLOWED_ATTRIBUTES:
            raise ValueError(f"Span attribute '{key}' is not an allowed jagarupa.* attribute")
        if value is None:
            continue
        out[f"jagarupa.{key}"] = value if isinstance(value, bool | int | float) else str(value)
    return out


@contextmanager
def span(name: str, **attrs: Any) -> Iterator[trace.Span]:
    with _tracer.start_as_current_span(name, attributes=_attributes(attrs)) as current:
        yield current


def set_attrs(current: trace.Span, **attrs: Any) -> None:
    current.set_attributes(_attributes(attrs))
