"""016 T024, T067: percentiles, Cohen's kappa with null guards, Wilson and Bradley-Terry, and the
agreement label source switch at 10 human labels."""

from __future__ import annotations

import pytest

from app.eval import metrics
from app.eval.config import metrics_config
from app.eval.stats import bradley_terry, cohen_kappa, percentile, wilson


def test_nearest_rank_percentile():
    values = [15, 20, 35, 40, 50]
    assert percentile(values, 30) == 20
    assert percentile(values, 40) == 20
    assert percentile(values, 50) == 35
    assert percentile(values, 100) == 50
    assert percentile([], 50) is None


def test_cohen_kappa_known_value_and_guards():
    # 20 x (yes, yes), 5 x (yes, no), 10 x (no, yes), 15 x (no, no): kappa = 0.4.
    pairs = [(True, True)] * 20 + [(True, False)] * 5 + [(False, True)] * 10
    pairs += [(False, False)] * 15
    kappa, raw, n = cohen_kappa(pairs)
    assert n == 50 and raw == pytest.approx(0.7) and kappa == pytest.approx(0.4)
    assert cohen_kappa(pairs[:4])[0] is None  # n below 5
    assert cohen_kappa([(True, True)] * 6 + [(True, False)] * 2)[0] is None  # single class
    assert cohen_kappa([]) == (None, None, 0)


def test_wilson_and_bradley_terry():
    rate, low, high = wilson(72, 100)
    assert rate == pytest.approx(0.72)
    assert low == pytest.approx(0.6251, abs=1e-3) and high == pytest.approx(0.7986, abs=1e-3)
    assert wilson(0, 0) == (None, None, None)
    strengths = bradley_terry({("a", "b"): 8, ("b", "a"): 2}, ["a", "b"])
    assert strengths["a"] / strengths["b"] == pytest.approx(4.0, rel=1e-3)


def _result(i: int, guardian: str, judge: bool, labels: list[bool]) -> dict:
    return {
        "briefId": f"GB-{i:02d}",
        "briefKind": "generative",
        "engineRequested": "gpt-image-2",
        "engineServed": "gpt-image-2",
        "outcome": "passed" if guardian == "pass" else "needs_review",
        "finalGate": {"verdict": guardian},
        "judgment": {"pass": judge, "brandScore": 80, "slopScore": 80},
        "humanLabels": [{"labelerId": f"u-{j}", "pass": v} for j, v in enumerate(labels)],
    }


def test_agreement_versus_judge_and_human_label_source():
    cfg = metrics_config()
    results = [_result(i, "pass" if i % 3 else "fail", i % 3 != 0 or i == 3, []) for i in range(12)]
    agreement = metrics.agreement(results, cfg)
    assert agreement["n"] == 12 and agreement["labelSource"] == "judge"
    assert agreement["kappa"] is not None and 0 < agreement["rawAgreement"] < 1
    labeled = [
        {**r, "humanLabels": [{"labelerId": "u-a", "pass": r["finalGate"]["verdict"] == "pass"}]}
        for r in results[:9]
    ]
    assert metrics.agreement(labeled + results[9:], cfg)["labelSource"] == "judge"
    labeled = [
        {**r, "humanLabels": [{"labelerId": "u-a", "pass": r["finalGate"]["verdict"] == "pass"}]}
        for r in results[:10]
    ]
    assert metrics.agreement(labeled + results[10:], cfg)["labelSource"] == "judge_and_human"
    human = metrics.human_agreement(labeled, cfg)
    assert human["labeled"] == 10 and human["guardianVsHuman"]["rawAgreement"] == 1.0
