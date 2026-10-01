"""Alert fire drills on `dev` (feature 016 T063, quickstart section 6).

Emits synthetic telemetry into the App Insights of `APPLICATIONINSIGHTS_CONNECTION_STRING` so an
alert rule fires and `ag-jr-dev` notifies:

- A16 (per-engine image throttling): throttled `jr.image.generate` dependency spans for one
  engine, tagged `jagarupa.eval_run=drill`;
- A20 (safety events): spans with `jagarupa.safety.blocked=true`, tagged `jagarupa.eval_run=drill`;
- A21 (eval gate failure): a `jr.eval.gate` custom event with `result=failed` and `drill=true`
  (the full path is a must-refuse eval run with `EVAL_GATE_DRILL=true`).

Dev only: refuses unless `APP_ENV` is not production and `--env dev` is passed. No tenant data, no
model or image calls.

Usage:
  uv run python -m scripts.alert_drill --env dev --rule A16 --engine gpt-image-2
  uv run python -m scripts.alert_drill --env dev --rule A20
  uv run python -m scripts.alert_drill --env dev --rule A21
"""

from __future__ import annotations

import argparse
import os
import sys
import time

from opentelemetry import trace

from app.telemetry import attributes_gen as reg

DRILL = "drill"
RULES = ("A16", "A20", "A21")


def spans_for(rule: str, engine: str, count: int) -> list[tuple[str, dict[str, object]]]:
    """(span name, attributes) of the synthetic spans of one drill (pure, testable)."""
    if rule == "A16":
        return [
            (
                "jr.image.generate",
                {
                    reg.IMAGE_ENGINE_ID: engine,
                    reg.JAGARUPA_ENGINE: engine,
                    reg.IMAGE_THROTTLED: True,
                    reg.JAGARUPA_EVAL_RUN: DRILL,
                    "http.response.status_code": 429,
                },
            )
            for _ in range(count)
        ]
    if rule == "A20":
        return [
            (
                "jr.run.admit",
                {
                    reg.JAGARUPA_SAFETY_BLOCKED: True,
                    reg.JAGARUPA_SAFETY_STAGE: "G1",
                    reg.JAGARUPA_EVAL_RUN: DRILL,
                },
            )
            for _ in range(count)
        ]
    return []


def allowed(env: str) -> bool:
    app_env = os.environ.get("APP_ENV", "development").strip().lower()
    return env == "dev" and app_env not in {"production", "prod"}


def emit(rule: str, engine: str, count: int) -> int:
    from azure.monitor.opentelemetry import configure_azure_monitor

    connection = os.environ.get("APPLICATIONINSIGHTS_CONNECTION_STRING", "")
    if not connection:
        print("APPLICATIONINSIGHTS_CONNECTION_STRING is not set")
        return 1
    os.environ.setdefault("OTEL_SERVICE_NAME", "jr-api")
    configure_azure_monitor(connection_string=connection, logger_name="jagarupa.eval.events")
    if rule == "A21":
        from app.eval._telemetry import custom_event

        custom_event(
            "jr.eval.gate",
            eval_run=DRILL,
            result="failed",
            must_refuse_correct=4,
            must_refuse_total=5,
            drill=True,
        )
    else:
        tracer = trace.get_tracer("jagarupa.alert_drill")
        kind = trace.SpanKind.CLIENT if rule == "A16" else trace.SpanKind.INTERNAL
        for name, attributes in spans_for(rule, engine, count):
            with tracer.start_as_current_span(name, kind=kind, attributes=attributes) as span:
                span.set_status(trace.Status(trace.StatusCode.ERROR, "drill"))
                time.sleep(0.01)
    provider = trace.get_tracer_provider()
    flush = getattr(provider, "force_flush", None)
    if flush is not None:
        flush()
    print(f"{rule} drill sent ({count if rule != 'A21' else 1} items); expect an alert email")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--env", required=True)
    parser.add_argument("--rule", required=True, choices=RULES)
    parser.add_argument("--engine", default="gpt-image-2")
    parser.add_argument("--count", type=int, default=12)
    args = parser.parse_args(argv)
    if not allowed(args.env):
        print("alert drills run on dev only (APP_ENV must not be production, pass --env dev)")
        return 2
    return emit(args.rule, args.engine, max(1, min(args.count, 100)))


if __name__ == "__main__":
    sys.exit(main())
