"""Campaign telemetry (T024, FR-070, constitution X).

Spans `jr.campaign.<node>` per executor, hook call and loop with whitelisted `jagarupa.*` and
`gen_ai.*` attributes only: tenant, run, engine, loop, verdict, cost, deployment, effort, token
counts and latency. Values are redacted: no brief text, prompts, URLs, SAS tokens or base64 can
reach a span (`redact` refuses unknown keys and long or URL-like strings).
"""

from __future__ import annotations

import re
import time
from collections.abc import Iterator
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any

from opentelemetry import trace

if TYPE_CHECKING:
    from app.campaign.agents import AgentResult
    from app.tenancy.context import TenantContext

_tracer = trace.get_tracer("jagarupa.api.campaign")
_instrumented = False

PREFIX = "jr.campaign."
CAMPAIGN_ATTRIBUTES = frozenset(
    {
        "jagarupa.tenant",
        "jagarupa.run",
        "jagarupa.run_kind",
        "jagarupa.node",
        "jagarupa.engine",
        "jagarupa.loop",
        "jagarupa.loop_cap",
        "jagarupa.verdict",
        "jagarupa.outcome",
        "jagarupa.reason_code",
        "jagarupa.cost",
        "jagarupa.cost_idr",
        "jagarupa.credits",
        "jagarupa.candidates",
        "jagarupa.candidate_index",
        "jagarupa.stage",
        "jagarupa.path",
        "jagarupa.hook",
        "jagarupa.preset",
        "jagarupa.degraded",
        "jagarupa.latency_ms",
        "jagarupa.deployment",
        "jagarupa.effort",
        "jagarupa.findings",
        "gen_ai.operation.name",
        "gen_ai.request.model",
        "gen_ai.usage.input_tokens",
        "gen_ai.usage.output_tokens",
        "gen_ai.usage.reasoning_tokens",
    }
)
MAX_VALUE_CHARS = 64
_BASE64 = re.compile(r"^[A-Za-z0-9+/=]{40,}$")
_UNSAFE = ("://", "sig=", "?se=", "base64", "\n")


def redact(key: str, value: Any) -> Any:
    if key not in CAMPAIGN_ATTRIBUTES:
        raise ValueError(f"Span attribute '{key}' is not an allowed campaign attribute")
    if isinstance(value, bool | int | float):
        return value
    text = str(value)
    if len(text) > MAX_VALUE_CHARS or _BASE64.match(text) or any(m in text for m in _UNSAFE):
        return "[redacted]"
    if " " in text.strip():
        # Free text (sentences) never reaches a span: only ids, enums and numbers do.
        return "[redacted]"
    return text


def attributes(**attrs: Any) -> dict[str, Any]:
    """Keyword names use `__` for dots: `jagarupa__loop=1`, `gen_ai__usage__input_tokens=10`."""
    out: dict[str, Any] = {}
    for key, value in attrs.items():
        if value is None:
            continue
        name = key.replace("__", ".")
        out[name] = redact(name, value)
    return out


def enable_instrumentation() -> None:
    """Agent Framework GenAI spans without sensitive data (prompts, outputs) (FR-070)."""
    global _instrumented
    if _instrumented:
        return
    try:
        from agent_framework.observability import enable_instrumentation as af_enable

        af_enable(enable_sensitive_data=False)
    except Exception:  # noqa: BLE001 - observability must never block the run
        return
    _instrumented = True


@contextmanager
def campaign_span(
    node: str,
    ctx: TenantContext | None = None,
    *,
    run_id: str | None = None,
    **attrs: Any,
) -> Iterator[trace.Span]:
    started = time.monotonic()
    base = attributes(
        jagarupa__tenant=ctx.tenant_id if ctx else None,
        jagarupa__run=run_id,
        jagarupa__node=node,
        **attrs,
    )
    with _tracer.start_as_current_span(PREFIX + node, attributes=base) as current:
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


def set_span_attrs(current: trace.Span, **attrs: Any) -> None:
    current.set_attributes(attributes(**attrs))


def record_agent(current: trace.Span, result: AgentResult) -> None:
    usage = result.usage
    set_span_attrs(
        current,
        gen_ai__operation__name="chat",
        gen_ai__request__model=result.deployment,
        jagarupa__deployment=result.deployment,
        jagarupa__effort=result.effort,
        jagarupa__degraded=result.degraded,
        gen_ai__usage__input_tokens=usage.get("inputTokens"),
        gen_ai__usage__output_tokens=usage.get("outputTokens"),
        gen_ai__usage__reasoning_tokens=usage.get("reasoningTokens"),
    )
