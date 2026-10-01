"""Campaign telemetry (T024, FR-070, constitution X; canonical names per 016 FR-037).

Spans `jr.campaign.<node>` per executor, hook call and loop with registry attributes only
(`app.telemetry`): tenant, run, step, engine, loop, verdict, cost, deployment, effort, token
counts and latency. Values are redacted: no brief text, prompts, URLs, SAS tokens or base64 can
reach a span (unknown keys are refused; long, URL-like or free-text strings are redacted).
"""

from __future__ import annotations

import time
from collections.abc import Iterator
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any

from opentelemetry import trace

from app.telemetry.spans import canonical_attributes, record_cost

if TYPE_CHECKING:
    from app.campaign.agents import AgentResult
    from app.tenancy.context import TenantContext

_tracer = trace.get_tracer("jagarupa.api.campaign")
_instrumented = False

PREFIX = "jr.campaign."
MAX_VALUE_CHARS = 64


def redact(key: str, value: Any) -> Any:
    return attributes(**{key.replace(".", "__"): value}).get(key)


def attributes(**attrs: Any) -> dict[str, Any]:
    """Keyword names use `__` for dots: `jagarupa__loop=1`, `gen_ai__usage__input_tokens=10`.
    Free text (sentences) never reaches a span: only ids, enums and numbers do."""
    return canonical_attributes(attrs, max_chars=MAX_VALUE_CHARS, allow_spaces=False)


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
        jagarupa__step=node,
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


def record_agent(current: trace.Span, result: AgentResult, *, tenant_id: str | None = None) -> None:
    """Text model span attributes (016 FR-038) and the estimated cost of the call."""
    from app.campaign.agents import DEPLOYMENT_MODELS, TOKEN_PRICES_USD

    usage = result.usage
    set_span_attrs(
        current,
        gen_ai__operation__name="chat",
        gen_ai__request__model=DEPLOYMENT_MODELS.get(result.deployment, result.deployment),
        gen_ai__request__reasoning_effort=result.effort or None,
        jagarupa__llm__deployment=result.deployment,
        jagarupa__degraded=result.degraded,
        gen_ai__usage__input_tokens=usage.get("inputTokens"),
        gen_ai__usage__output_tokens=usage.get("outputTokens"),
        jagarupa__usage__reasoning_tokens=usage.get("reasoningTokens"),
    )
    price_in, price_out = TOKEN_PRICES_USD.get(result.deployment, (0.0, 0.0))
    usd = (usage.get("inputTokens", 0) * price_in + usage.get("outputTokens", 0) * price_out) / 1e6
    record_cost(current, usd, "estimate", deployment=result.deployment, tenant_id=tenant_id)
