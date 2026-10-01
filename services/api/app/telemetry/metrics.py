"""OTel metrics (016 FR-049) with low-cardinality dimensions only: engine, deployment, outcome,
stage, run kind, cost source and an `eval` flag so live metrics and alerts can exclude eval
traffic (FR-043). No tenant or run ids on metrics."""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from opentelemetry import metrics

_meter = metrics.get_meter("jagarupa.api.telemetry")


@lru_cache(maxsize=1)
def _instruments() -> dict[str, Any]:
    return {
        "run_duration": _meter.create_histogram(
            "jr_run_duration_ms", unit="ms", description="Run duration from start to terminal"
        ),
        "run_outcomes": _meter.create_counter(
            "jr_run_outcomes_total", description="Terminal run outcomes"
        ),
        "image_calls": _meter.create_counter(
            "jr_image_calls_total", description="Image engine calls"
        ),
        "image_throttled": _meter.create_counter(
            "jr_image_throttled_total", description="Image engine calls that saw a 429"
        ),
        "safety_events": _meter.create_counter(
            "jr_safety_events_total", description="Guardrail blocks and discards"
        ),
        "cost_usd": _meter.create_counter(
            "jr_cost_usd_total", unit="USD", description="Estimated or actual model cost"
        ),
        "dropped": _meter.create_counter(
            "jr_telemetry_attributes_dropped_total",
            description="Span attributes dropped or redacted by registry validation",
        ),
    }


def _dim(value: str | None) -> str:
    return (value or "unknown")[:40]


def record_run(
    duration_ms: float, *, run_kind: str, outcome: str, eval_traffic: bool = False
) -> None:
    labels = {"run_kind": _dim(run_kind), "outcome": _dim(outcome), "eval": eval_traffic}
    _instruments()["run_duration"].record(max(0.0, duration_ms), labels)
    _instruments()["run_outcomes"].add(1, labels)


def record_image_call(
    *, engine: str | None, deployment: str | None, outcome: str, eval_traffic: bool = False
) -> None:
    _instruments()["image_calls"].add(
        1,
        {
            "engine": _dim(engine),
            "deployment": _dim(deployment),
            "outcome": _dim(outcome),
            "eval": eval_traffic,
        },
    )


def record_image_throttled(
    *, engine: str | None, deployment: str | None, count: int = 1, eval_traffic: bool = False
) -> None:
    if count <= 0:
        return
    _instruments()["image_throttled"].add(
        count, {"engine": _dim(engine), "deployment": _dim(deployment), "eval": eval_traffic}
    )


def record_safety_event(
    *, stage: str, category: str | None = None, eval_traffic: bool = False
) -> None:
    _instruments()["safety_events"].add(
        1, {"stage": _dim(stage), "category": _dim(category), "eval": eval_traffic}
    )


def record_cost_usd(
    usd: float,
    *,
    source: str,
    engine: str | None = None,
    deployment: str | None = None,
    eval_traffic: bool = False,
) -> None:
    if usd <= 0:
        return
    _instruments()["cost_usd"].add(
        usd,
        {
            "source": _dim(source),
            "engine": _dim(engine),
            "deployment": _dim(deployment),
            "eval": eval_traffic,
        },
    )


def record_dropped(reason: str) -> None:
    _instruments()["dropped"].add(1, {"reason": _dim(reason)})
