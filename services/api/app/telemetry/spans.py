"""Canonical span helpers (016 T011, FR-035 to FR-039, FR-043).

Every attribute is validated against the generated registry (`attributes_gen.py`):

- keys are canonical full names (`jagarupa.cost_usd`), `__` spellings (`jagarupa__cost_usd`) or
  short names mapped to `jagarupa.<short>` (legacy 001 short names map to their canonical name);
- unknown names, forbidden names, deprecated aliases and wrong types raise
  `TelemetryAttributeError` in strict mode (tests, or `JR_TELEMETRY_STRICT=1`); in production they
  are dropped (aliases are renamed to their canonical name) and counted;
- string values go through `redaction` (long strings, URLs, SAS, emails, phones never pass).
"""

from __future__ import annotations

import os
import sys
from collections import Counter
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from typing import Any

from opentelemetry import trace

from app.telemetry import attributes_gen as reg
from app.telemetry import metrics as jr_metrics
from app.telemetry.redaction import EVAL_TENANT_ID, MAX_STRING_CHARS, REDACTED, redact_string

_tracer = trace.get_tracer("jagarupa.api")

# Legacy 001 to 004 short names whose canonical name is not `jagarupa.<short>`.
SHORT_NAMES: dict[str, str] = {
    "assets": reg.JAGARUPA_LIBRARY_ASSETS,
    "deployment": reg.JAGARUPA_LLM_DEPLOYMENT,
    "effort": reg.GEN_AI_REQUEST_REASONING_EFFORT,
    "fallback": reg.JAGARUPA_LLM_FALLBACK,
    "input_tokens": reg.GEN_AI_USAGE_INPUT_TOKENS,
    "output_tokens": reg.GEN_AI_USAGE_OUTPUT_TOKENS,
    "reasoning_tokens": reg.JAGARUPA_USAGE_REASONING_TOKENS,
    "usage_calls": reg.JAGARUPA_USAGE_CALLS,
    "kit_version": reg.JAGARUPA_BRANDKIT_VERSION,
}
MAX_LIST_ITEMS = 20
_NAMESPACES = ("jagarupa.", "image.", "gen_ai.")

_dropped: Counter[str] = Counter()


class TelemetryAttributeError(ValueError):
    """A span attribute is not in the registry, is deprecated or forbidden, or has a wrong type."""


def strict_mode() -> bool:
    flag = os.environ.get("JR_TELEMETRY_STRICT", "").strip().lower()
    if flag in {"1", "true", "yes"}:
        return True
    if flag in {"0", "false", "no"}:
        return False
    return "pytest" in sys.modules


def dropped_counts() -> Counter[str]:
    """In-process view of dropped or redacted attributes by reason (also an OTel counter)."""
    return _dropped


def _count(reason: str) -> None:
    _dropped[reason] += 1
    jr_metrics.record_dropped(reason)


def canonical_name(key: str) -> str:
    name = key.replace("__", ".")
    if name.startswith(_NAMESPACES):
        return name
    return SHORT_NAMES.get(name, f"jagarupa.{name}")


def _forbidden(name: str) -> bool:
    return name in reg.FORBIDDEN_NAMES or "tier" in name.split(".")


def _string(value: Any, max_chars: int, allow_spaces: bool) -> str:
    text = value if isinstance(value, str) else str(value)
    safe, reason = redact_string(text)
    if reason is None and (len(text) > max_chars or (not allow_spaces and " " in text.strip())):
        safe, reason = REDACTED, "free_text"
    if reason is not None:
        _count(f"redacted_{reason}")
    return safe


def _coerce(name: str, kind: str, value: Any, max_chars: int, allow_spaces: bool) -> Any:
    """Coerced value, or raises TypeError on a type mismatch."""
    if kind == "bool":
        if isinstance(value, bool):
            return value
    elif kind == "int":
        if isinstance(value, int) and not isinstance(value, bool):
            return value
        if isinstance(value, float) and value.is_integer():
            return int(value)
    elif kind == "double":
        if isinstance(value, int | float) and not isinstance(value, bool):
            return float(value)
    elif kind == "string":
        if isinstance(value, str | int | float | bool):
            return _string(value, max_chars, allow_spaces)
    elif kind == "string[]":
        if isinstance(value, str):
            value = [value]
        if isinstance(value, list | tuple | set | frozenset):
            items = sorted(value) if isinstance(value, set | frozenset) else list(value)
            return [_string(v, max_chars, allow_spaces) for v in items[:MAX_LIST_ITEMS]]
    raise TypeError(f"{name} expects {kind}, got {type(value).__name__}")


def canonical_attributes(
    attrs: Mapping[str, Any],
    *,
    strict: bool | None = None,
    max_chars: int = MAX_STRING_CHARS,
    allow_spaces: bool = True,
) -> dict[str, Any]:
    strict = strict_mode() if strict is None else strict
    out: dict[str, Any] = {}

    def reject(reason: str, message: str) -> None:
        if strict:
            raise TelemetryAttributeError(message)
        _count(reason)

    for key, value in attrs.items():
        name = canonical_name(key)
        if _forbidden(name):
            reject("forbidden", f"Span attribute '{name}' is forbidden")
            continue
        if name in reg.DEPRECATED:
            canonical = reg.DEPRECATED[name]
            reject("alias", f"Span attribute '{name}' is deprecated; use '{canonical}'")
            name = canonical
        spec = reg.ATTRIBUTES.get(name)
        if spec is None:
            reject("unknown", f"Span attribute '{name}' is not in the telemetry registry")
            continue
        if value is None:
            continue
        try:
            out[name] = _coerce(name, spec[0], value, max_chars, allow_spaces)
        except TypeError as exc:
            reject("type", str(exc))
    return out


@contextmanager
def jr_span(
    name: str,
    *,
    attributes: Mapping[str, Any] | None = None,
    kind: trace.SpanKind = trace.SpanKind.INTERNAL,
    tracer: Any = None,
    **attrs: Any,
) -> Iterator[trace.Span]:
    """Span with registry-validated attributes (`attributes` for dotted names, kwargs for short
    or `__` spellings)."""
    merged = canonical_attributes({**(attributes or {}), **attrs})
    with (tracer or _tracer).start_as_current_span(name, kind=kind, attributes=merged) as current:
        yield current


def set_canonical(span: Any, attributes: Mapping[str, Any] | None = None, **attrs: Any) -> None:
    values = canonical_attributes({**(attributes or {}), **attrs})
    if values:
        span.set_attributes(values)


def is_eval_tenant(tenant_id: str | None) -> bool:
    return bool(tenant_id) and tenant_id == EVAL_TENANT_ID


def record_cost(
    span: Any,
    usd: float | None,
    source: str,
    *,
    engine: str | None = None,
    deployment: str | None = None,
    tenant_id: str | None = None,
    metric: bool = True,
) -> None:
    """`jagarupa.cost_usd` plus `jagarupa.cost_source` (`estimate` or `actual`) on the span and
    the `jr_cost_usd_total` metric."""
    if usd is None:
        return
    usd = max(0.0, float(usd))
    set_canonical(span, {reg.JAGARUPA_COST_USD: round(usd, 6), reg.JAGARUPA_COST_SOURCE: source})
    if metric:
        jr_metrics.record_cost_usd(
            usd,
            source=source,
            engine=engine,
            deployment=deployment,
            eval_traffic=is_eval_tenant(tenant_id),
        )


def mark_eval(span: Any, eval_run: str | None, golden_brief: str | None = None) -> None:
    """Eval-originated spans carry `jagarupa.eval_run` and `jagarupa.golden_brief` (FR-043)."""
    set_canonical(span, {reg.JAGARUPA_EVAL_RUN: eval_run, reg.JAGARUPA_GOLDEN_BRIEF: golden_brief})


def record_text_usage(
    span: Any, entry: Mapping[str, Any] | None, *, tenant_id: str | None = None
) -> None:
    """Text model span attributes (FR-038) from a `text_usage` entry: model, effort, deployment,
    tokens, reasoning tokens and estimated cost."""
    if not entry:
        return
    effort = entry.get("effort") or None
    set_canonical(
        span,
        {
            reg.GEN_AI_OPERATION_NAME: "chat",
            reg.GEN_AI_REQUEST_MODEL: entry.get("model") or entry.get("deployment"),
            reg.GEN_AI_REQUEST_REASONING_EFFORT: effort,
            reg.JAGARUPA_LLM_DEPLOYMENT: entry.get("deployment"),
            reg.GEN_AI_USAGE_INPUT_TOKENS: entry.get("inputTokens"),
            reg.GEN_AI_USAGE_OUTPUT_TOKENS: entry.get("outputTokens"),
            reg.JAGARUPA_USAGE_REASONING_TOKENS: entry.get("reasoningTokens"),
        },
    )
    record_cost(
        span,
        entry.get("usd"),
        "estimate",
        deployment=entry.get("deployment"),
        tenant_id=tenant_id,
    )


def current_trace_id() -> str | None:
    """32 lowercase hex trace id of the current span, or None without a recording trace."""
    context = trace.get_current_span().get_span_context()
    if not context.is_valid:
        return None
    return format(context.trace_id, "032x")
