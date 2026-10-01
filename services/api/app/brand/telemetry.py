"""Brand kit telemetry (T023): spans `jagarupa.brandkit.*` with ids, versions, stage latencies,
deployment, effort, fallback and token usage (incl. reasoning). No kit text or colors in spans."""

from __future__ import annotations

import time
from collections.abc import Iterator
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any

from opentelemetry import trace

from app.core.telemetry import set_attrs, span
from app.telemetry.spans import record_cost, set_canonical

if TYPE_CHECKING:
    from app.brand.ai import ModelResult, Usage
    from app.tenancy.context import TenantContext

PREFIX = "jagarupa.brandkit."


@contextmanager
def brandkit_span(
    name: str,
    ctx: TenantContext | None = None,
    *,
    run_id: str | None = None,
    kit_version: int | None = None,
    **attrs: Any,
) -> Iterator[trace.Span]:
    started = time.monotonic()
    base = {
        "tenant": ctx.tenant_id if ctx else None,
        "run": run_id,
        "kit_version": kit_version,
        "stage": name,
        **attrs,
    }
    with span(PREFIX + name, **base) as current:
        try:
            yield current
        except BaseException as exc:
            set_attrs(current, outcome="error", reason_code=type(exc).__name__)
            raise
        finally:
            set_attrs(current, latency_ms=int((time.monotonic() - started) * 1000))


def record_model(
    current: trace.Span, result: ModelResult | None, usage: Usage | None = None
) -> None:
    """Text model attributes (016 FR-038): deployment, model, effort, tokens and the estimated
    cost of the call."""
    used = result.usage if result is not None else usage
    set_attrs(
        current,
        deployment=result.deployment if result else None,
        effort=result.effort or None if result else None,
        fallback=result.fallback_used if result else None,
        usage_calls=used.calls if used else None,
        input_tokens=used.inputTokens if used else None,
        output_tokens=used.outputTokens if used else None,
        reasoning_tokens=used.reasoningTokens if used else None,
    )
    if result is None:
        return
    from app.campaign.agents import TOKEN_PRICES_USD

    set_canonical(current, gen_ai__request__model=result.model or None)
    prices = TOKEN_PRICES_USD.get(result.deployment)
    if prices is not None:
        usd = (used.inputTokens * prices[0] + used.outputTokens * prices[1]) / 1e6
        record_cost(current, usd, "estimate", deployment=result.deployment)
