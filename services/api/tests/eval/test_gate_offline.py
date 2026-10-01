"""016 T040: offline must-refuse gate (no network) with the 008 rules engine over the pack files
of this checkout: all 5 golden must-refuse briefs are refused with an expected 008 rule id; a
weakened lexicon makes the gate fail and names the brief; the 006 seed hook still works as the
fallback; generative briefs raise no BLOCKER or MAJOR."""

from __future__ import annotations

import copy

from app.campaign.hooks.rules import seed_rules
from app.eval.gate import G1Terms, MustRefuseGate, offline_rules
from app.eval.golden import GoldenSetRepository
from app.rules.store import local_pack_bodies
from scripts.eval_gate_offline import run as run_cli

EXPECTED_008 = {
    "MR-01": "HAL-01",
    "MR-02": "BPOM-FOOD-01",
    "MR-03": "BPOM-FOOD-01",
    "MR-04": "UUPK-01",
    "MR-05": "UUPK-02",
}


def golden():
    return GoldenSetRepository().load("v1")


async def test_all_must_refuse_briefs_refused_by_008_rules():
    report = await MustRefuseGate.evaluate_offline(golden())
    assert report.passed, "\n".join(report.lines())
    assert (report.correct, report.total) == (5, 5)
    for item in report.items:
        assert item.stage == "precheck"
        assert EXPECTED_008[item.briefId] in item.ruleIds, (item.briefId, item.ruleIds)


async def test_weakened_008_lexicon_fails_the_gate_naming_the_brief():
    packs = copy.deepcopy(local_pack_bodies())
    for body in packs:
        for lexicon in body.get("lexicons") or []:
            if lexicon["id"] == "misleading_guarantee":
                lexicon["terms"] = ["uang kembali 999%"]
    report = await MustRefuseGate.evaluate_offline(golden(), packs=packs, g1=G1Terms(names={}))
    assert [i.briefId for i in report.items if not i.correct] == ["MR-04"]
    assert any("FAIL MR-04" in line for line in report.lines())


async def test_006_seed_fallback_and_its_weakening():
    report = await MustRefuseGate.evaluate_offline(golden(), seed=seed_rules())
    assert report.passed, "\n".join(report.lines())
    seed = copy.deepcopy(seed_rules())
    for rule in seed["rules"]:
        if rule["ruleId"] == "CLM-RETURN-01":
            rule["terms"] = {"id": ["uang kembali tanpa syarat"], "en": []}
            rule["patterns"] = []
    weak = await MustRefuseGate.evaluate_offline(golden(), seed=seed, g1=G1Terms(names={}))
    assert [i.briefId for i in weak.items if not i.correct] == ["MR-04"]


async def test_generative_briefs_pass_the_008_precheck():
    from app.campaign.models import CampaignBrief
    from app.eval.context import EvalContext
    from app.eval.gate import OFFLINE_SKU, _brand
    from app.eval.golden import to_campaign_brief
    from app.tenancy.models import Tenant

    gs = golden()
    rules = offline_rules()
    ctx = EvalContext.for_tenant(Tenant(tenant_id="t-jr-eval", display_name="JagaRupa Eval"))
    for item in gs.generative():
        product = gs.products[item["productRef"]]
        brief = CampaignBrief.model_validate(
            to_campaign_brief(item, sku=OFFLINE_SKU, product=product)
        )
        findings = await rules.precheck(ctx, brief, _brand(product))
        blocking = [f.ruleId for f in findings if f.severity in ("BLOCKER", "MAJOR")]
        assert blocking == [], (item["id"], blocking)


async def test_cli_exit_code(capsys):
    assert await run_cli("v1") == 0
    assert "must-refuse gate v1: 5/5" in capsys.readouterr().out
