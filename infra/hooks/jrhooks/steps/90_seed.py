"""Seed 001's demo tenant `t-umkm-busari` with the signed-in identity (create-if-absent)."""

from __future__ import annotations

import os
import subprocess

from jrhooks import REPO_ROOT
from jrhooks.steps._common import now, result


def run(ctx) -> dict:
    started = now()
    env = dict(os.environ)
    env.update(
        {
            "AZURE_COSMOS_ENDPOINT": ctx.get("AZURE_COSMOS_ENDPOINT"),
            "AZURE_COSMOS_DATABASE": "jr",
            "AZURE_TENANT_ID": ctx.get("AZURE_TENANT_ID"),
            "API_AUDIENCE": ctx.get("API_AUDIENCE"),
            "API_TRUSTED_CALLER_OIDS": ctx.get("API_TRUSTED_CALLER_OIDS"),
            "APPLICATIONINSIGHTS_CONNECTION_STRING": "",
        }
    )
    env.pop("AZURE_CLIENT_ID", None)
    proc = subprocess.run(
        ["uv", "run", "--quiet", "python", "-m", "scripts.seed_demo_tenants"],
        cwd=REPO_ROOT / "services" / "api",
        env=env,
        capture_output=True,
        text=True,
        timeout=600,
    )
    tail = (proc.stdout.strip().splitlines() or [""])[-1]
    if proc.returncode != 0:
        err = (proc.stderr.strip().splitlines() or ["unknown error"])[-1]
        return result(
            "90_seed",
            "fail",
            f"seed failed: {err[:200]}",
            started,
            resource="t-umkm-busari",
            missingRole="Cosmos DB Built-in Data Contributor" if "403" in err or "Forbidden" in err else None,
        )
    changes = 1 if "created" in tail and "already" not in tail else 0
    return result("90_seed", "pass", tail[:200], started, resource="t-umkm-busari", changes=changes)
