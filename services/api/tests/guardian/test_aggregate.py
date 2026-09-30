"""T015 (FR-032 to FR-040, FR-047, FR-048): aggregation truth table. Exactly one verdict per case;
a post-fixable gate failure is never `fail`; `needsReview` is never `pass`; a `not_evaluated`
gate is never `pass`; slop below 60 is always `fail`; the score is 0 when a non-post gate fails."""

from __future__ import annotations

import itertools

import pytest

from app.campaign.models import Finding
from app.guardian.aggregate import Evidence, aggregate
from app.guardian.definition import load_definition, load_gates

RUBRIC = {
    "scoring": {"pass_threshold": 75, "min_criterion_ratio": 0.6},
    "hard_gates": [
        {"id": "PROD-01", "method": "code+vision"},
        {"id": "PROD-02", "method": "vision"},
        {"id": "REG-SAFE-01", "method": "code"},
        {"id": "REG-AI-03", "method": "vision"},
        {"id": "CH-MAIN-01", "method": "code"},
    ],
    "criteria": [
        {"id": "product_fidelity", "weight": 25, "method": ["code", "vision"]},
        {"id": "color_palette", "weight": 10, "method": ["code"]},
        {"id": "imagery_style", "weight": 20, "method": ["vision"]},
        {"id": "composition_channel_fit", "weight": 15, "method": ["code", "vision"]},
    ],
}
ALL_GOOD = {
    ("slop", c): 5
    for c in (
        "texture_realism",
        "light_and_physics",
        "composition_and_variety",
        "local_authenticity",
        "product_and_artifacts",
    )
} | {("brand", c): 5 for c in ("product_fidelity", "imagery_style", "composition_channel_fit")}
PASSING_CHECKS = {
    c: "pass"
    for c in (
        "SLP-C01",
        "SLP-C02",
        "SLP-C03",
        "SLP-C05",
        "SLP-C07",
        "SLP-C08",
        "SLP-C09",
        "SLP-C10",
        "SLP-C11",
        "SLP-C12",
        "BRD-PAL-01",
        "BRD-PAL-02",
        "REG-SAFE-01",
    )
}


def f(rule, severity="MAJOR", fix="regenerate", needs=None, check=None) -> Finding:
    return Finding(
        ruleId=rule,
        checkId=check or rule,
        severity=severity,
        fix=fix,
        targetAgent="art_director" if fix == "regenerate" else "composer",
        messageKey=f"guardian.rules.{rule}.seller",
        needsReview=needs,
    )


def evidence(findings=(), scores=None, status=None, vision=True, stage="in_loop") -> Evidence:
    return Evidence(
        stage=stage,
        present={"product_present", "generative_channel"},
        findings=list(findings),
        check_status={**PASSING_CHECKS, **(status or {})},
        vision_scores=dict(ALL_GOOD if scores is None else scores),
        vision_source="first_pass" if vision else None,
        rules_ran=True,
    )


def run(ev: Evidence):
    return aggregate(ev, load_definition(), RUBRIC, load_gates())


def test_clean_evaluation_passes():
    agg = run(evidence())
    assert agg.verdict == "pass"
    assert agg.slop is not None and agg.slop.score == 100 and agg.slop.band == "pass"
    assert agg.raw_score == 100 and agg.score == 100
    assert agg.route == "copywriter"


def test_post_fixable_gate_failure_is_refine_not_fail():
    agg = run(evidence([f("SLP-C09", "BLOCKER", "post")], status={"SLP-C09": "fail"}))
    assert agg.verdict == "refine"
    assert "SLP-G02" in agg.hard_gate_failures and "PROD-01" in agg.hard_gate_failures
    assert agg.score > 0
    assert agg.route == "copywriter_post"


def test_regenerate_gate_failure_fails_with_zero_score():
    agg = run(evidence([f("SLP-C07", "BLOCKER", "regenerate")], status={"SLP-C07": "fail"}))
    assert agg.verdict == "fail" and agg.score == 0
    assert {"SLP-G01", "REG-AI-03"} <= set(agg.hard_gate_failures) or "SLP-G01" in (
        agg.hard_gate_failures
    )
    assert agg.route == "art_director"


def test_needs_review_never_passes():
    agg = run(evidence([f("REG-SAFE-01", "MAJOR", "none", needs=True)]))
    assert agg.verdict == "refine"


def test_not_evaluated_gate_never_passes():
    agg = run(evidence(vision=False, scores={}))
    gates = {g.gateId: g.result for g in agg.gates}
    assert gates["PROD-02"] == "not_evaluated"
    assert agg.verdict != "pass"
    assert any(x.ruleId == "GRD-GATE-01" for x in agg.findings)


def test_slop_below_60_fails():
    low = {k: (1 if k[0] == "slop" else 5) for k in ALL_GOOD}
    agg = run(evidence(scores=low))
    assert agg.slop is not None and agg.slop.score < 60
    assert agg.verdict == "fail" and agg.slop.band == "fail"


def test_delegated_and_stage_gates():
    agg = run(evidence())
    gates = {g.gateId: g.result for g in agg.gates}
    assert gates["CH-MAIN-01"] == "not_applicable"  # final stage only
    assert gates["REG-SAFE-01"] == "pass"


SEVERITIES = ("BLOCKER", "MAJOR", "MINOR", "INFO")
FIXES = ("post", "regenerate", "rewrite", "none")


@pytest.mark.parametrize(
    ("severity", "fix", "needs"), list(itertools.product(SEVERITIES, FIXES, (None, True)))
)
def test_truth_table_invariants(severity, fix, needs):
    agg = run(evidence([f("SLP-V05", severity, fix, needs)]))
    assert agg.verdict in ("pass", "refine", "fail")
    if needs:
        assert agg.verdict != "pass"
    if severity == "BLOCKER":
        assert agg.verdict != "pass"
        if fix in ("regenerate", "none") and not needs:
            assert agg.verdict == "fail"
    if agg.verdict == "pass":
        assert not any(g.result in ("fail", "not_evaluated") for g in agg.gates)
    failed_non_post = [g for g in agg.gates if g.result == "fail" and g.fix != "post"]
    assert (agg.score == 0) == bool(failed_non_post)


def test_final_route_recompose_only_first_attempt():
    ev = evidence([f("GRD-LAY-02", "MAJOR", "post")], stage="final")
    ev.attempt = 1
    assert run(ev).route == "composer_recompose"
    ev.attempt = 2
    assert run(ev).route == "finish"
    ev = evidence(
        [f("GRD-LAY-02", "MAJOR", "post"), f("REG-SAFE-01", "BLOCKER", "none")], stage="final"
    )
    assert run(ev).route == "finish"
