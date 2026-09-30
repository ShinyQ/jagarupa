"""Post-provision extension step 34_mcp_tenant_keys (feature 011, research R4, data-model section 6).

Creates the Key Vault secret `mcp-key-<tenantId>` (64 hex chars, `secrets.token_hex(32)`) for every
tenant in `MCP_TENANT_KEY_SECRETS` (azd env `JR_MCP_KEY_TENANTS`, default `t-umkm-busari`) when it is
absent, with tags `{tenantId, rotationWindowEnd: "", createdBy: "postprovision"}`. Existing secrets are
never touched (rotation is `infra/scripts/mcp-tenant-key.sh rotate`). The value is never printed or
logged. Keyless: Key Vault Secrets Officer of the deployer (row D8).

Row M9 (id-jr-mcp Key Vault Secrets User on each secret) needs the secret to exist, so this step sets
`JR_MCP_TENANT_KEYS_READY=true`; the next `azd provision` (JR_DEPLOY_ROLE_ASSIGNMENTS=true) or
`infra/scripts/grant-rbac.sh` (Owner) then creates it.
"""

from __future__ import annotations

import json
import os
import re
import secrets
import time
from typing import Any

STEP = "34_mcp_tenant_keys"
OWNER = "011-campaign-library-mcp"
VAULT_SCOPE = "https://vault.azure.net/.default"
KV_API = "7.4"
DEFAULT_TENANTS = "t-umkm-busari"
TENANT_RE = re.compile(r"^t-[a-z0-9][a-z0-9-]{0,62}$")


def secret_name(tenant_id: str) -> str:
    return f"mcp-key-{tenant_id}"


def tenant_ids(raw: str) -> list[str]:
    out: list[str] = []
    for part in (raw or "").split(","):
        tid = part.strip()
        if tid and tid not in out:
            if not TENANT_RE.match(tid):
                raise ValueError(f"invalid tenant id {tid!r}")
            out.append(tid)
    return out


def new_secret_body(tenant_id: str) -> dict[str, Any]:
    return {
        "value": secrets.token_hex(32),
        "contentType": "text/plain",
        "tags": {"tenantId": tenant_id, "rotationWindowEnd": "", "createdBy": "postprovision"},
    }


def _env(ctx: Any, key: str, default: str = "") -> str:
    source = getattr(ctx, "env", None) if ctx is not None and not isinstance(ctx, dict) else ctx
    if isinstance(source, dict) and source.get(key):
        return str(source[key])
    return os.environ.get(key, default)


def _result(status: str, summary: str, started: float, **extra: Any) -> dict[str, Any]:
    out = {"step": STEP, "owner": OWNER, "status": status, "summary": summary[:300]}
    out.update({k: v for k, v in extra.items() if v is not None})
    out["durationMs"] = int((time.monotonic() - started) * 1000)
    return out


def _ensure(request, vault: str, tenant_id: str) -> str:
    """Return 'exists', 'created' or an error text. Never includes the secret value."""
    name = secret_name(tenant_id)
    url = f"{vault}/secrets/{name}?api-version={KV_API}"
    got = request("GET", url, VAULT_SCOPE, ok_statuses=(404,))
    if got.status_code == 200:
        return "exists"
    if got.status_code in (401, 403):
        return f"{name}: HTTP {got.status_code}"
    if got.status_code != 404:
        return f"{name}: GET HTTP {got.status_code}"
    put = request("PUT", url, VAULT_SCOPE, json_body=new_secret_body(tenant_id), ok_statuses=(409,))
    if put.status_code == 409:
        # Soft-deleted secret with the same name: recover it instead of creating a new one.
        rec = request("POST", f"{vault}/deletedsecrets/{name}/recover?api-version={KV_API}", VAULT_SCOPE)
        return "recovered" if rec.status_code < 400 else f"{name}: recover HTTP {rec.status_code}"
    if put.status_code >= 400:
        return f"{name}: PUT HTTP {put.status_code}"
    return "created"


def run(ctx: Any = None) -> dict[str, Any]:
    started = time.monotonic()
    vault = _env(ctx, "AZURE_KEY_VAULT_ENDPOINT").rstrip("/")
    if not vault:
        return _result("skip", "AZURE_KEY_VAULT_ENDPOINT not set", started)
    try:
        tenants = tenant_ids(_env(ctx, "MCP_TENANT_KEY_SECRETS") or _env(ctx, "JR_MCP_KEY_TENANTS", DEFAULT_TENANTS))
    except ValueError as exc:
        return _result("fail", str(exc), started)
    from jrhooks.azure import request

    outcomes = {t: _ensure(request, vault, t) for t in tenants}
    errors = [o for o in outcomes.values() if o not in {"exists", "created", "recovered"}]
    changes = sum(1 for o in outcomes.values() if o in {"created", "recovered"})
    if errors:
        denied = any("HTTP 401" in e or "HTTP 403" in e for e in errors)
        missing = "Key Vault Secrets Officer on kv-jr-*" if denied else None
        return _result("fail", "; ".join(errors), started, resource="kv-jr-*", missingRole=missing, changes=changes)

    summary = ", ".join(f"{secret_name(t)} {o}" for t, o in outcomes.items())
    ready_before = _env(ctx, "JR_MCP_TENANT_KEYS_READY").lower() == "true"
    if not ready_before:
        try:
            from jrhooks import context

            context.azd_env_set("JR_MCP_TENANT_KEYS_READY", "true")
        except Exception:  # noqa: BLE001 - reported below, never fatal
            pass
        return _result(
            "warn",
            f"{summary}; row M9 pending: run azd provision again (or grant-rbac.sh) so id-jr-mcp can read the keys",
            started,
            resource="kv-jr-*",
            changes=changes,
        )
    return _result("pass", summary, started, resource="kv-jr-*", changes=changes)


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
