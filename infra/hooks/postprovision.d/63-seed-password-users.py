"""Post-provision extension step 63_seed_password_users (001 FR-005a, constitution v2.1.0).

Runs `services/api/scripts/seed_password_users.py` (idempotent upsert) so the dev environment has
the seeded email + password accounts `seller@jagarupa.dev` (owner of `t-umkm-busari`) and
`ops@jagarupa.dev` (platform operator). Passwords live in Key Vault secrets `seed-password-seller`
and `seed-password-ops` (reused when present, generated otherwise); this step never prints them.

Runs only when password login is on for the environment: `JR_PASSWORD_LOGIN_ENABLED=true`, or the
flag unset and `AZURE_ENV_NAME` is `dev`. Pilot environments leave it off and are skipped.
Runner contract: `run(ctx) -> dict` StepResult (002 postprovision-step.schema.json).
"""

from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path
from typing import Any

STEP = "63_seed_password_users"
OWNER = "001-platform-foundation"
API_DIR = Path(__file__).resolve().parents[3] / "services" / "api"
FORWARDED = (
    "AZURE_COSMOS_ENDPOINT",
    "AZURE_TENANT_ID",
    "API_AUDIENCE",
    "API_TRUSTED_CALLER_OIDS",
    "AZURE_KEY_VAULT_ENDPOINT",
    "AZURE_KEY_VAULT_NAME",
    "AZURE_STORAGE_BLOB_ENDPOINT",
)


def _env(ctx: Any, key: str, default: str = "") -> str:
    source = getattr(ctx, "env", None) if ctx is not None and not isinstance(ctx, dict) else ctx
    if isinstance(source, dict) and source.get(key):
        return str(source[key])
    values = getattr(ctx, "values", None)
    if isinstance(values, dict) and values.get(key):
        return str(values[key])
    return os.environ.get(key, default)


def enabled(ctx: Any) -> bool:
    flag = _env(ctx, "JR_PASSWORD_LOGIN_ENABLED").strip().lower()
    if flag in {"true", "1"}:
        return True
    if flag in {"false", "0"}:
        return False
    return _env(ctx, "AZURE_ENV_NAME", "dev").strip().lower() == "dev"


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

    if not enabled(ctx):
        return result("skip", "password login is off for this environment")
    if not _env(ctx, "AZURE_COSMOS_ENDPOINT"):
        return result("skip", "AZURE_COSMOS_ENDPOINT not set")
    env = dict(os.environ)
    env.update({k: _env(ctx, k) for k in FORWARDED if _env(ctx, k)})
    env.update({"AZURE_COSMOS_DATABASE": "jr", "APPLICATIONINSIGHTS_CONNECTION_STRING": ""})
    env.pop("AZURE_CLIENT_ID", None)
    proc = subprocess.run(  # noqa: S603 - fixed command, no shell
        ["uv", "run", "--quiet", "python", "-m", "scripts.seed_password_users"],
        cwd=API_DIR,
        env=env,
        capture_output=True,
        text=True,
        timeout=600,
        check=False,
    )
    # Only account lines reach the summary; a printed password line is never forwarded.
    lines = [ln for ln in proc.stdout.splitlines() if "@jagarupa.dev:" in ln and "password for" not in ln]
    if proc.returncode != 0:
        err = (proc.stderr.strip().splitlines() or ["unknown error"])[-1]
        denied = "403" in err or "Forbidden" in err
        return result(
            "fail",
            f"seed failed: {err[:200]}",
            resource="cosmos-jr-*",
            missingRole="Cosmos DB Built-in Data Contributor" if denied else None,
        )
    accounts = [ln.split(":", 1)[0] for ln in lines]
    if any("not stored" in ln for ln in lines):
        return result(
            "warn",
            f"seeded {', '.join(accounts)}; Key Vault write failed, rerun "
            "`uv run python -m scripts.seed_password_users` locally to read the passwords",
            resource="kv-jr-*",
            missingRole="Key Vault Secrets Officer on kv-jr-*",
        )
    kept = [ln.split(":", 1)[0] for ln in lines if ": kept;" in ln]
    if kept:
        return result(
            "pass",
            f"seeded {', '.join(accounts)}; existing passwords kept for {', '.join(kept)} "
            "(Key Vault seed-password-* or --rotate)",
        )
    return result("pass", f"seeded {', '.join(accounts)}; passwords in Key Vault seed-password-*")
