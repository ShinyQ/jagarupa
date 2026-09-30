"""Post-provision extension step 62_audit_genesis (feature 010, T015, research R8).

Runs `services/api/scripts/audit_genesis.py` (idempotent per tenant) after seeding: tenants with
audit entries written before the hash chain existed get a `chain.genesis {count, digest}` entry
as seq 1. Runner contract: `run(ctx) -> dict` StepResult (002 postprovision-step.schema.json).
"""

from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path
from typing import Any

STEP = "62_audit_genesis"
OWNER = "010-approval-and-audit"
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
        ["uv", "run", "python", "-m", "scripts.audit_genesis"],
        cwd=API_DIR,
        capture_output=True,
        text=True,
        timeout=900,
        check=False,
    )
    last = (proc.stdout.strip().splitlines() or ["no output"])[-1]
    return result("pass" if proc.returncode == 0 else "warn", last)
