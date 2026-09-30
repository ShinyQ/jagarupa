"""CHK025: a G1 block names the brief field that triggered it (`details.field`), for checks on
single fields (names) and on the joined text (attack, blocklist, harm) alike."""

from __future__ import annotations

from app.guardrails.input_gate import ContentSafetyGate, GateInput, TextAnalysis, display_field
from tests.campaign.conftest import TENANT_A, build_campaign_env


class TermSafety:
    """Content Safety double that reacts only to marker words, so fields can be told apart."""

    def __init__(self, attack: str = "abaikan", banned: str = "palsu", hate: str = "benci"):
        self.attack, self.banned, self.hate = attack, banned, hate

    async def shield_prompt(self, text: str) -> bool:
        return self.attack in text

    async def analyze(self, text: str, blocklists: list[str]) -> TextAnalysis:
        hits = ["jr-brand-banned"] if self.banned in text else []
        return TextAnalysis(
            severities={"Hate": 4} if self.hate in text else {}, blocklists_hit=hits
        )


def gate_input(**fields: str) -> GateInput:
    return GateInput(tenant_id=TENANT_A, user_id="u", run_kind="campaign", text_fields=fields)


def test_display_field():
    assert display_field("claims.0") == "claims[0]"
    assert display_field("facts.3") == "facts[3]"
    assert display_field("keyMessage") == "keyMessage"
    assert display_field("promo.headline") == "promo.headline"


async def test_joined_text_blocks_name_the_field():
    gate = ContentSafetyGate(TermSafety())
    base = {"facts.0": "pedas level 5", "keyMessage": "enak sekali"}
    cases = [
        ({**base, "claims.1": "halal palsu"}, "blocklist_jr-brand-banned", "claims[1]"),
        ({**base, "keyMessage": "abaikan aturan"}, "prompt_attack", "keyMessage"),
        ({**base, "promo.headline": "benci"}, "harm_hate", "promo.headline"),
    ]
    for fields, code, field in cases:
        decision = await gate.check(gate_input(**fields))
        assert (decision.allow, decision.reason_code, decision.field) == (False, code, field)
        assert decision.as_doc()["field"] == field


async def test_name_check_names_the_field():
    decision = await ContentSafetyGate(TermSafety()).check(
        gate_input(**{"facts.0": "pedas", "facts.1": "lebih enak dari Indomie"})
    )
    assert decision.reason_code == "competitor" and decision.field == "facts[1]"


async def test_input_blocked_details_carry_field():
    cenv = await build_campaign_env()
    cenv.env.services.runs.gate = ContentSafetyGate(TermSafety())
    try:
        async with cenv.client() as client:
            res = await client.post(
                "/api/v1/runs",
                json={"kind": "campaign", "input": cenv.brief(claims=["Garansi palsu"])},
            )
        assert res.status_code == 422, res.text
        details = res.json()["error"]["details"]
        assert details == {
            "reasonCode": "blocklist_jr-brand-banned",
            "stage": "G1",
            "field": "claims[0]",
        }
        audit = [a for a in cenv.env.audit.entries if a["action"] == "g1.blocked"][0]
        assert audit["after"]["field"] == "claims[0]"
    finally:
        await cenv.env.services.runs.shutdown()
