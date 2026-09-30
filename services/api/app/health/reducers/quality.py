"""Quality reducer (T026, research R4, FR-014 to FR-016).

First pass: the loop 0, attempt 1 in-loop verdict on the run's first candidate is `pass`.
Final: every final-stage subject's latest attempt is `pass` (runs with verdicts but no final pass
count as not compliant). Loops: `run.campaign.loopsUsed`. Rubric and slop: final-stage `score` and
`slopScore`. Fidelity: final subjects on generated composed assets with no open finding on the
configured fidelity rule ids; non-generated subjects are excluded and counted.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.health.models import Fidelity, SeriesPoint, SlopBands
from app.health.reducers.percentiles import int_or_none, mean, nearest_rank, rate
from app.health.reducers.scope import (
    by_run,
    day,
    duration_ms,
    findings_of,
    inner,
    is_campaign,
    is_completed,
    latest_final,
    outcome_of,
    served_engine,
)


@dataclass
class RunQuality:
    run_id: str
    day: str | None
    engine: str | None
    completed: bool
    first_pass: bool | None = None
    final: bool | None = None
    loops: int | None = None
    rubric: list[float] = field(default_factory=list)
    slop: list[float] = field(default_factory=list)
    latency_ms: int | None = None
    queue_ms: int | None = None


@dataclass
class QualityResult:
    runs: dict[str, RunQuality]
    first_pass: float | None
    first_pass_n: int
    final: float | None
    final_n: int
    final_passed: int
    avg_loops: float | None
    loops_n: int
    rubric: float | None
    rubric_n: int
    slop: float | None
    slop_n: int
    bands: SlopBands
    fidelity: Fidelity
    campaign_runs: int


def _first_candidate_pass(verdicts: list[dict[str, Any]]) -> bool | None:
    first = [
        v
        for v in verdicts
        if v.get("stage") == "in_loop"
        and int(v.get("loop") or 0) == 0
        and int(v.get("attempt") or 1) == 1
    ]
    if not first:
        return None
    chosen = min(first, key=lambda v: (str(v.get("candidateId") or ""), str(v.get("createdAt"))))
    return outcome_of(chosen) == "pass"


def run_quality(
    runs: list[dict[str, Any]], verdicts: list[dict[str, Any]], platform_codes: frozenset[str]
) -> dict[str, RunQuality]:
    grouped = by_run(verdicts)
    out: dict[str, RunQuality] = {}
    for run in runs:
        if not is_campaign(run):
            continue
        run_id = str(run["id"])
        completed = is_completed(run, platform_codes)
        rq = RunQuality(run_id, day(run.get("createdAt")), served_engine(run), completed)
        mine = grouped.get(run_id, [])
        if completed:
            rq.first_pass = _first_candidate_pass(mine)
            finals = latest_final(mine)
            if mine:
                rq.final = bool(finals) and all(outcome_of(v) == "pass" for v in finals)
            campaign = run.get("campaign") or {}
            if isinstance(campaign, dict) and campaign.get("loopsUsed") is not None:
                rq.loops = int(campaign["loopsUsed"])
            for v in finals:
                body = inner(v)
                if body.get("score") is not None:
                    rq.rubric.append(float(body["score"]))
                if body.get("slopScore") is not None:
                    rq.slop.append(float(body["slopScore"]))
            rq.latency_ms = duration_ms(run.get("createdAt"), run.get("endedAt"))
            rq.queue_ms = duration_ms(run.get("createdAt"), run.get("startedAt"))
        out[run_id] = rq
    return out


def fidelity(
    finals: list[dict[str, Any]],
    composed: list[dict[str, Any]],
    rule_ids: frozenset[str],
) -> Fidelity:
    modes = {str(d.get("id")): d.get("generationMode") for d in composed}
    passed = total = excluded = 0
    for v in finals:
        mode = modes.get(str(v.get("subjectId")), "generate")
        if mode != "generate":
            excluded += 1
            continue
        total += 1
        failed = any(
            (f.get("ruleId") in rule_ids or f.get("checkId") in rule_ids)
            and (f.get("status") or "open") == "open"
            for f in findings_of(v)
        )
        passed += 0 if failed else 1
    return Fidelity(rate=rate(passed, total), n=total, excludedNonGenerated=excluded)


def quality(
    runs: list[dict[str, Any]],
    verdicts: list[dict[str, Any]],
    composed: list[dict[str, Any]],
    *,
    platform_codes: frozenset[str],
    fidelity_rule_ids: frozenset[str],
) -> QualityResult:
    per_run = run_quality(runs, verdicts, platform_codes)
    completed_ids = {k for k, rq in per_run.items() if rq.completed}
    fp = [rq.first_pass for rq in per_run.values() if rq.first_pass is not None]
    fin = [rq.final for rq in per_run.values() if rq.final is not None]
    loops = [rq.loops for rq in per_run.values() if rq.completed and rq.loops is not None]
    rubric = [s for rq in per_run.values() for s in rq.rubric]
    slop = [s for rq in per_run.values() for s in rq.slop]
    bands = SlopBands(
        below60=sum(1 for s in slop if s < 60),
        band60to74=sum(1 for s in slop if 60 <= s < 75),
        pass75=sum(1 for s in slop if s >= 75),
    )
    finals = [v for v in latest_final(verdicts) if str(v.get("runId")) in completed_ids]
    return QualityResult(
        runs=per_run,
        first_pass=rate(sum(fp), len(fp)),
        first_pass_n=len(fp),
        final=rate(sum(fin), len(fin)),
        final_n=len(fin),
        final_passed=sum(fin),
        avg_loops=mean(loops),
        loops_n=len(loops),
        rubric=mean(rubric),
        rubric_n=len(rubric),
        slop=mean(slop),
        slop_n=len(slop),
        bands=bands,
        fidelity=fidelity(finals, composed, fidelity_rule_ids),
        campaign_runs=len(per_run),
    )


def series(result: QualityResult, dates: list[str]) -> list[SeriesPoint]:
    """Daily points for every day of the window (days without runs have nulls)."""
    points = []
    for date in dates:
        day_runs = [rq for rq in result.runs.values() if rq.day == date]
        fp = [rq.first_pass for rq in day_runs if rq.first_pass is not None]
        fin = [rq.final for rq in day_runs if rq.final is not None]
        lat = [rq.latency_ms for rq in day_runs if rq.latency_ms is not None]
        points.append(
            SeriesPoint(
                date=date,
                runs=len(day_runs),
                firstPass=rate(sum(fp), len(fp)),
                final=rate(sum(fin), len(fin)),
                avgLoops=mean(rq.loops for rq in day_runs if rq.completed),
                rubric=mean(s for rq in day_runs for s in rq.rubric),
                slop=mean(s for rq in day_runs for s in rq.slop),
                p50Ms=int_or_none(nearest_rank(lat, 50)),
                p95Ms=int_or_none(nearest_rank(lat, 95)),
            )
        )
    return points
