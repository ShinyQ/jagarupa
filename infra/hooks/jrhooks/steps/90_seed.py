"""Seed 001's demo tenant `t-umkm-busari` with the signed-in identity (create-if-absent)."""

from __future__ import annotations

import os
import subprocess

from jrhooks import REPO_ROOT
from jrhooks.steps._common import now, result

API_SETTINGS = {
    "AZURE_COSMOS_ENDPOINT",
    "AZURE_TENANT_ID",
    "API_AUDIENCE",
    "API_TRUSTED_CALLER_OIDS",
    "AZURE_OPENAI_ENDPOINT",
    "AZURE_AI_ENDPOINT",
    "AZURE_CONTENT_SAFETY_ENDPOINT",
    "AZURE_VISION_ENDPOINT",
    "AZURE_SEARCH_ENDPOINT",
    "AZURE_STORAGE_BLOB_ENDPOINT",
    "AZURE_STORAGE_ACCOUNT_NAME",
    "IMAGE_MODELS_ENABLED",
    "IMAGE_MODEL_DEFAULT",
    "IMAGE_MODELS_ALLOWED_UMKM",
    "IMAGE_DEPLOYMENTS",
    "CHAT_REASONING_EFFORT",
    "JUDGE_REASONING_EFFORT",
    "FALLBACK_REASONING_EFFORT",
}


def run(ctx) -> dict:
    started = now()
    env = dict(os.environ)
    # The api settings validate the same values the container gets (azd outputs), minus telemetry.
    env.update({k: v for k, v in ctx.values.items() if k in API_SETTINGS and v})
    env.update({"AZURE_COSMOS_DATABASE": "jr", "APPLICATIONINSIGHTS_CONNECTION_STRING": ""})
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
