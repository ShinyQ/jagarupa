"""Workflow edges (T017, FR-013, FR-014): the loop edges out of the Guardian are mutually
exclusive over verdict, fix routes, loop and cap; the graph has the 13 nodes, a new instance per
run, and the runaway guard ends a looping graph with one coded failure."""

from __future__ import annotations

import itertools

import pytest

from app.campaign import workflow
from app.campaign.executors import guardian as guardian_node
from app.campaign.executors.state import Verdict, finished, needs_refine
from app.campaign.models import Finding, GuardianVerdict
from tests.campaign.conftest import TENANT_A, run_events, start_campaign, wait_gate
from tests.conftest import wait_terminal

FIXES = ("post", "regenerate", "rewrite", "none")
VERDICTS = ("pass", "refine", "fail", "not_evaluated")


def routed(kind: str, fixes: tuple[str, ...], loop: int, cap: int) -> Verdict:
    findings = [
        Finding(
            ruleId="SLP-C09",
            severity="MAJOR",
            fix=fix,
            targetAgent="art_director",
            messageKey="findings.SLP-C09",
        )
        for fix in fixes
    ]
    verdict = GuardianVerdict(schemaVersion=1, verdict=kind, judge="first_pass", findings=findings)
    regenerate = verdict.verdict in ("refine", "fail") and any(
        f.fix == "regenerate" for f in verdict.findings
    )
    return Verdict(candidate_id=None, loop=loop, cap=cap, regenerate=regenerate)


@pytest.mark.parametrize("cap", [1, 2])
def test_exactly_one_loop_edge_is_true(cap):
    combos = list(
        itertools.chain.from_iterable(itertools.combinations(FIXES, r) for r in range(0, 3))
    )
    for kind, fixes, loop in itertools.product(VERDICTS, combos, range(0, cap + 1)):
        msg = routed(kind, fixes, loop, cap)
        assert needs_refine(msg) != finished(msg), (kind, fixes, loop, cap)
        expect_loop = kind in ("refine", "fail") and "regenerate" in fixes and loop < cap
        assert needs_refine(msg) is expect_loop, (kind, fixes, loop, cap)


def test_routes_named_for_the_timeline():
    def route(kind, fixes, loop, cap=2):
        msg = routed(kind, fixes, loop, cap)
        verdict = GuardianVerdict(
            schemaVersion=1,
            verdict=kind,
            judge="first_pass",
            findings=[
                Finding(
                    ruleId="SLP-C09",
                    severity="MAJOR",
                    fix=f,
                    targetAgent="none",
                    messageKey="findings.SLP-C09",
                )
                for f in fixes
            ],
        )
        return guardian_node.route_for(verdict, msg)

    assert route("pass", (), 0) == "copywriter"
    assert route("refine", ("regenerate",), 0) == "art_director"
    assert route("refine", ("regenerate",), 2) == "best_candidate"
    assert route("fail", ("post",), 0) == "copywriter_post"
    assert route("not_evaluated", (), 0) == "copywriter"


def test_graph_shape():
    assert len(workflow.NODES) == 13
    assert workflow.MAX_ITERATIONS == 40


async def test_new_instance_per_run(campaign_env, monkeypatch):
    built: list[object] = []
    real = workflow.build_workflow

    def spy(state, executors=None):
        wf = real(state, executors)
        built.append(wf)
        return wf

    monkeypatch.setattr(workflow, "build_workflow", spy)
    for _ in range(2):
        run_id = await start_campaign(campaign_env, channels=["gofood_menu"])
        await wait_terminal(campaign_env.env, TENANT_A, run_id, timeout=30)
    assert len(built) == 2 and built[0] is not built[1]


async def test_runaway_guard_fails_the_run(campaign_env, monkeypatch):
    """A Guardian that keeps asking to regenerate without the loop advancing never converges:
    `max_iterations` stops the graph and the run fails with one code."""

    async def stuck(state, wctx, msg):
        return Verdict(candidate_id=msg.candidate_id, loop=0, cap=99, regenerate=True)

    monkeypatch.setattr(guardian_node, "evaluate", stuck)
    run_id = await start_campaign(campaign_env)
    gate = await wait_gate(campaign_env, run_id)
    gate.submit(gate.candidate_ids[0], "u-alpha")
    run = await wait_terminal(campaign_env.env, TENANT_A, run_id, timeout=60)
    assert run["state"] == "failed"
    assert run["outcome"]["code"] == "INTERNAL_ERROR"
    terminal = run_events(campaign_env, run_id)[-1]
    assert terminal["type"] == "run.failed"


def post_verdict(kind: str, *fixes: str, severity: str = "MAJOR") -> GuardianVerdict:
    return GuardianVerdict(
        schemaVersion=1,
        verdict=kind,
        judge="first_pass",
        score=70,
        findings=[
            Finding(
                ruleId="SLP-C02",
                severity=severity,
                fix=fix,
                targetAgent="composer",
                messageKey="guardian.rules.SLP-C02.seller",
            )
            for fix in fixes
        ],
    )


def test_final_route_truth_table():
    """007 (FR-046): one re-compose only for open post findings without regenerate or a BLOCKER
    routed none; never a second time."""
    from app.campaign.executors.final_gate import final_route

    assert final_route(post_verdict("refine", "post"), 0) == "composer_recompose"
    assert final_route(post_verdict("refine", "post"), 1) == "finish"
    assert final_route(post_verdict("pass", "post"), 0) == "finish"
    assert final_route(post_verdict("fail", "post", "regenerate"), 0) == "finish"
    assert final_route(post_verdict("fail", "none", severity="BLOCKER"), 0) == "finish"
    assert final_route(post_verdict("refine", "rewrite"), 0) == "finish"


async def test_recompose_edge_runs_once_and_refine_post_can_pass(campaign_env):
    """In-loop `refine` with post findings only ends the loop without consuming one (FR-037);
    the final gate asks for one re-compose, then passes: the outcome is `passed`."""
    from app.campaign import hooks
    from app.campaign.hooks.base import ComposeResult

    calls = {"compose": 0, "final": 0, "post_fixes": []}

    class Guardian:
        async def evaluate(self, ctx, candidate, brief, brand, stage, loop):
            return post_verdict("refine", "post")

    class Composer:
        async def compose(self, ctx, candidate, copy, brand, channels, post_fixes):
            calls["compose"] += 1
            calls["post_fixes"].append([f.ruleId for f in post_fixes])
            return ComposeResult(composition="done", asset_ids=["a-01JAGARUPAASSET00001"])

    class Final:
        async def evaluate(self, ctx, composed, brand):
            calls["final"] += 1
            if calls["final"] == 1:
                return post_verdict("refine", "post")
            return GuardianVerdict(schemaVersion=1, verdict="pass", judge="final", findings=[])

    hooks.register("guardian", Guardian())
    hooks.register("composer", Composer())
    hooks.register("final_gate", Final())
    run_id = await start_campaign(campaign_env)
    gate = await wait_gate(campaign_env, run_id)
    gate.submit(gate.candidate_ids[0], "u-alpha")
    run = await wait_terminal(campaign_env.env, TENANT_A, run_id, timeout=60)
    assert run["state"] == "succeeded", run
    assert calls["compose"] == 2 and calls["final"] == 2
    assert calls["post_fixes"][1] == ["SLP-C02"]
    events = run_events(campaign_env, run_id)
    routes = [
        e["data"].get("route")
        for e in events
        if e["type"] == "guardian.verdict" and e["data"]["stage"] == "final"
    ]
    assert routes == ["composer_recompose", "finish"]
    assert "loop.iteration" not in [e["type"] for e in events]
    result = events[-1]["data"]["result"]
    assert result["outcome"] == "passed" and result["loopsUsed"] == 0


def test_post_only_ignores_review_and_unevaluated_gates():
    from app.campaign.executors.guardian import post_only
    from app.campaign.models import GateResult

    assert post_only(post_verdict("refine", "post", "rewrite"))
    assert not post_only(post_verdict("refine", "none"))
    review = post_verdict("refine", "post")
    review.findings[0].needsReview = True
    assert not post_only(review)
    gated = post_verdict("refine", "post")
    gated.hardGates = [GateResult(gateId="SLP-G03", result="not_evaluated")]
    assert not post_only(gated)
