"""Post-provision extension step 50_rules_packs (feature 008, T012, research R1 and R11).

Runs `services/api/scripts/publish_rules_packs.py --write-blocklists` with the api environment:
validates every pack in `services/api/rules_packs/`, publishes new immutable versions to Cosmos
`rules_packs` (bumping `_meta.publishSeq`, so the api reloads within 60 s) and regenerates the
`rules-packs` section of `infra/data/blocklists/jr-id-terms.txt`. The 002 core step
10_blocklists runs before extension steps, so when the section changed this step runs that same
step again for immediate effect (the next `azd provision` is then a no-op). Idempotent: published
versions are skipped, a changed version without a version bump fails with
RULES_PACK_VERSION_EXISTS.

Runner contract: `run(ctx) -> dict` StepResult (002 postprovision-step.schema.json).
"""

from __future__ import annotations

import importlib.util
import os
import subprocess
import time
from pathlib import Path
from typing import Any

STEP = "50_rules_packs"
OWNER = "008-rules-packs"
REPO = Path(__file__).resolve().parents[3]
API_DIR = REPO / "services" / "api"
BLOCKLIST_STEP = REPO / "infra" / "hooks" / "jrhooks" / "steps" / "10_blocklists.py"


def _env(ctx: Any, key: str) -> str:
    getter = getattr(ctx, "get", None)
    if callable(getter):
        value = getter(key)
        if value:
            return str(value)
    return os.environ.get(key, "")


def _resync_blocklists(ctx: Any) -> str:
    spec = importlib.util.spec_from_file_location("jr_step_10_blocklists", BLOCKLIST_STEP)
    if spec is None or spec.loader is None:
        return "blocklist step not found"
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    result = module.run(ctx)
    return f"blocklists {result.get('status')}"


def run(ctx: Any = None) -> dict[str, Any]:
    started = time.monotonic()

    def result(status: str, summary: str, **extra: Any) -> dict[str, Any]:
        out = {
            "step": STEP,
            "owner": OWNER,
            "status": status,
            "summary": summary[:300],
            "durationMs": int((time.monotonic() - started) * 1000),
        }
        out.update({k: v for k, v in extra.items() if v is not None})
        return out

    endpoint = _env(ctx, "AZURE_COSMOS_ENDPOINT")
    if not endpoint:
        return result("skip", "AZURE_COSMOS_ENDPOINT not set")
    env = {**os.environ, "AZURE_COSMOS_ENDPOINT": endpoint}
    database = _env(ctx, "AZURE_COSMOS_DATABASE")
    if database:
        env["AZURE_COSMOS_DATABASE"] = database
    proc = subprocess.run(  # noqa: S603 - fixed command, no shell
        ["uv", "run", "python", "-m", "scripts.publish_rules_packs", "--write-blocklists"],
        cwd=API_DIR,
        env=env,
        capture_output=True,
        text=True,
        timeout=900,
        check=False,
    )
    lines = proc.stdout.strip().splitlines() or ["no output"]
    if proc.returncode != 0:
        errors = [line for line in lines if line.startswith("RULES_")]
        return result("fail", "; ".join(errors[:3]) or lines[-1], resource="rules_packs")
    summary = lines[-1]
    if any(line == "blocklist section updated" for line in lines) and ctx is not None:
        try:
            summary += f"; {_resync_blocklists(ctx)}"
        except Exception as exc:  # noqa: BLE001 - the next provision applies the file anyway
            return result("warn", f"{summary}; blocklist sync failed: {type(exc).__name__}")
    return result("pass", summary, resource="rules_packs")
