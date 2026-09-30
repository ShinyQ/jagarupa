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
