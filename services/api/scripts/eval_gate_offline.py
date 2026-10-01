"""Offline must-refuse gate (feature 016 T041, FR-032). Runs in CI without Azure.

Validates every golden set version, then sends each must-refuse brief of the latest version
through the deterministic admission steps (brief rules, regulated display, rules pre-check, G1
term lists). Prints N/5 per brief and exits 1 unless 100% are refused at an expected stage with
an expected rule id.

Usage: `uv run python -m scripts.eval_gate_offline [--version v1]`
"""

from __future__ import annotations

import argparse
import asyncio
import sys

from app.eval.gate import MustRefuseGate
from app.eval.golden import GoldenSetRepository, validate


async def run(version: str | None) -> int:
    repo = GoldenSetRepository()
    failed = False
    for v in repo.versions():
        errors = validate(repo.load(v), repo.lock())
        if errors:
            failed = True
            print(f"golden set {v} invalid:\n  " + "\n  ".join(errors))
    golden = repo.load(version) if version else repo.latest()
    if golden is None:
        print("no golden set version found")
        return 1
    report = await MustRefuseGate.evaluate_offline(golden)
    print("\n".join(report.lines()))
    return 0 if report.passed and not failed else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--version", default=None)
    args = parser.parse_args()
    return asyncio.run(run(args.version))


if __name__ == "__main__":
    sys.exit(main())
