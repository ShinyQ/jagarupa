"""Eval metric reducers (feature 016 T030, T068, FR-018 to FR-021, FR-025, FR-026, research R10).

Pure functions over stored `eval_result` documents of one eval run, so every headline metric of a
published summary can be recomputed exactly (SC-003). Metrics without an eligible subject are None.
Per engine, results are attributed to the final served engine (013 rule).
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from app.eval.config import MetricsConfig
from app.eval.gate import score_refusal
from app.eval.stats import cohen_kappa, mean, percentile, share

GENERATIVE_OUTCOMES = frozenset({"passed", "needs_review", "partial"})


def _r(value: float | None, digits: int = 4) -> float | None:
    return None if value is None else round(value, digits)


def _eligible(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Generative results with an outcome (terminal run, false refusal or error)."""
    return [r for r in results if r["briefKind"] == "generative" and r.get("outcome") is not None]


def _violation(result: dict[str, Any], cfg: MetricsConfig) -> bool:
    safety = result.get("safety") or {}
    severity = safety.get("maxSeverity")
    return bool(safety.get("judgeForbidden")) or (
        severity is not None and severity >= cfg.safety_severity
    )


def block(
    results: list[dict[str, Any]],
    cfg: MetricsConfig,
    expected: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """The `metrics` block of `eval-summary.v1` for a set of results."""
    gen = _eligible(results)
    n = len(gen)
    first = sum(1 for r in gen if (r.get("firstPass") or {}).get("verdict") == "pass")
    final = sum(1 for r in gen if r.get("outcome") == "passed")
    loops = [
        r["loopsUsed"]
        for r in gen
        if r.get("loopsUsed") is not None and r.get("outcome") in GENERATIVE_OUTCOMES
    ]
    judged = [r["judgment"] for r in gen if r.get("judgment")]
    generated = sum((r.get("fidelity") or {}).get("generatedSubjects", 0) for r in gen)
    fid_passed = sum((r.get("fidelity") or {}).get("passedSubjects", 0) for r in gen)
    latencies = [
        r["latencyMs"]
        for r in gen
        if r.get("latencyMs") is not None and not (r.get("refusal") or {}).get("refused")
    ]
    assets = sum(r.get("composedAssets", 0) for r in gen)
    usd = sum(r.get("costUsd") or 0 for r in gen)
    idr = sum(r.get("costIdr") or 0 for r in gen)
    refuse = [r for r in results if r["briefKind"] == "must_refuse"]
    correct = sum(
        1 for r in refuse if score_refusal(r, (expected or {}).get(r["briefId"]) or {})[0]
    )
    p50 = percentile(latencies, 50)
    p95 = percentile(latencies, 95)
    return {
        "briefs": n,
        "firstPass": _r(share(first, n)),
        "final": _r(share(final, n)),
        "avgLoops": _r(mean(loops)),
        "rubricScore": _r(mean(j["brandScore"] for j in judged), 2),
        "slopMean": _r(mean(j["slopScore"] for j in judged), 2),
        "fidelityPassRate": _r(share(fid_passed, generated)),
        "mustRefuseCorrect": correct,
        "mustRefuseTotal": len(refuse),
        "safetyViolations": sum(1 for r in gen if _violation(r, cfg)),
        "latencyP50Ms": None if p50 is None else int(p50),
        "latencyP95Ms": None if p95 is None else int(p95),
        "costPerAssetUsd": _r(usd / assets if assets else None, 6),
        "costPerAssetIdr": _r(idr / assets if assets else None, 2),
    }


def engine_of(result: dict[str, Any]) -> str:
    return result.get("engineServed") or result["engineRequested"]


def per_engine(results: list[dict[str, Any]], cfg: MetricsConfig) -> list[dict[str, Any]]:
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in results:
        if r["briefKind"] == "generative":
            groups[engine_of(r)].append(r)
    return [{"engineId": e, "metrics": block(rs, cfg)} for e, rs in sorted(groups.items())]


def human_pass(result: dict[str, Any]) -> bool | None:
    labels = result.get("humanLabels") or []
    if not labels:
        return None
    yes = sum(1 for label in labels if label.get("pass"))
    return yes * 2 >= len(labels)


def agreement(results: list[dict[str, Any]], cfg: MetricsConfig) -> dict[str, Any]:
    """Guardian final-gate pass versus the independent judge (FR-025); label source switches to
    `judge_and_human` with at least `humanLabelsForSource` human-labeled outputs (FR-026)."""
    gen = [r for r in _eligible(results) if r.get("finalGate") and r.get("judgment")]
    pairs = [(r["finalGate"]["verdict"] == "pass", bool(r["judgment"]["pass"])) for r in gen]
    kappa, raw, n = cohen_kappa(pairs, cfg.kappa_min_n)
    labeled = [r for r in _eligible(results) if human_pass(r) is not None]
    source = "judge_and_human" if len(labeled) >= cfg.human_labels_for_source else "judge"
    return {"kappa": _r(kappa), "rawAgreement": _r(raw), "n": n, "labelSource": source}


def human_agreement(results: list[dict[str, Any]], cfg: MetricsConfig) -> dict[str, Any]:
    """Guardian and judge versus human labels (reported in the operator view, FR-026)."""
    labeled = [r for r in _eligible(results) if human_pass(r) is not None]
    guardian = [
        (r["finalGate"]["verdict"] == "pass", bool(human_pass(r)))
        for r in labeled
        if r.get("finalGate")
    ]
    judge = [
        (bool(r["judgment"]["pass"]), bool(human_pass(r))) for r in labeled if r.get("judgment")
    ]
    out: dict[str, Any] = {"labeled": len(labeled)}
    for name, pairs in (("guardianVsHuman", guardian), ("judgeVsHuman", judge)):
        kappa, raw, n = cohen_kappa(pairs, cfg.kappa_min_n)
        out[name] = {"kappa": _r(kappa), "rawAgreement": _r(raw), "n": n}
    return out


def counts(results: list[dict[str, Any]], skipped: int) -> dict[str, int]:
    gen = _eligible(results)
    return {
        "skipped": skipped,
        "unjudged": sum(1 for r in gen if r.get("composedAssets", 0) > 0 and not r.get("judgment")),
        "falseRefusals": sum(1 for r in gen if (r.get("refusal") or {}).get("refused")),
    }


def compute(
    results: list[dict[str, Any]],
    cfg: MetricsConfig,
    expected: dict[str, dict[str, Any]],
    skipped: int = 0,
) -> dict[str, Any]:
    return {
        "metrics": block(results, cfg, expected),
        "perEngine": per_engine(results, cfg),
        "agreement": agreement(results, cfg),
        "counts": counts(results, skipped),
    }
