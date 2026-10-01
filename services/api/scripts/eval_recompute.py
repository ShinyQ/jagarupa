"""Recompute an eval summary from its stored results (feature 016 T032, SC-003).

Reads `platform/eval/runs/<evalRunId>/results.jsonl` (or a local file), recomputes the headline
metrics, per-engine metrics and agreement with the same reducers, and diffs them against the
published summary `ev-<evalRunId>`. Exits 1 on any difference.

Usage:
  uv run python -m scripts.eval_recompute --eval-run <id>
  uv run python -m scripts.eval_recompute --results results.jsonl --summary summary.json
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Any

from app.eval import metrics
from app.eval.config import metrics_config
from app.eval.golden import GoldenSetRepository

KEYS = ("metrics", "perEngine", "agreement")


def parse_jsonl(data: bytes) -> list[dict[str, Any]]:
    return [json.loads(line) for line in data.decode("utf-8").splitlines() if line.strip()]


def diff(results: list[dict[str, Any]], summary: dict[str, Any]) -> list[str]:
    golden = GoldenSetRepository().load(summary["datasetVersion"])
    expected = {b["id"]: b["expected"] for b in golden.briefs}
    skipped = (summary.get("counts") or {}).get("skipped", 0)
    computed = metrics.compute(results, metrics_config(), expected, skipped)
    out = []
    for key in KEYS:
        mine = computed[key]
        if key == "agreement":
            # The label source depends on human labels, which results.jsonl does not carry.
            mine = {k: v for k, v in mine.items() if k != "labelSource"}
            theirs = {k: v for k, v in summary[key].items() if k != "labelSource"}
        else:
            theirs = summary[key]
        if mine != theirs:
            out.append(f"{key}: recomputed {json.dumps(mine)} != published {json.dumps(theirs)}")
    return out


async def fetch(eval_run_id: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    from app.core.config import get_settings
    from app.services import Services

    services = Services.from_cosmos(get_settings())
    try:
        if services.eval is None or services.eval_blobs is None:
            raise SystemExit("eval stores are not configured")
        summary = await services.eval.repo.get_summary(eval_run_id)
        data = await services.eval_blobs.read(f"platform/eval/runs/{eval_run_id}/results.jsonl")
    finally:
        await services.close()
    if summary is None or data is None:
        raise SystemExit(f"summary or results.jsonl missing for {eval_run_id}")
    return parse_jsonl(data), summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--eval-run", default=None)
    parser.add_argument("--results", type=Path, default=None)
    parser.add_argument("--summary", type=Path, default=None)
    args = parser.parse_args()
    if args.eval_run:
        results, summary = asyncio.run(fetch(args.eval_run))
    elif args.results and args.summary:
        results = parse_jsonl(args.results.read_bytes())
        summary = json.loads(args.summary.read_text(encoding="utf-8"))
    else:
        parser.error("--eval-run or --results with --summary is required")
    problems = diff(results, summary)
    print("\n".join(problems) if problems else "summary recomputed exactly")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
