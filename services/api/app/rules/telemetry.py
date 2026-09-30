"""Rules and playbook telemetry (T022, data-model section 11, constitution X).

Spans `jr.rules.<name>` and `jr.playbook.<name>` with whitelisted `jagarupa.*` and `gen_ai.*`
attributes only: ids, enums and counts. Never text: no quotes, claims, questions, answers,
passages or confirmation reasons (`redact` refuses unknown keys and free text). Metrics
`jr_rules_findings_total{ruleId, severity}` and `jr_playbook_ask_total{mode, model, outcome}`.
There is no tier attribute.
"""

from __future__ import annotations

import re
import time
from collections.abc import Iterator
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any

from opentelemetry import metrics, trace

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

RULES_ATTRIBUTES = frozenset(
    {
        "jagarupa.tenant.id",
        "jagarupa.run.id",
        "jagarupa.rules.stage",
        "jagarupa.rules.fingerprint",
        "jagarupa.rules.pack_count",
        "jagarupa.rules.rule_count",
        "jagarupa.rules.unresolved",
        "jagarupa.rules.cached",
        "jagarupa.rules.findings.blocker",
        "jagarupa.rules.findings.major",
        "jagarupa.rules.findings.minor",
        "jagarupa.rules.findings.info",
        "jagarupa.rules.llm.status",
        "jagarupa.rules.llm.dropped",
        "jagarupa.rules.outcome",
        "jagarupa.rules.latency_ms",
        "jagarupa.playbook.status",
        "jagarupa.playbook.mode",
        "jagarupa.playbook.effort",
        "jagarupa.playbook.model",
        "jagarupa.playbook.documents",
        "jagarupa.playbook.dropped",
        "jagarupa.playbook.fallback",
        "gen_ai.operation.name",
        "gen_ai.request.model",
        "gen_ai.usage.input_tokens",
        "gen_ai.usage.output_tokens",
    }
)
MAX_VALUE_CHARS = 64
_UNSAFE = ("://", "sig=", "?se=", "base64", "\n")
_BASE64 = re.compile(r"^[A-Za-z0-9+/=]{40,}$")


def redact(key: str, value: Any) -> Any:
    if key not in RULES_ATTRIBUTES:
        raise ValueError(f"Span attribute '{key}' is not an allowed rules attribute")
    if isinstance(value, bool | int | float):
        return value
    text = str(value)
    if (
        len(text) > MAX_VALUE_CHARS
        or _BASE64.match(text)
        or any(m in text for m in _UNSAFE)
        or " " in text.strip()
    ):
        return "[redacted]"
    return text


def attributes(**attrs: Any) -> dict[str, Any]:
    """Keyword names use `__` for dots: `jagarupa__rules__stage="copy"`."""
    out: dict[str, Any] = {}
    for key, value in attrs.items():
        if value is None:
            continue
        name = key.replace("__", ".")
        out[name] = redact(name, value)
    return out


@contextmanager
def _span(prefix: str, name: str, ctx: TenantContext | None, run_id: str | None, **attrs: Any):
    started = time.monotonic()
    base = attributes(
        jagarupa__tenant__id=ctx.tenant_id if ctx else None,
        jagarupa__run__id=run_id,
        **attrs,
    )
    with _tracer.start_as_current_span(prefix + name, attributes=base) as current:
        try:
            yield current
        except BaseException as exc:
            current.set_attributes(attributes(jagarupa__rules__outcome=type(exc).__name__))
            raise
        finally:
            current.set_attributes(
                attributes(jagarupa__rules__latency_ms=int((time.monotonic() - started) * 1000))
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
