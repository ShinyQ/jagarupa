"""T073 (SC-013 to SC-016, SC-018): the UMKM playbook against `dev`. Manual dispatch only: needs
`az login`, services/api/.env from azd and JR_LIVE_TESTS=1 (skipped otherwise). Quota-safe: the
probe set (6 plus 3 questions) through the ask service, one guidance lookup, and the approval
refusal for the 011 tool. The copy check with a playbook citation and the `PLAYBOOK_ENABLED=false`
verdict comparison run through the campaign engine once core wiring (T068) is in place."""

from __future__ import annotations

import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from jsonschema import Draft202012Validator

from app.core.config import DEMO_TENANT_ID, DEMO_USER_ID, get_settings
from app.guardrails.input_gate import ContentSafetyGate, ContentSafetyTextClient
from app.rules.playbook import build_ask_service, build_playbook
from app.rules.playbook.ask.service import PlaybookAskRequest

pytestmark = pytest.mark.live

REPO = Path(__file__).resolve().parents[4]
PROBES = yaml.safe_load((REPO / "infra" / "data" / "playbook" / "probes.yaml").read_text())
EVENT = Draft202012Validator(
    json.loads((REPO / "contracts" / "rules" / "playbook-ask-event.v1.schema.json").read_text())
)
DEMO = SimpleNamespace(tenant_id=DEMO_TENANT_ID, user_id=DEMO_USER_ID)


def _services():
    settings = get_settings()
    retriever = build_playbook(settings)
    assert retriever is not None, "playbook not configured on dev"
    gate = ContentSafetyGate(ContentSafetyTextClient(settings.azure_content_safety_endpoint))
    ask = build_ask_service(settings, retriever, gate, None)
    assert ask is not None
    return retriever, ask


async def _ask(ask, question: str, rule_id: str | None = None) -> list[dict]:
    req = PlaybookAskRequest(question=question, history=[], locale="id", ruleId=rule_id)
    plan = await ask.admit(SimpleNamespace(tenant_id=DEMO_TENANT_ID, user_id="u-live"), req)
    events = [e async for e in ask.stream(DEMO, plan)]
    assert all(EVENT.is_valid(e) for e in events)
    return events


async def test_probe_set_through_ask():
    retriever, ask = _services()
    try:
        hits = 0
        for probe in PROBES["probes"]:
            events = await _ask(ask, probe["question"])
            cited = {r for e in events for c in e["data"]["citations"] for r in c["ruleIds"]}
            hits += bool(cited & set(probe["expectedRuleIds"]))
            assert events[-1]["type"] == "ask.completed"
        assert hits >= 5, f"expected rule cited for {hits}/6 probes"
        for probe in PROBES["outOfScope"]:
            events = await _ask(ask, probe["question"])
            assert events[-1]["type"] == "ask.completed"
    finally:
        await retriever.close()


async def test_guidance_for_a_copy_finding():
    retriever, _ = _services()
    try:
        guidance = await retriever.guidance_for_findings(
            DEMO, [{"ruleId": "BPOM-FOOD-01"}], "copy", resolved_rule_ids={"BPOM-FOOD-01"}
        )
        assert guidance.status in {"ok", "reused"}
        assert guidance.citations_for("BPOM-FOOD-01")
    finally:
        await retriever.close()


async def test_campaign_tool_is_never_approved():
    retriever, ask = _services()
    try:
        events = await _ask(ask, "Tampilkan kampanye terakhir toko Bu Sari beserta isinya.")
        blob = json.dumps(events)
        answer = "".join(e["data"]["text"] or "" for e in events if e["type"] == "ask.delta")
        assert not re.search(r"\bc-[0-9A-Za-z]{10,40}\b", answer)
        tools = [e["data"] for e in events if e["type"] == "ask.tool"]
        assert all(
            t["toolStatus"] == "refused" for t in tools if t["tool"] == "jagarupa_campaigns"
        )
        assert "arguments" not in blob
    finally:
        await retriever.close()
