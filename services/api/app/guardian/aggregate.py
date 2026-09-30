"""Verdict aggregation (T015, T039, data-model section 9, FR-032 to FR-040, FR-047, FR-048).

Pure function of one evaluation's evidence: criterion scores (finding-derived and vision),
brand and slop scores over renormalized weights, hard gate results from the gate catalog,
Content Safety mapping, exactly one verdict value, the gated score and the suggested route.
No thresholds live here: pass marks come from the rubric and the Slop definition, check
thresholds were already applied by the checks.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

from app.campaign.models import CriterionScore, Finding, GateResult, SlopInfo
from app.guardian.applicability import (
    CriteriaMap,
    CriterionDef,
    brand_criteria,
    conditions_met,
    load_criteria_map,
    renormalize,
    slop_criteria,
)
from app.guardian.models import GateCatalog, SlopDefinition

Verdict = Literal["pass", "refine", "fail"]
ROUTE_RANK = {"post": 0, "rewrite": 1, "none": 2, "regenerate": 2}
SEVERITY_RANK = {"INFO": 0, "MINOR": 1, "MAJOR": 2, "BLOCKER": 3}
VISION_GATE_EVALUATORS = frozenset({"vision"})


@dataclass
class Evidence:
    """What the phases produced for one subject and stage."""

    stage: str
    present: set[str]
    findings: list[Finding] = field(default_factory=list)
    # check id -> pass | fail | skipped | unavailable
    check_status: dict[str, str] = field(default_factory=dict)
    # (rubric, criterionId) -> 0..5 from the deciding vision judgment
    vision_scores: dict[tuple[str, str], float] = field(default_factory=dict)
    vision_source: str | None = None  # "first_pass" | "final" | None
    rules_ran: bool = False
    channel_checks_ran: bool = False
    rules_rule_ids: set[str] = field(default_factory=set)
    loops_left: bool = True
    attempt: int = 1


@dataclass
class Aggregate:
    verdict: Verdict
    score: int
    raw_score: int | None
    slop: SlopInfo | None
    criteria: list[CriterionScore]
    gates: list[GateResult]
    findings: list[Finding]
    route: str
    needs_review: bool
    hard_gate_failures: list[str]


def worst_route(findings: list[Finding]) -> str | None:
    if not findings:
        return None
    return max((f.fix for f in findings), key=lambda r: ROUTE_RANK.get(r, 0))


def finding_score(findings: list[Finding], cmap: CriteriaMap) -> float:
    scores = cmap.severity_scores or {"none": 5, "INFO": 5, "MINOR": 3, "MAJOR": 2, "BLOCKER": 0}
    if not findings:
        return float(scores.get("none", 5))
    worst = max(findings, key=lambda f: SEVERITY_RANK.get(f.severity, 0))
    return float(scores.get(worst.severity, 5))


def _criterion_findings(crit: CriterionDef, ev: Evidence) -> list[Finding]:
    checks = set(crit.checks)
    out = [f for f in ev.findings if (f.checkId or f.ruleId) in checks or f.ruleId in checks]
    if crit.rules:
        out.extend(f for f in ev.findings if f.method == "text" and f.ruleId in ev.rules_rule_ids)
    return out


def score_criterion(
    crit: CriterionDef, ev: Evidence, cmap: CriteriaMap
) -> tuple[float | None, str | None]:
    """(score 0..5, source) or (None, None) when the criterion has no evidence at this stage."""
    evaluated = [c for c in crit.checks if ev.check_status.get(c) in ("pass", "fail")]
    findings = _criterion_findings(crit, ev)
    has_findings_input = bool(evaluated) or bool(findings) or (crit.rules and ev.rules_ran)
    finding_based = finding_score(findings, cmap) if has_findings_input else None
    vision = ev.vision_scores.get((crit.rubric, crit.criterion_id)) if crit.vision else None
    if finding_based is None and vision is None:
        return None, None
    if vision is None:
        return finding_based, "code"
    if finding_based is None:
        return float(vision), ev.vision_source or "first_pass"
    return min(finding_based, float(vision)), "mixed"


def weighted(
    crits: list[CriterionDef], ev: Evidence, cmap: CriteriaMap, min_ratio: float
) -> tuple[int | None, list[CriterionScore], bool]:
    """(score 0..100 or None, rows, every applicable criterion at its minimum)."""
    scored: dict[str, tuple[float, str]] = {}
    for crit in crits:
        value, source = score_criterion(crit, ev, cmap)
        if value is not None and source is not None:
            scored[crit.criterion_id] = (value, source)
    weights = renormalize({c.criterion_id: c.weight for c in crits if c.criterion_id in scored})
    rows: list[CriterionScore] = []
    total = 0.0
    all_min = True
    for crit in crits:
        if crit.criterion_id not in scored or crit.criterion_id not in weights:
            rows.append(
                CriterionScore(criterionId=crit.criterion_id, rubric=crit.rubric, applicable=False)
            )
            continue
        value, source = scored[crit.criterion_id]
        points = weights[crit.criterion_id] * value / 5.0
        total += points
        met = value / 5.0 >= min_ratio
        all_min = all_min and met
        rows.append(
            CriterionScore(
                criterionId=crit.criterion_id,
                rubric=crit.rubric,
                applicable=True,
                score=round(value, 2),
                weight=crit.weight,
                weightedPoints=round(points, 2),
                minMet=met,
                source=source,
            )
        )
    if not weights:
        return None, rows, True
    return int(round(total)), rows, all_min


def slop_band(score: int, defn: SlopDefinition) -> str:
    low = defn.scoring.refine_band[0]
    if score >= defn.scoring.pass_threshold:
        return "pass"
    return "refine" if score >= low else "fail"


def _gate_ids(rubric: dict[str, Any], defn: SlopDefinition) -> list[tuple[str, str | None]]:
    """Union of rubric hard gates, Slop gates and REG-SAFE-01 as (id, rubric method)."""
    seen: dict[str, str | None] = {}
    for gate in rubric.get("hard_gates") or []:
        if gate.get("id"):
            seen.setdefault(str(gate["id"]), gate.get("method"))
    for gate in defn.hard_gates:
        seen.setdefault(gate.id, gate.method)
    seen.setdefault("REG-SAFE-01", "code")
    return list(seen.items())


def evaluate_gates(
    rubric: dict[str, Any], defn: SlopDefinition, catalog: GateCatalog, ev: Evidence
) -> list[GateResult]:
    slop_gates = {g.id: g for g in defn.hard_gates}
    results: list[GateResult] = []
    for gate_id, method in _gate_ids(rubric, defn):
        spec = catalog.gate(gate_id)
        slop_gate = slop_gates.get(gate_id)
        if spec is None:
            evaluator = "vision" if method and "vision" in method else None
            stages = ["in_loop", "final"]
            checks = [gate_id] if evaluator else []
            conditions: list[str] = []
            fix = slop_gate.fix if slop_gate else None
            owner = None
        else:
            evaluator = spec.evaluator
            stages = list(spec.stages)
            checks = list(spec.checks or (slop_gate.checks if slop_gate else []))
            conditions = list(spec.conditions or [])
            fix = spec.fix or (slop_gate.fix if slop_gate else None)
            owner = spec.owner
        base: dict[str, Any] = {"gateId": gate_id, "fix": fix}
        if evaluator:
            base["evaluator"] = evaluator
        if checks:
            base["checkIds"] = checks[:10]
        if owner:
            base["owner"] = owner
        if ev.stage not in stages or not conditions_met(conditions, ev.present):
            results.append(GateResult(result="not_applicable", **base))
            continue
        if evaluator == "delegated":
            results.append(GateResult(result="delegated", **base))
            continue
        deciding = [
            f
            for f in ev.findings
            if ((f.checkId or f.ruleId) in checks or f.ruleId == gate_id) and not f.needsReview
        ]
        if evaluator == "code":
            statuses = [ev.check_status.get(c) for c in checks]
            if "fail" in statuses or deciding:
                base["fix"] = worst_route(deciding) or fix
                results.append(GateResult(result="fail", **base))
            elif statuses and all(s == "pass" for s in statuses):
                results.append(GateResult(result="pass", **base))
            elif statuses and all(s == "skipped" for s in statuses):
                results.append(GateResult(result="not_applicable", **base))
            else:
                results.append(GateResult(result="not_evaluated", **base))
            continue
        if evaluator == "vision":
            if deciding:
                base["fix"] = worst_route(deciding) or fix
                results.append(GateResult(result="fail", **base))
            elif ev.vision_source is not None:
                results.append(GateResult(result="pass", **base))
            else:
                results.append(GateResult(result="not_evaluated", **base))
            continue
        if evaluator == "rules_hook":
            ran = ev.channel_checks_ran if gate_id.startswith("CH-") else ev.rules_ran
            hit = [f for f in ev.findings if f.ruleId == gate_id]
            if hit:
                base["fix"] = worst_route(hit) or fix
                results.append(GateResult(result="fail", **base))
            elif ran:
                results.append(GateResult(result="pass", **base))
            else:
                results.append(GateResult(result="not_evaluated", **base))
            continue
        results.append(GateResult(result="not_evaluated", **base))
    return results


def gate_not_evaluated_findings(gates: list[GateResult]) -> list[Finding]:
    return [
        Finding(
            ruleId="GRD-GATE-01",
            checkId="GRD-GATE-01",
            severity="INFO",
            fix="none",
            targetAgent="none",
            messageKey="guardian.rules.GRD-GATE-01.seller",
            params={"gate": g.gateId},
            gate="brand",
            method="code",
            needsReview=True,
        )
        for g in gates
        if g.result == "not_evaluated"
    ]


def suggest_route(
    stage: str, verdict: str, findings: list[Finding], loops_left: bool, attempt: int
) -> str:
    regenerate = any(f.fix == "regenerate" for f in findings)
    post = any(f.fix == "post" for f in findings)
    if stage == "final":
        blocker_none = any(f.severity == "BLOCKER" and f.fix == "none" for f in findings)
        if post and not regenerate and not blocker_none and attempt == 1:
            return "composer_recompose"
        return "finish"
    if verdict != "pass" and regenerate:
        return "art_director" if loops_left else "best_candidate"
    if post:
        return "copywriter_post"
    return "copywriter"


def aggregate(
    ev: Evidence,
    defn: SlopDefinition,
    rubric: dict[str, Any],
    catalog: GateCatalog,
    cmap: CriteriaMap | None = None,
) -> Aggregate:
    cmap = cmap or load_criteria_map()
    scoring = rubric.get("scoring") or {}
    brand_pass = int(scoring.get("pass_threshold") or 75)
    brand_min = float(scoring.get("min_criterion_ratio") or 0.6)
    brand_raw, brand_rows, brand_min_ok = weighted(
        brand_criteria(rubric, catalog, ev.stage, cmap), ev, cmap, brand_min
    )
    slop_score, slop_rows, slop_min_ok = weighted(
        slop_criteria(defn, ev.stage), ev, cmap, defn.scoring.min_criterion_ratio
    )
    gates = evaluate_gates(rubric, defn, catalog, ev)
    findings = list(ev.findings)
    known = {(f.ruleId, (f.params or {}).get("gate")) for f in findings}
    findings.extend(
        f
        for f in gate_not_evaluated_findings(gates)
        if (f.ruleId, (f.params or {}).get("gate")) not in known
    )
    needs_review = any(f.needsReview for f in findings)
    blocking_gate = [g for g in gates if g.result == "fail" and g.fix != "post"]
    failed_gates = [g.gateId for g in gates if g.result == "fail"]
    open_blocker_hard = any(
        f.severity == "BLOCKER" and f.fix in ("regenerate", "none") for f in findings
    )
    open_blocker = any(f.severity == "BLOCKER" for f in findings)
    slop_fail = slop_score is not None and slop_score < defn.scoring.refine_band[0]
    if blocking_gate or open_blocker_hard or slop_fail:
        verdict: Verdict = "fail"
    elif (
        not any(g.result in ("fail", "not_evaluated") for g in gates)
        and not open_blocker
        and (brand_raw is None or (brand_raw >= brand_pass and brand_min_ok))
        and (slop_score is None or (slop_score >= defn.scoring.pass_threshold and slop_min_ok))
        and not needs_review
    ):
        verdict = "pass"
    else:
        verdict = "refine"
    if blocking_gate:
        score = 0
    elif brand_raw is not None:
        score = brand_raw
    else:
        score = slop_score or 0
    slop = (
        SlopInfo(score=slop_score, band=slop_band(slop_score, defn), definitionVersion=defn.version)
        if slop_score is not None
        else None
    )
    route = suggest_route(ev.stage, verdict, findings, ev.loops_left, ev.attempt)
    return Aggregate(
        verdict=verdict,
        score=max(0, min(100, score)),
        raw_score=brand_raw,
        slop=slop,
        criteria=[*brand_rows, *slop_rows],
        gates=gates,
        findings=findings,
        route=route,
        needs_review=needs_review,
        hard_gate_failures=failed_gates,
    )
