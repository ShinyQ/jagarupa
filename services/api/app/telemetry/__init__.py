"""Telemetry standard (016): registry constants, canonical span helpers, redaction and metrics."""

from app.telemetry.metrics import (
    record_cost_usd,
    record_image_call,
    record_image_throttled,
    record_run,
    record_safety_event,
)
from app.telemetry.redaction import REDACTED, sensitive_capture_enabled
from app.telemetry.spans import (
    TelemetryAttributeError,
    canonical_attributes,
    canonical_name,
    current_trace_id,
    dropped_counts,
    is_eval_tenant,
    jr_span,
    mark_eval,
    record_cost,
    record_text_usage,
    set_canonical,
    strict_mode,
)

__all__ = [
    "REDACTED",
    "TelemetryAttributeError",
    "canonical_attributes",
    "canonical_name",
    "current_trace_id",
    "dropped_counts",
    "is_eval_tenant",
    "jr_span",
    "mark_eval",
    "record_cost",
    "record_cost_usd",
    "record_image_call",
    "record_image_throttled",
    "record_run",
    "record_safety_event",
    "record_text_usage",
    "sensitive_capture_enabled",
    "set_canonical",
    "strict_mode",
]
