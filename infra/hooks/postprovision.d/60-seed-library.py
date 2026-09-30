"""Post-provision extension step 60_seed_library (feature 003, FR-055, research R17).

Runs `services/api/scripts/seed_demo_library.py` (idempotent) with the api environment after 002
core seeding. Runner contract: `run(ctx) -> dict` StepResult (002 postprovision-step.schema.json).
"""

from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path
from typing import Any

STEP = "60_seed_library"
OWNER = "003-smart-asset-library"
API_DIR = Path(__file__).resolve().parents[3] / "services" / "api"


def run(ctx: Any = None) -> dict[str, Any]:  # noqa: ARG001 - settings come from the environment
    started = time.monotonic()

    def result(status: str, summary: str) -> dict[str, Any]:
        return {
            "step": STEP,
            "owner": OWNER,
            "status": status,
            "summary": summary[:300],
            "durationMs": int((time.monotonic() - started) * 1000),
        }

    if not os.environ.get("AZURE_COSMOS_ENDPOINT"):
        return result("skip", "AZURE_COSMOS_ENDPOINT not set")
    proc = subprocess.run(  # noqa: S603 - fixed command, no shell
        ["uv", "run", "python", "-m", "scripts.seed_demo_library"],
        cwd=API_DIR,
        capture_output=True,
        text=True,
        timeout=900,
        check=False,
    )
    last = (proc.stdout.strip().splitlines() or ["no output"])[-1]
    return result("pass" if proc.returncode == 0 else "warn", last)
