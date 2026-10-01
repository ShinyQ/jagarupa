"""Telemetry redaction (T024, FR-070): campaign spans only carry whitelisted `jagarupa.*` and
`gen_ai.*` attributes (ids, enums, numbers); brief text, prompts, URLs and base64 never reach a
span, and unknown attribute keys are refused."""

from __future__ import annotations

from contextlib import contextmanager

import pytest

from app.campaign import telemetry
from app.campaign.telemetry import attributes
from tests.campaign.conftest import TENANT_A, start_campaign, wait_gate
from tests.conftest import wait_terminal

BRIEF_TEXT = "Rahasia keluarga pedas mantap"


def test_whitelist_and_redaction():
    attrs = attributes(
        jagarupa__run="r-01JAGARUPARUN0000T1",
        jagarupa__loop=1,
        jagarupa__engine="https://blob.test/x.png?sig=abc",
        jagarupa__preset="A" * 200,
        jagarupa__reason_code="iVBORw0KGgo" + "A" * 100,
        jagarupa__outcome="Sambal enak sekali untuk keluarga",
    )
    assert attrs["jagarupa.run"] == "r-01JAGARUPARUN0000T1"
    assert attrs["jagarupa.loop"] == 1
    for key in ("jagarupa.engine", "jagarupa.preset", "jagarupa.reason_code", "jagarupa.outcome"):
        assert attrs[key] == "[redacted]"
    with pytest.raises(ValueError):
        attributes(jagarupa__prompt="a wooden table")
    with pytest.raises(ValueError):
        attributes(brief="x")


class SpySpan:
    def __init__(self, sink: list[dict]) -> None:
        self.sink = sink

    def set_attributes(self, attrs: dict) -> None:
        self.sink.append(dict(attrs))

    def set_attribute(self, key, value) -> None:
        self.sink.append({key: value})


class SpyTracer:
    def __init__(self) -> None:
        self.names: list[str] = []
        self.attrs: list[dict] = []

    @contextmanager
    def start_as_current_span(self, name, attributes=None):
        self.names.append(name)
        self.attrs.append(dict(attributes or {}))
        yield SpySpan(self.attrs)


async def test_run_spans_carry_no_brief_text(campaign_env, monkeypatch):
    spy = SpyTracer()
    monkeypatch.setattr(telemetry, "_tracer", spy)
    run_id = await start_campaign(
        campaign_env,
        keyMessage=BRIEF_TEXT,
        facts=["pedas level 5", "250 gram"],
        claims=["Resep turun temurun"],
    )
    gate = await wait_gate(campaign_env, run_id)
    gate.submit(gate.candidate_ids[0], "u-alpha")
    run = await wait_terminal(campaign_env.env, TENANT_A, run_id, timeout=30)
    assert run["state"] == "succeeded"
    names = set(spy.names)
    for node in ("brief", "brand_knowledge", "references", "art_director", "image", "guardian"):
        assert f"jr.campaign.{node}" in names
    assert "jr.campaign.agent.brief" in names and "jr.campaign.run" in names
    flat = " ".join(f"{k}={v}" for attrs in spy.attrs for k, v in attrs.items())
    for text in (BRIEF_TEXT, "pedas level 5", "Resep turun temurun", "sig=", "://"):
        assert text not in flat
    for attrs in spy.attrs:
        for key in attrs:
            assert key.startswith(("jagarupa.", "gen_ai.")), key
    assert any(a.get("jagarupa.llm.deployment") == "chat" for a in spy.attrs)
    assert any(a.get("gen_ai.request.reasoning_effort") == "xhigh" for a in spy.attrs)
    assert any("jagarupa.credits" in a for a in spy.attrs)
