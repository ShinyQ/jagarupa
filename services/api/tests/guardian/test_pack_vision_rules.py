"""008 T043 (issue #66): pack vision rules from `RulesHook.vision_rules` reach the first-pass and
final-judge catalogs, judge findings on them keep the pack severity, message key and `verified`
flag, fail their `rules_hook` gate, and a missing or failing hook adds no rule ids."""

from __future__ import annotations

from typing import Any

import pytest

from app.campaign import hooks
from app.campaign.hooks.rules import DefaultRules
from app.guardian.checks.text.rules_bridge import pack_vision_rules
from app.guardian.hooks_impl import campaign_brief
from tests.guardian.doubles import FakeJudgeChat
from tests.guardian.doubles import judgment as make_judgment
from tests.guardian.test_aggregate import ALL_GOOD, RUBRIC
from tests.guardian.test_slop_gate import ctx, image, make_engine, subject
from tests.rules.doubles import store_for
from tests.rules.test_copy_and_text_checks import brand as rules_brand
from tests.rules.test_copy_and_text_checks import brief as rules_brief
from tests.rules.test_copy_and_text_checks import hook_with

INSTRUCTION = "Check whether any halal logo appears and that it matches the official mark."
HAL = {
    "ruleId": "HAL-01",
    "severity": "BLOCKER",
    "instruction": INSTRUCTION,
    "stages": ["in_loop", "final"],
    "referenceAsset": "halal_mark_official",
    "fix": "post",
    "messageKey": "rules.HAL-01",
    "verified": False,
    "packId": "reg/halal-id",
    "packVersion": 1,
}


@pytest.fixture(autouse=True)
def _reset_hooks():
    yield
    hooks.reset()


class PackRules(DefaultRules):
    def __init__(self, items: list[Any] | Exception) -> None:
        self.items = items
        self.calls: list[tuple[Any, str]] = []

    async def vision_rules(self, ctx, brand, brief, stage):  # noqa: ARG002
        self.calls.append((brief, stage))
        if isinstance(self.items, Exception):
            raise self.items
        return self.items


async def test_pack_rules_are_validated_and_filtered_by_stage():
    hooks.set_default(
        "rules",
        PackRules(
            [
                HAL,
                {**HAL, "instruction": "duplicate"},
                {**HAL, "ruleId": "EPI-03", "stages": ["final"]},
                {**HAL, "ruleId": "bad id"},
                {**HAL, "ruleId": "HAL-02", "instruction": "  "},
                {**HAL, "ruleId": "HAL-03", "fix": "input", "severity": "INFO", "messageKey": "X"},
                "not a dict",
            ]
        ),
    )
    rules = await pack_vision_rules(ctx(), None, None, "in_loop")
    assert [r["ruleId"] for r in rules] == ["HAL-01", "HAL-03"]
    assert rules[0]["instruction"] == INSTRUCTION and rules[0]["verified"] is False
    assert rules[1]["fix"] == "none" and rules[1]["severity"] == "MAJOR"
    assert rules[1]["messageKey"] is None


async def test_missing_or_failing_hook_adds_no_rules():
    hooks.set_default("rules", DefaultRules())
    assert await pack_vision_rules(ctx(), None, None, "final") == []
    hooks.set_default("rules", PackRules(RuntimeError("packs down")))
    assert await pack_vision_rules(ctx(), None, None, "final") == []


async def test_pack_rule_reaches_the_judge_and_fails_its_gate():
    hal = {"ruleId": "HAL-01", "severity": "MINOR", "fix": "post", "region": [0.1, 0.1, 0.2, 0.2]}
    chat = FakeJudgeChat(
        {
            "chat": make_judgment(ALL_GOOD, [hal]),
            "vision-judge": make_judgment(ALL_GOOD, [hal]),
        }
    )
    rules = PackRules([HAL])
    hooks.set_default("rules", rules)
    engine, _ = make_engine(chat)
    marker = object()
    result = await engine.evaluate(ctx(), subject(image(), brief=marker))
    assert rules.calls == [(marker, "in_loop")]
    assert chat.prompts and all("HAL-01" in p and INSTRUCTION in p for p in chat.prompts)
    found = [f for f in result.verdict.findings if f.ruleId == "HAL-01"]
    assert found, result.verdict.findings
    f = found[0]
    assert f.severity == "BLOCKER" and f.messageKey == "rules.HAL-01"
    assert f.method == "vision" and f.gate == "brand" and f.verified is False
    assert f.fix == "post" and f.targetAgent == "composer"
    assert result.verdict.verdict != "pass"


async def test_without_pack_rules_the_judge_cannot_report_them():
    hal = {"ruleId": "HAL-01", "fix": "post"}
    chat = FakeJudgeChat({"chat": make_judgment(ALL_GOOD, [hal])})
    hooks.set_default("rules", PackRules(RuntimeError("down")))
    engine, repo = make_engine(chat)
    result = await engine.evaluate(ctx(), subject(image()))
    assert not [f for f in result.verdict.findings if f.ruleId == "HAL-01"]
    assert all("HAL-01" not in p for p in chat.prompts)
    warnings = next(iter(repo.docs.values()))["judgeWarnings"]
    assert any(w["kind"] == "unknown_rule" for w in warnings)


async def test_real_rules_hook_supplies_halal_vision_rules_for_the_run_brief():
    hook = hook_with(store_for(), None)
    hooks.set_default("rules", hook)
    run_brief = campaign_brief(rules_brief().model_dump(mode="json", exclude_none=True))
    assert run_brief is not None
    brand = rules_brand(rubric=RUBRIC, rubric_id="rb-alpha", rubric_version="1.0.0")
    rules = await pack_vision_rules(ctx(), brand, run_brief, "final")
    ids = {r["ruleId"] for r in rules}
    assert {"HAL-01", "HAL-02"} <= ids
    assert all(r["messageKey"] and r["instruction"] for r in rules)


def test_campaign_brief_parse():
    assert campaign_brief({}) is None
    assert campaign_brief({"schemaVersion": 1, "goal": "promo"}) is None


CITE = {
    "refId": "pb-1",
    "sourceFile": "umkm/klaim-iklan.md",
    "section": "Klaim superlatif",
    "ruleIds": ["EPI-01"],
    "excerpt": "Hindari kata paling tanpa bukti.",
    "playbookVersion": "pb-20260930-0a1b2c3d",
}


class CitingRules(DefaultRules):
    async def copy_checks(self, ctx, copy, brief, brand):  # noqa: ARG002
        from app.campaign.hooks.base import CopyRules
        from app.campaign.models import Finding

        finding = Finding(
            ruleId="EPI-01",
            severity="MAJOR",
            fix="rewrite",
            targetAgent="copywriter",
            messageKey="rules.EPI-01",
        )
        return CopyRules(
            findings=[finding],
            rule_findings=[
                {"ruleId": "EPI-01", "playbookCitations": [CITE, {"refId": "partial"}]},
                {"ruleId": "UUPK-01", "playbookCitations": [CITE]},
            ],
        )


def test_playbook_citations_keep_complete_items_per_rule():
    from app.guardian.checks.text.rules_bridge import playbook_citations

    out = playbook_citations(
        [
            {"ruleId": "EPI-01", "playbookCitations": [CITE] * 5 + [{"refId": "x"}]},
            {"ruleId": "EPI-01", "playbookCitations": [{**CITE, "refId": "later"}]},
            {"ruleId": "HAL-01"},
            "junk",
        ]
    )
    assert list(out) == ["EPI-01"] and len(out["EPI-01"]) == 3
    assert out["EPI-01"][0] == CITE


async def test_final_gate_report_carries_playbook_citations():
    from jsonschema import Draft202012Validator

    from app.guardian.report import project
    from tests.guardian.doubles import FakeRead
    from tests.guardian.test_engine_flow import REPORT_SCHEMA
    from tests.guardian.test_final_gate import HEADLINE, asset, compose, gate, words
    from tests.guardian.test_slop_gate import RUN, brand

    hooks.set_default("rules", CitingRules())
    impl, store, repo = gate(FakeRead(words((HEADLINE, 0.06))))
    verdict = await impl.evaluate(ctx(), compose(store, [asset()]), brand())
    assert any(f.ruleId == "EPI-01" and f.method == "text" for f in verdict.findings)
    doc = next(iter(repo.docs.values()))
    assert doc["playbookCitations"] == {"EPI-01": [CITE]}  # UUPK-01 has no verdict finding
    report = project(RUN, list(repo.docs.values()))
    Draft202012Validator(REPORT_SCHEMA).validate(report)
    found = [f for v in report["verdicts"] for f in v["findings"] if f["ruleId"] == "EPI-01"]
    assert found and found[0]["playbookCitations"] == [CITE]
