"""Telemetry: Azure Monitor export when configured, spans and metrics through opentelemetry-api.

Spans and metrics never carry argument or result text, keys or tokens (spec FR-030). Without an
exporter the API calls are no-ops.
"""

from __future__ import annotations

import logging
import os
import time
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field

from opentelemetry import metrics, propagate, trace
from opentelemetry.trace import SpanKind, Status, StatusCode

from app.settings import Settings

logger = logging.getLogger(__name__)

_tracer = trace.get_tracer("jagarupa.mcp")
_meter = metrics.get_meter("jagarupa.mcp")
CALLS = _meter.create_counter("jr.mcp.calls", description="MCP tool calls")
ERRORS = _meter.create_counter("jr.mcp.errors", description="MCP tool calls with an errorCode")
REFUSALS = _meter.create_counter("jr.mcp.refusals", description="Requests refused before tools")
LATENCY = _meter.create_histogram("jr.mcp.latency", unit="ms", description="MCP tool latency")

_PROPAGATED = ("traceparent", "tracestate")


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
        span.set_attribute("jagarupa.tenant", tenant_id)
        if run_id:
            span.set_attribute("jagarupa.run", run_id)
        span.set_attribute("jagarupa.mcp.tool", tool)
        span.set_attribute("gen_ai.tool.name", tool)
        span.set_attribute("jagarupa.mcp.caller_class", caller_class)
        try:
            yield record
        finally:
            span.set_attribute("jagarupa.mcp.error_code", record.error_code)
            span.set_attribute("jagarupa.mcp.result_count", record.result_count)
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
