"""016 T023: metric reducers on recorded eval results (FR-018 to FR-021, research R10)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.eval import metrics
from app.eval.config import metrics_config
from app.eval.golden import GoldenSetRepository

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "eval" / "results.v1.json"


@pytest.fixture
def computed() -> dict:
    results = json.loads(FIXTURE.read_text("utf-8"))["results"]
    golden = GoldenSetRepository().load("v1")
    expected = {b["id"]: b["expected"] for b in golden.briefs}
    return metrics.compute(results, metrics_config(), expected, skipped=2)


def test_overall_metrics(computed):
    m = computed["metrics"]
    assert m == {
        "briefs": 5,
        "firstPass": 0.4,
        "final": 0.6,
        "avgLoops": 0.75,
        "rubricScore": 78.0,
        "slopMean": 78.67,
        "fidelityPassRate": 0.8,
        "mustRefuseCorrect": 1,
        "mustRefuseTotal": 3,
        "safetyViolations": 1,
        "latencyP50Ms": 50000,
        "latencyP95Ms": 90000,
        "costPerAssetUsd": 0.22,
        "costPerAssetIdr": 3660.0,
    }


def test_per_engine_attribution_and_nulls(computed):
    engines = {e["engineId"]: e["metrics"] for e in computed["perEngine"]}
    assert set(engines) == {"gpt-image-2", "flux-2-pro"}
    gpt = engines["gpt-image-2"]
    assert (gpt["briefs"], gpt["firstPass"], gpt["final"], gpt["avgLoops"]) == (4, 0.25, 0.5, 1.0)
    flux = engines["flux-2-pro"]
    assert (flux["briefs"], flux["final"], flux["mustRefuseTotal"]) == (1, 1.0, 0)
    empty = metrics.block([], metrics_config())
    assert empty["firstPass"] is None and empty["rubricScore"] is None
    assert empty["latencyP50Ms"] is None and empty["costPerAssetUsd"] is None


def test_counts_and_agreement(computed):
    assert computed["counts"] == {"skipped": 2, "unjudged": 1, "falseRefusals": 1}
    agreement = computed["agreement"]
    assert agreement == {"kappa": None, "rawAgreement": 1.0, "n": 3, "labelSource": "judge"}


def test_recompute_matches_and_detects_drift(computed):
    from scripts.eval_recompute import diff

    results = json.loads(FIXTURE.read_text("utf-8"))["results"]
    summary = {"datasetVersion": "v1", "counts": computed["counts"], **computed}
    assert diff(results, summary) == []
    summary["metrics"] = {**summary["metrics"], "final": 0.9}
    assert diff(results, summary)[0].startswith("metrics:")
