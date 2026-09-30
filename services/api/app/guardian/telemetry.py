"""Guardian telemetry (T020, T045, T068, research R17, constitution X).

Spans `jr.guardian.evaluate` with children per phase and external call (`jr.guardian.code`,
`.ocr`, `.embed`, `.text`, `.vision.first`, `.vision.final`) carrying whitelisted `jagarupa.*`
attributes only; values are redacted like the 006 spans (no pixels, prompts, copy, URLs or free
text). Metrics for the brand health dashboard: `jr_guardian_slop_score`,
`jr_guardian_first_pass_pass`, `jr_guardian_escalations`, `jr_guardian_agreement`,
`jr_guardian_rule_hits` (rule id, route) and `jr_guardian_fidelity_pass` (engine).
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

_tracer = trace.get_tracer("jagarupa.api.guardian")
_meter = metrics.get_meter("jagarupa.api.guardian")
PREFIX = "jr.guardian."
GUARDIAN_ATTRIBUTES = frozenset(
    {
        "jagarupa.tenant",
        "jagarupa.run",
        "jagarupa.stage",
        "jagarupa.loop",
        "jagarupa.engine",
        "jagarupa.verdict",
        "jagarupa.score",
        "jagarupa.slop_score",
        "jagarupa.judge",
        "jagarupa.borderline",
        "jagarupa.escalated",
        "jagarupa.hard_gates",
        "jagarupa.calibration",
        "jagarupa.cost_usd",
        "jagarupa.phase",
        "jagarupa.status",
        "jagarupa.deployment",
        "jagarupa.effort",
        "jagarupa.findings",
        "jagarupa.latency_ms",
        "jagarupa.outcome",
        "jagarupa.reason_code",
    }
)
MAX_VALUE_CHARS = 64
_BASE64 = re.compile(r"^[A-Za-z0-9+/=]{40,}$")
_UNSAFE = ("://", "sig=", "?se=", "base64", "\n")


def redact(key: str, value: Any) -> Any:
    if key not in GUARDIAN_ATTRIBUTES:
        raise ValueError(f"Span attribute '{key}' is not an allowed guardian attribute")
    if isinstance(value, bool | int | float):
        return value
    text = str(value)
    if len(text) > MAX_VALUE_CHARS or _BASE64.match(text) or any(m in text for m in _UNSAFE):
        return "[redacted]"
    if " " in text.strip():
        return "[redacted]"
    return text


def attributes(**attrs: Any) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in attrs.items():
        if value is None:
            continue
        name = key.replace("__", ".")
        out[name] = redact(name, value)
    return out


@contextmanager
def guardian_span(
    name: str, ctx: TenantContext | None = None, *, run_id: str | None = None, **attrs: Any
) -> Iterator[trace.Span]:
    started = time.monotonic()
    base = attributes(
        jagarupa__tenant=ctx.tenant_id if ctx else None, jagarupa__run=run_id, **attrs
    )
    with _tracer.start_as_current_span(PREFIX + name, attributes=base) as current:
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


def set_attrs(current: trace.Span, **attrs: Any) -> None:
    current.set_attributes(attributes(**attrs))


_slop_score = _meter.create_histogram("jr_guardian_slop_score", unit="1")
_first_pass = _meter.create_counter("jr_guardian_first_pass_pass")
_escalations = _meter.create_counter("jr_guardian_escalations")
_agreement = _meter.create_counter("jr_guardian_agreement")
_rule_hits = _meter.create_counter("jr_guardian_rule_hits")
_fidelity = _meter.create_counter("jr_guardian_fidelity_pass")


def record_verdict(
    *,
    stage: str,
    engine: str | None,
    slop_score: int | None,
    first_pass_pass: bool | None,
    escalated: bool,
    agreement: bool | None,
    rule_routes: list[tuple[str, str]],
    fidelity_pass: bool | None,
) -> None:
    """Dimensions are enums and ids only (no tenant id on metrics)."""
    base = {"stage": stage}
    if slop_score is not None:
        _slop_score.record(slop_score, base)
    if first_pass_pass is not None:
        _first_pass.add(1, {**base, "pass": first_pass_pass})
    if escalated:
        _escalations.add(1, base)
    if agreement is not None:
        _agreement.add(1, {**base, "agree": agreement})
    for rule_id, route in rule_routes:
        _rule_hits.add(1, {**base, "rule_id": rule_id, "route": route})
    if fidelity_pass is not None:
        _fidelity.add(1, {**base, "engine": engine or "unknown", "pass": fidelity_pass})
