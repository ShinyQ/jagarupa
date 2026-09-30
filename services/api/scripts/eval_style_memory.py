"""Operator A/B for style memory (T073, SC-009). Manual only, never in CI.

Runs the same briefs for one brand twice, style memory on and off, picks the first candidate
and compares the 007 brand rubric scores of the final verdicts. Pass rule (SC-009): the mean
brand score with style memory is at least 5 points higher and no brief is worse by more than
10. Needs a brand with at least 3 approved campaigns. Prints the image run count and asks for
confirmation before starting (each run uses image quota).

    uv run python -m scripts.eval_style_memory --tenant t-umkm-busari --user u-demo \\
        [--briefs 10] [--yes] [--out style-memory-ab.json]
"""

from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import sys
from pathlib import Path
from typing import Any

from app.core.config import get_settings
from scripts.golden_campaigns import (
    first_ready_product,
    load_golden,
    materialize,
    member_context,
    wait_run,
)

MIN_APPROVED_CAMPAIGNS = 3


async def brand_score(services: Any, ctx: Any, run_id: str) -> float | None:
    library = services.campaign_library
    for doc in await library.repo.list_run_docs(ctx, run_id, "guardian_verdict"):
        if doc.get("stage") == "final":
            score = (doc.get("verdict") or {}).get("score")
            return float(score) if isinstance(score, int | float) else None
    return None


async def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--tenant", required=True)
    parser.add_argument("--user", required=True)
    parser.add_argument("--briefs", type=int, default=10)
    parser.add_argument("--timeout", type=float, default=900)
    parser.add_argument("--yes", action="store_true")
    parser.add_argument("--out", default="style-memory-ab.json")
    args = parser.parse_args(argv)
    from app.services import Services

    services = Services.from_cosmos(get_settings())
    try:
        ctx = await member_context(services, args.tenant, args.user)
        campaigns = await services.campaign_library.campaigns(ctx)
        if len(campaigns) < MIN_APPROVED_CAMPAIGNS:
            print(
                f"needs {MIN_APPROVED_CAMPAIGNS} approved campaigns, found {len(campaigns)}"
            )
            return 1
        sku = await first_ready_product(services, ctx)
        entries = [e for e in load_golden() if e.get("expect") != "refused"][: args.briefs]
        print(f"This starts {len(entries) * 2} campaign runs (image generation).")
        if not args.yes and input("Continue? [y/N] ").strip().lower() != "y":
            return 1
        rows = []
        for entry in entries:
            row: dict[str, Any] = {"id": entry["id"]}
            for memory in (True, False):
                brief = {**materialize(entry, sku), "styleMemory": memory}
                accepted = await services.runs.start(ctx, "campaign", brief)
                await wait_run(services, ctx, accepted.runId, args.timeout)
                row["on" if memory else "off"] = await brand_score(services, ctx, accepted.runId)
            rows.append(row)
            print(json.dumps(row))
        pairs = [(r["on"], r["off"]) for r in rows if r["on"] is not None and r["off"] is not None]
        delta = statistics.mean(a - b for a, b in pairs) if pairs else 0.0
        worst = min((a - b for a, b in pairs), default=0.0)
        passed = bool(pairs) and delta >= 5 and worst >= -10
        Path(args.out).write_text(
            json.dumps(
                {"rows": rows, "meanDelta": delta, "worstDelta": worst, "pass": passed}, indent=2
            )
        )
        print(f"mean delta {delta:.1f}, worst {worst:.1f}: {'PASS' if passed else 'FAIL'}")
        return 0 if passed else 1
    finally:
        await services.close()


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
