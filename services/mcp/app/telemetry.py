"""Telemetry: Azure Monitor export when configured, spans and metrics through opentelemetry-api.

Spans and metrics never carry argument or result text, keys or tokens (spec FR-030); attribute
names come from the 016 registry (`telemetry_attributes_gen.py`) and values are redacted. Without an
exporter the API calls are no-ops.
"""

from __future__ import annotations

import logging
import os
import re
import time
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field

from opentelemetry import metrics, propagate, trace
from opentelemetry.trace import SpanKind, Status, StatusCode

from app import telemetry_attributes_gen as reg
from app.settings import Settings

logger = logging.getLogger(__name__)

_tracer = trace.get_tracer("jagarupa.mcp")
_meter = metrics.get_meter("jagarupa.mcp")
CALLS = _meter.create_counter("jr.mcp.calls", description="MCP tool calls")
ERRORS = _meter.create_counter("jr.mcp.errors", description="MCP tool calls with an errorCode")
REFUSALS = _meter.create_counter("jr.mcp.refusals", description="Requests refused before tools")
LATENCY = _meter.create_histogram("jr.mcp.latency", unit="ms", description="MCP tool latency")

_PROPAGATED = ("traceparent", "tracestate")
_REDACTED = "[redacted]"
_MAX_CHARS = 200
# Same rules as the api (`app/telemetry/redaction.py`, 016 FR-039): no URLs, SAS, emails, phones.
_UNSAFE = re.compile(
    r"[a-z][a-z0-9+.-]*://|(^|[?&])(sig|se|sv|sp)=|[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.[A-Za-z]{2,}"
    r"|(?<![\w-])(?:(?:\+|00)?62|0)8\d{1,3}[\s.-]?\d{3,4}[\s.-]?\d{3,5}(?!\w)",
    re.IGNORECASE,
)


def safe_attribute(name: str, value: str | int | float | bool) -> str | int | float | bool | None:
    """Registry-checked, redacted value; None for names outside the 016 registry."""
    if name not in reg.ATTRIBUTES or name in reg.DEPRECATED or name in reg.FORBIDDEN_NAMES:
        logger.debug("dropped span attribute %s", name)
        return None
    if isinstance(value, str) and (len(value) > _MAX_CHARS or _UNSAFE.search(value)):
        return _REDACTED
    return value


def _set(span: trace.Span, name: str, value: str | int | float | bool) -> None:
    safe = safe_attribute(name, value)
    if safe is not None:
        span.set_attribute(name, safe)


def configure_telemetry(settings: Settings) -> None:
    if not settings.applicationinsights_connection_string:
        logger.info("APPLICATIONINSIGHTS_CONNECTION_STRING not set; telemetry export disabled.")
        return
    os.environ.setdefault("OTEL_SERVICE_NAME", settings.otel_service_name)
    from azure.monitor.opentelemetry import configure_azure_monitor

    configure_azure_monitor(
        connection_string=settings.applicationinsights_connection_string,
        logger_name="app",
    )


def record_refusal(reason: str) -> None:
    REFUSALS.add(1, {"reason": reason})


@dataclass
class ToolSpan:
    tool: str
    caller_class: str
    error_code: str = ""
    result_count: int = 0
    attributes: dict[str, str | int] = field(default_factory=dict)


@contextmanager
def tool_span(
    tool: str, *, tenant_id: str, run_id: str, caller_class: str, headers: Mapping[str, str]
) -> Iterator[ToolSpan]:
    carrier = {name: headers[name] for name in _PROPAGATED if name in headers}
    parent = propagate.extract(carrier)
    record = ToolSpan(tool=tool, caller_class=caller_class)
    started = time.perf_counter()
    with _tracer.start_as_current_span(
        f"mcp.server {tool}", context=parent, kind=SpanKind.SERVER
    ) as span:
        _set(span, reg.JAGARUPA_TENANT, tenant_id)
        if run_id:
            _set(span, reg.JAGARUPA_RUN, run_id)
        _set(span, reg.JAGARUPA_MCP_TOOL, tool)
        _set(span, reg.GEN_AI_TOOL_NAME, tool)
        _set(span, reg.JAGARUPA_MCP_CALLER_CLASS, caller_class)
        try:
            yield record
        finally:
            _set(span, reg.JAGARUPA_MCP_ERROR_CODE, record.error_code)
            _set(span, reg.JAGARUPA_MCP_RESULT_COUNT, record.result_count)
            if record.error_code:
                span.set_status(Status(StatusCode.ERROR, record.error_code))
            elapsed_ms = (time.perf_counter() - started) * 1000.0
            labels = {"tool": tool, "caller_class": caller_class}
            CALLS.add(1, labels)
            LATENCY.record(elapsed_ms, labels)
            if record.error_code:
                ERRORS.add(1, {**labels, "code": record.error_code})


def outbound_trace_headers(inbound: Mapping[str, str]) -> dict[str, str]:
    """W3C headers for the api call: the current span when recording, else the inbound ones."""
    carrier: dict[str, str] = {}
    propagate.inject(carrier)
    if "traceparent" not in carrier:
        carrier = {name: inbound[name] for name in _PROPAGATED if name in inbound}
    return carrier
