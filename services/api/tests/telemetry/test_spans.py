"""T048 (016 FR-035 to FR-039, FR-043): canonical attributes, strict and production validation,
redaction of long strings, signed URLs, emails and phone numbers, eval markers and trace ids."""

from __future__ import annotations

from contextlib import contextmanager

import pytest

from app.core import telemetry as core_telemetry
from app.telemetry import spans
from app.telemetry.redaction import REDACTED, sensitive_capture_enabled, unsafe_reason
from app.telemetry.spans import (
    TelemetryAttributeError,
    canonical_attributes,
    dropped_counts,
    mark_eval,
    record_cost,
    record_text_usage,
)


class SpySpan:
    def __init__(self) -> None:
        self.attrs: dict = {}

    def set_attributes(self, attrs: dict) -> None:
        self.attrs.update(attrs)


def test_names_map_to_canonical():
    out = canonical_attributes(
        {"tenant": "t-umkm-alpha", "jagarupa__loop": 2, "gen_ai.request.model": "gpt-6-luna"},
        strict=True,
    )
    assert out == {
        "jagarupa.tenant": "t-umkm-alpha",
        "jagarupa.loop": 2,
        "gen_ai.request.model": "gpt-6-luna",
    }
    legacy = core_telemetry._attributes({"deployment": "chat", "effort": "xhigh", "assets": 3})
    assert legacy == {
        "jagarupa.llm.deployment": "chat",
        "gen_ai.request.reasoning_effort": "xhigh",
        "jagarupa.library.assets": 3,
    }


def test_unknown_key_dropped_and_counted_in_production():
    before = dropped_counts()["unknown"]
    out = canonical_attributes({"jagarupa.made_up": 1, "jagarupa.run": "r-1"}, strict=False)
    assert out == {"jagarupa.run": "r-1"}
    assert dropped_counts()["unknown"] == before + 1


def test_unknown_forbidden_and_alias_raise_in_strict_mode():
    with pytest.raises(TelemetryAttributeError):
        canonical_attributes({"jagarupa.made_up": 1}, strict=True)
    with pytest.raises(TelemetryAttributeError):
        canonical_attributes({"jagarupa.tier": "gold"}, strict=True)
    with pytest.raises(TelemetryAttributeError, match="jagarupa.cost_usd"):
        canonical_attributes({"jagarupa.cost": 1.0}, strict=True)
    with pytest.raises(TelemetryAttributeError):
        canonical_attributes({"jagarupa.loop": "one"}, strict=True)


def test_alias_renamed_and_forbidden_dropped_in_production():
    before = dropped_counts()["alias"]
    out = canonical_attributes({"jagarupa.iteration": 2, "jagarupa.tier": "x"}, strict=False)
    assert out == {"jagarupa.loop": 2}
    assert dropped_counts()["alias"] == before + 1


def test_strict_mode_defaults(monkeypatch):
    monkeypatch.delenv("JR_TELEMETRY_STRICT", raising=False)
    assert spans.strict_mode() is True  # pytest is loaded
    monkeypatch.setenv("JR_TELEMETRY_STRICT", "0")
    assert spans.strict_mode() is False
    monkeypatch.setenv("JR_TELEMETRY_STRICT", "1")
    assert spans.strict_mode() is True


@pytest.mark.parametrize(
    "value",
    [
        "x" * 201,
        "https://stjr.blob.core.windows.net/t-a/x.png?sv=2024&sig=abc",
        "sp=r&se=2026-01-01&sig=abc",
        "budi.santoso@example.co.id",
        "hubungi 0812-3456-7890",
        "+62 812 3456 7890",
        "iVBORw0KGgo" + "A" * 100,
    ],
)
def test_unsafe_strings_redacted(value):
    assert unsafe_reason(value) is not None
    out = canonical_attributes({"jagarupa.reason_code": value}, strict=True)
    assert out == {"jagarupa.reason_code": REDACTED}


@pytest.mark.parametrize("value", ["G1_BLOCKED", "t-umkm-alpha", "r-01JAGARUPA", "1088x1088"])
def test_safe_strings_pass(value):
    assert unsafe_reason(value) is None


def test_string_list_and_cost_helpers():
    span = SpySpan()
    record_cost(span, 0.0421234567, "estimate", metric=False)
    mark_eval(span, "er_01JEVALRUN", "GB-03")
    spans.set_canonical(span, rule_ids=["CLM-HEALTH-01", "HAL-01"])
    assert span.attrs == {
        "jagarupa.cost_usd": 0.042123,
        "jagarupa.cost_source": "estimate",
        "jagarupa.eval_run": "er_01JEVALRUN",
        "jagarupa.golden_brief": "GB-03",
        "jagarupa.rule_ids": ["CLM-HEALTH-01", "HAL-01"],
    }


def test_text_usage_attributes():
    span = SpySpan()
    record_text_usage(
        span,
        {
            "deployment": "vision-judge",
            "model": "gpt-6-sol",
            "effort": "high",
            "inputTokens": 100,
            "outputTokens": 20,
            "reasoningTokens": 12,
            "usd": 0.001,
        },
    )
    assert span.attrs["gen_ai.request.reasoning_effort"] == "high"
    assert span.attrs["jagarupa.llm.deployment"] == "vision-judge"
    assert span.attrs["jagarupa.usage.reasoning_tokens"] == 12
    assert span.attrs["jagarupa.cost_usd"] == 0.001


def test_sensitive_capture_only_for_eval_tenant():
    class S:
        eval_sensitive_data = True
        eval_tenant_id = "t-jr-eval"

    assert sensitive_capture_enabled("t-jr-eval", S()) is True
    assert sensitive_capture_enabled("t-umkm-alpha", S()) is False
    S.eval_sensitive_data = False
    assert sensitive_capture_enabled("t-jr-eval", S()) is False
    assert sensitive_capture_enabled("t-jr-eval", None) is False


def test_jr_span_validates_attributes():
    seen: list[dict] = []

    class Tracer:
        @contextmanager
        def start_as_current_span(self, name, kind=None, attributes=None):
            seen.append({"name": name, **(attributes or {})})
            yield SpySpan()

    with spans.jr_span("jr.eval.run", tracer=Tracer(), tenant="t-jr-eval", eval_run="er_0001"):
        pass
    assert seen == [
        {"name": "jr.eval.run", "jagarupa.tenant": "t-jr-eval", "jagarupa.eval_run": "er_0001"}
    ]
    with pytest.raises(TelemetryAttributeError):
        with spans.jr_span("jr.x", tracer=Tracer(), prompt="hello"):
            pass
