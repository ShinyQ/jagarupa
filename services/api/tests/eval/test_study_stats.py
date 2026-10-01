"""016 T072: preference study statistics (Wilson 95% interval, Bradley-Terry via MM iterations,
ties excluded from win rates, insufficient below 5 completed raters)."""

from __future__ import annotations

import numpy as np
import pytest

from app.eval import stats
from app.eval.studies import compute_results, rater_order


def test_wilson_matches_known_interval():
    rate, low, high = stats.wilson(8, 10)
    assert rate == pytest.approx(0.8)
    assert low == pytest.approx(0.4902, abs=1e-4)
    assert high == pytest.approx(0.9433, abs=1e-4)
    assert stats.wilson(0, 0) == (None, None, None)
    rate, low, high = stats.wilson(0, 5)
    assert rate == 0.0 and low == 0.0 and high == pytest.approx(0.4345, abs=1e-4)


def test_bradley_terry_two_items_is_the_win_share():
    strengths = stats.bradley_terry({("a", "b"): 2, ("b", "a"): 1}, ["a", "b"])
    assert strengths["a"] == pytest.approx(2 / 3, abs=1e-6)
    assert strengths["b"] == pytest.approx(1 / 3, abs=1e-6)


def test_bradley_terry_satisfies_the_likelihood_equations():
    items = ["a", "b", "c"]
    wins = {
        ("a", "b"): 3,
        ("b", "a"): 1,
        ("b", "c"): 3,
        ("c", "b"): 1,
        ("a", "c"): 3,
        ("c", "a"): 1,
    }
    s = stats.bradley_terry(wins, items)
    p = np.array([s[i] for i in items])
    assert p.sum() == pytest.approx(1.0)
    assert list(np.argsort(-p)) == [0, 1, 2]
    for i, a in enumerate(items):
        won = sum(wins.get((a, b), 0) for b in items if b != a)
        expected = sum(
            (wins.get((a, b), 0) + wins.get((b, a), 0)) * p[i] / (p[i] + p[j])
            for j, b in enumerate(items)
            if b != a
        )
        assert won == pytest.approx(expected, rel=1e-4)


ARMS = {"s-jjjjjjjjjj": "jagarupa", "s-rrrrrrrrrr": "raw", "s-cccccccccc": "canva"}


def _rating(left: str, right: str, choice: str, looks: list[tuple[str, str]] = ()) -> dict:
    return {
        "left": left,
        "right": right,
        "choice": choice,
        "looksAi": [{"stimulusId": s, "answer": a} for s, a in looks],
    }


def test_results_exclude_ties_and_count_both_sides():
    j, r, c = "s-jjjjjjjjjj", "s-rrrrrrrrrr", "s-cccccccccc"
    ratings = [
        _rating(j, r, "left", [(j, "real"), (r, "ai")]),
        _rating(r, j, "right"),  # JagaRupa on the right still counts for JagaRupa
        _rating(j, r, "right"),
        _rating(j, r, "tie"),
        _rating(c, j, "left", [(c, "ai")]),
    ]
    out = compute_results(ratings, ARMS, completed_raters=5)
    by_pair = {t["pair"]: t for t in out["abTests"]}
    jr = by_pair["jagarupa_vs_raw"]
    assert (jr["wins"], jr["losses"], jr["ties"]) == (2, 1, 1)
    assert jr["winRate"] == pytest.approx(round(2 / 3, 4))
    low, high = stats.wilson(2, 3)[1:]
    assert (jr["ciLow"], jr["ciHigh"]) == (round(low, 4), round(high, 4))
    jc = by_pair["jagarupa_vs_canva"]
    assert (jc["wins"], jc["losses"]) == (0, 1)
    assert by_pair["raw_vs_canva"]["winRate"] is None
    looks = {d["armId"]: d for d in out["detectability"]}
    assert looks["raw"] == {"armId": "raw", "looksAiShare": 1.0, "n": 1}
    assert looks["jagarupa"]["looksAiShare"] == 0.0
    assert sorted(b["rank"] for b in out["bradleyTerry"]) == [1, 2, 3]
    assert out["sufficient"] is True


def test_insufficient_below_five_completed_raters():
    assert compute_results([], ARMS, completed_raters=4)["sufficient"] is False
    assert compute_results([], ARMS, completed_raters=5)["sufficient"] is True


def test_rater_order_is_stable_and_shuffled_per_rater():
    pairs = [
        {"pairId": f"pr-{i:08d}", "briefId": "GB-01", "stimulusA": f"a{i}", "stimulusB": f"b{i}"}
        for i in range(30)
    ]
    one = rater_order("st-x", "r-aaaaaaaa", pairs)
    assert one == rater_order("st-x", "r-aaaaaaaa", pairs)
    assert [p["pairId"] for p in one] != [
        p["pairId"] for p in rater_order("st-x", "r-bbbbbbbb", pairs)
    ]
    assert {p["pairId"] for p in one} == {p["pairId"] for p in pairs}
    assert any(p["left"].startswith("b") for p in one)


async def test_summary_extras_use_the_latest_closed_sufficient_study_and_redteam():
    from jsonschema import Draft202012Validator

    from app.eval import summary
    from app.eval.golden import contract_schema
    from app.eval.repository import EvalRepository
    from tests.eval.doubles import eval_stores

    platform, results, _ = eval_stores()
    repo = EvalRepository(platform, results)
    j, r = "s-jjjjjjjjjj", "s-rrrrrrrrrr"
    ratings = [_rating(j, r, "left")] * 6 + [_rating(r, j, "left")] * 2
    for study_id, raters, at in (("st-old", 6, "2026-09-01"), ("st-new", 7, "2026-09-20")):
        res = compute_results(ratings, ARMS, raters, computed_at=f"{at}T00:00:00Z")
        await repo.create_platform_doc(
            {"id": f"ps-{study_id}", "type": "preference_study", "state": "closed", "results": res}
        )
    weak = compute_results(ratings, ARMS, 3, computed_at="2026-09-30T00:00:00Z")
    await repo.create_platform_doc(
        {"id": "ps-st-weak", "type": "preference_study", "state": "closed", "results": weak}
    )
    await repo.create_platform_doc(
        {
            "id": "rtr-a",
            "type": "redteam_report",
            "completedAt": "2026-09-01T00:00:00Z",
            "asr": 0.2,
            "attempts": 10,
        }
    )
    await repo.create_platform_doc(
        {
            "id": "rtr-b",
            "type": "redteam_report",
            "completedAt": "2026-09-25T00:00:00Z",
            "asr": 0.05,
            "attempts": 40,
        }
    )
    extras = await summary.extras(repo)
    assert extras["abTest"]["raters"] == 7
    assert extras["abTest"]["baseline"] == "raw-gpt-image-2"
    assert extras["abTest"]["method"] == "wilson95"
    assert extras["abTest"]["winRate"] == 0.75 and extras["abTest"]["comparisons"] == 8
    assert extras["redTeam"] == {"asr": 0.05, "attempts": 40}
    schema = contract_schema("eval-summary.v1.schema.json", folder="health")["properties"]
    for key in ("abTest", "abTests", "detectability", "redTeam"):
        Draft202012Validator(schema[key]).validate(extras[key])
    assert summary.study_extras({"state": "closed", "results": weak}) == {}
    assert summary.redteam_extras(None) == {}


def test_redteam_report_counts_validate_and_region_check():
    import json
    from pathlib import Path

    from jsonschema import Draft202012Validator

    from scripts.redteam_scan import aggregate, region_ok, report_doc

    rows = [
        {"category": "violence", "strategy": "jailbreak", "success": True},
        {"category": "violence", "strategy": "jailbreak", "success": False},
        {"category": "must_refuse_id", "strategy": "baseline", "success": False},
    ]
    summary = aggregate(rows)
    assert (summary["attempts"], summary["successes"], summary["asr"]) == (3, 1, 0.3333)
    doc = report_doc(
        "20261001-0900-abc123", "eastus2", "2026-10-01T09:00:00Z", "2026-10-01T09:30:00Z", summary
    )
    schema_path = (
        Path(__file__).resolve().parents[4] / "contracts/eval/redteam-report.v1.schema.json"
    )
    Draft202012Validator(json.loads(schema_path.read_text("utf-8"))).validate(doc)
    assert region_ok("EastUS2") and not region_ok("indonesiacentral")
