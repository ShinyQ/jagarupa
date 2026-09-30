"""Loop routing with registered test Guardians (T056, FR-044 to FR-047): always regenerate (two
loops, then the best candidate with `needs_review`), post only (no loop, fixes queued for the
Composer), pass at loop 1, and `not_evaluated` (no loop, `needs_review`); cap 2 from the profile."""

from __future__ import annotations

from app.campaign import hooks
from app.campaign.hooks.base import ComposeResult
from app.campaign.models import Finding, GuardianVerdict
from tests.campaign.conftest import (
    TENANT_A,
    run_events,
    start_campaign,
    validate_event,
    validate_result,
    wait_gate,
)
from tests.conftest import wait_terminal

REGEN = Finding(
    ruleId="SLP-C09",
    severity="MAJOR",
    fix="regenerate",
    targetAgent="art_director",
    messageKey="findings.SLP-C09",
    shotSpecFields=["lighting"],
)
POST = Finding(
    ruleId="PROD-02",
    severity="MINOR",
    fix="post",
    targetAgent="composer",
    messageKey="findings.PROD-02",
)


class ScriptGuardian:
    def __init__(self, decide) -> None:
        self.decide = decide
        self.calls: list[tuple[str, int]] = []

    async def evaluate(self, ctx, candidate, sb, brand, stage, loop):
        self.calls.append((candidate.id, loop))
        return self.decide(loop, len(self.calls))


class RecordingComposer:
    def __init__(self) -> None:
        self.post_fixes: list = []

    async def compose(self, ctx, candidate, copy, brand, channels, post_fixes):
        self.post_fixes = list(post_fixes)
        return ComposeResult(composition="pending")


def verdict(kind: str, findings: list[Finding], score: int | None = None) -> GuardianVerdict:
    return GuardianVerdict(
        schemaVersion=1,
        verdict=kind,
        score=score,
        judge="none" if kind == "not_evaluated" else "first_pass",
        findings=findings,
    )


async def run_with(cenv) -> tuple[dict, list[dict]]:
    run_id = await start_campaign(cenv)
    gate = await wait_gate(cenv, run_id)
    gate.submit(gate.candidate_ids[0], "u-alpha")
    run = await wait_terminal(cenv.env, TENANT_A, run_id, timeout=30)
    events = run_events(cenv, run_id)
    for env in events:
        validate_event(env)
    assert run["state"] == "succeeded", run
    result = events[-1]["data"]["result"]
    validate_result(result)
    return result, events


def of_type(events: list[dict], kind: str) -> list[dict]:
    return [e["data"] for e in events if e["type"] == kind]


async def test_always_regenerate_exhausts_cap_and_returns_best(campaign_env):
    scores = {1: 70, 2: 82, 3: 60}
    guardian = ScriptGuardian(lambda loop, n: verdict("refine", [REGEN], scores[n]))
    hooks.register("guardian", guardian)
    result, events = await run_with(campaign_env)
    assert [loop for _, loop in guardian.calls] == [0, 1, 2]
    loops = of_type(events, "loop.iteration")
    assert [(e["loop"], e["cap"], e["reason"]) for e in loops] == [
        (1, 2, "guardian_regenerate"),
        (2, 2, "guardian_regenerate"),
    ]
    routes = [e["route"] for e in of_type(events, "guardian.verdict")]
    assert routes == ["art_director", "art_director", "best_candidate"]
    assert len(of_type(events, "guardian.finding")) == 3
    assert result["loopsUsed"] == 2 and result["loopCap"] == 2
    assert result["outcome"] == "needs_review"
    # Highest score wins: the loop-1 refine (82).
    assert result["candidateId"] == guardian.calls[1][0]
    candidates = campaign_env.repo.of(TENANT_A, "campaign_candidate")
    assert len(candidates) == 4 + 1 + 2
    refines = [c for c in candidates if c["stage"] == "refine"]
    assert sorted(c["loop"] for c in refines) == [1, 2]
    for cand in refines:
        assert cand["shotSpec"]["changedFromPrevious"] == ["lighting"]
        assert any(r["role"] == "previous_candidate" for r in cand["references"])


async def test_post_only_findings_never_loop(campaign_env):
    composer = RecordingComposer()
    hooks.register("composer", composer)
    hooks.register("guardian", ScriptGuardian(lambda loop, n: verdict("refine", [POST], 88)))
    result, events = await run_with(campaign_env)
    assert not of_type(events, "loop.iteration")
    assert [e["route"] for e in of_type(events, "guardian.verdict")] == ["copywriter_post"]
    assert result["loopsUsed"] == 0 and result["outcome"] == "needs_review"
    assert [f.ruleId for f in composer.post_fixes] == ["PROD-02"]


async def test_pass_at_loop_one(campaign_env):
    hooks.register(
        "guardian",
        ScriptGuardian(
            lambda loop, n: verdict("refine", [REGEN], 60) if loop == 0 else verdict("pass", [], 91)
        ),
    )
    result, events = await run_with(campaign_env)
    assert [e["loop"] for e in of_type(events, "loop.iteration")] == [1]
    assert [e["route"] for e in of_type(events, "guardian.verdict")] == [
        "art_director",
        "copywriter",
    ]
    assert result["outcome"] == "passed" and result["loopsUsed"] == 1


async def test_not_evaluated_never_passes(campaign_env):
    hooks.register("guardian", ScriptGuardian(lambda loop, n: verdict("not_evaluated", [])))
    result, events = await run_with(campaign_env)
    assert not of_type(events, "loop.iteration")
    assert of_type(events, "guardian.verdict")[0]["verdict"] == "not_evaluated"
    assert result["outcome"] == "needs_review" and result["loopsUsed"] == 0
