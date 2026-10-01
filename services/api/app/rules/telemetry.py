"""Rules and playbook telemetry (T022, data-model section 11, constitution X).

Spans `jr.rules.<name>` and `jr.playbook.<name>` with registry (016) `jagarupa.*` and `gen_ai.*`
attributes only: ids, enums and counts. Never text: no quotes, claims, questions, answers,
passages or confirmation reasons (`redact` refuses unknown keys and free text). Metrics
`jr_rules_findings_total{ruleId, severity}` and `jr_playbook_ask_total{mode, model, outcome}`.
There is no tier attribute.
"""

from __future__ import annotations

import time
from collections.abc import Iterator
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any

from opentelemetry import metrics, trace

from app.telemetry.spans import canonical_attributes

if TYPE_CHECKING:
    from app.tenancy.context import TenantContext

_tracer = trace.get_tracer("jagarupa.api.rules")
_meter = metrics.get_meter("jagarupa.api.rules")
_findings_total = _meter.create_counter(
    "jr_rules_findings_total", description="Rule findings by rule id and severity"
)
_ask_total = _meter.create_counter(
    "jr_playbook_ask_total", description="Tanya aturan questions by mode, model and outcome"
)

MAX_VALUE_CHARS = 64


def redact(key: str, value: Any) -> Any:
    return attributes(**{key.replace(".", "__"): value}).get(key)


def attributes(**attrs: Any) -> dict[str, Any]:
    """Registry attributes (016). Keyword names use `__` for dots: `jagarupa__stage="copy"`."""
    return canonical_attributes(attrs, max_chars=MAX_VALUE_CHARS, allow_spaces=False)


@contextmanager
def _span(prefix: str, name: str, ctx: TenantContext | None, run_id: str | None, **attrs: Any):
    started = time.monotonic()
    base = attributes(
        jagarupa__tenant=ctx.tenant_id if ctx else None,
        jagarupa__run=run_id,
        **attrs,
    )
    with _tracer.start_as_current_span(prefix + name, attributes=base) as current:
        try:
            yield current
        except BaseException as exc:
            current.set_attributes(
                attributes(jagarupa__outcome="error", jagarupa__reason_code=type(exc).__name__)
            )
            raise
        finally:
            current.set_attributes(
                attributes(jagarupa__latency_ms=int((time.monotonic() - started) * 1000))
            )


@contextmanager
def rules_span(
    name: str, ctx: TenantContext | None = None, *, run_id: str | None = None, **attrs: Any
) -> Iterator[trace.Span]:
    """`jr.rules.<name>` (resolve, precheck, copy_checks, text_checks, llm)."""
    with _span("jr.rules.", name, ctx, run_id, **attrs) as current:
        yield current


@contextmanager
def playbook_span(
    name: str, ctx: TenantContext | None = None, *, run_id: str | None = None, **attrs: Any
) -> Iterator[trace.Span]:
    """`jr.playbook.<name>` (retrieve, ask)."""
    with _span("jr.playbook.", name, ctx, run_id, **attrs) as current:
        yield current


def set_attrs(current: trace.Span, **attrs: Any) -> None:
    current.set_attributes(attributes(**attrs))


def record_findings(current: trace.Span | None, findings: list[dict[str, Any]]) -> None:
    counts = {"BLOCKER": 0, "MAJOR": 0, "MINOR": 0, "INFO": 0}
    for f in findings:
        counts[f["severity"]] = counts.get(f["severity"], 0) + 1
        _findings_total.add(1, {"ruleId": f["ruleId"], "severity": f["severity"]})
    if current is not None:
        set_attrs(
            current,
            jagarupa__rules__findings__blocker=counts["BLOCKER"],
            jagarupa__rules__findings__major=counts["MAJOR"],
            jagarupa__rules__findings__minor=counts["MINOR"],
            jagarupa__rules__findings__info=counts["INFO"],
        )


def record_ask(mode: str, model: str, outcome: str) -> None:
    _ask_total.add(1, {"mode": mode, "model": model, "outcome": outcome})
