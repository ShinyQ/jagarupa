"""Post-provision extension step 35_foundry_jr_mcp (feature 011, research R4, US5).

1. Creates or updates the Foundry project connection `jr-mcp` (definition in
   `infra/data/foundry/connections.json`): target `${SERVICE_MCP_URI}/mcp`, custom key header
   `x-api-key` = the current key of Key Vault secret `mcp-key-t-umkm-busari` (connection caller class,
   bound to that one tenant). The workflow key `mcp-api-key` is never placed in a connection.
2. When the 008 prompt agent `jr-playbook-agent` exists, makes sure its MCP tool
   `server_label=jagarupa_campaigns` uses that connection with the three read tools and
   `require_approval=always` (a new agent version only when something differs; other tools kept).
   Otherwise the step warns and 008 attaches nothing until the next run.

The key value is read with the deployer's token (Key Vault Secrets Officer, row D8) and is never
printed or logged. Idempotent. `infra/scripts/mcp-tenant-key.sh rotate` re-runs this file.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Any

STEP = "35_foundry_jr_mcp"
OWNER = "011-campaign-library-mcp"
REPO = Path(__file__).resolve().parents[3]
CONNECTIONS = REPO / "infra" / "data" / "foundry" / "connections.json"
CONNECTION = "jr-mcp"
CONNECTION_TENANT = "t-umkm-busari"
AGENT = "jr-playbook-agent"
SERVER_LABEL = "jagarupa_campaigns"
READ_TOOLS = ["find_similar_assets", "list_campaigns", "validate_channel_spec"]
ARM_API = "2025-10-01-preview"
AGENTS_API = "v1"
KV_API = "7.4"
VAULT_SCOPE = "https://vault.azure.net/.default"
AI_SCOPE = "https://ai.azure.com/.default"


def mcp_tool(mcp_url: str) -> dict[str, Any]:
    return {
        "type": "mcp",
        "server_label": SERVER_LABEL,
        "server_url": mcp_url,
        "project_connection_id": CONNECTION,
        "allowed_tools": list(READ_TOOLS),
        "require_approval": "always",
    }


def merge_agent_tools(definition: dict[str, Any], tool: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    """Return (definition with the jagarupa_campaigns tool set, changed). Other tools are kept as is."""
    tools = list(definition.get("tools") or [])
    idx = next(
        (i for i, t in enumerate(tools) if t.get("type") == "mcp" and t.get("server_label") == SERVER_LABEL), None
    )
    if idx is not None and all(tools[idx].get(k) == v for k, v in tool.items()):
        return definition, False
    if idx is None:
        tools.append(tool)
    else:
        tools[idx] = {**tools[idx], **tool}
    return {**definition, "tools": tools}, True


def connection_properties(mcp_url: str, key: str) -> dict[str, Any]:
    conns = json.loads(CONNECTIONS.read_text(encoding="utf-8"))["connections"]
    conn = next(c for c in conns if c["name"] == CONNECTION)
    text = json.dumps(conn["properties"])
    for name, value in {"MCP_URL": mcp_url, "MCP_TENANT_KEY": key}.items():
        text = text.replace("{{" + name + "}}", json.dumps(value)[1:-1])
    return json.loads(text)


def current_key(raw: str) -> str:
    """First entry of the secret value (during rotation the value is `new,old`)."""
    return raw.split(",", 1)[0].strip()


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


def _attach_agent(request, project_endpoint: str, mcp_url: str) -> str:
    """Return 'attached', 'unchanged', 'missing' or an error text."""
    base = f"{project_endpoint.rstrip('/')}/agents/{AGENT}"
    got = request("GET", f"{base}?api-version={AGENTS_API}", AI_SCOPE, ok_statuses=(404,))
    if got.status_code == 404:
        return "missing"
    if got.status_code >= 400:
        return f"GET {AGENT} HTTP {got.status_code}"
    latest = ((got.json().get("versions") or {}).get("latest")) or {}
    definition = latest.get("definition") or {}
    merged, changed = merge_agent_tools(definition, mcp_tool(mcp_url))
    if not changed:
        return "unchanged"
    body: dict[str, Any] = {"definition": merged}
    for key in ("description", "metadata"):
        if latest.get(key):
            body[key] = latest[key]
    put = request("POST", f"{base}/versions?api-version={AGENTS_API}", AI_SCOPE, json_body=body)
    return "attached" if put.status_code < 400 else f"new {AGENT} version HTTP {put.status_code}"


def run(ctx: Any = None) -> dict[str, Any]:
    started = time.monotonic()
    vault = _env(ctx, "AZURE_KEY_VAULT_ENDPOINT").rstrip("/")
    project_id = _env(ctx, "AZURE_AI_PROJECT_ID")
    project_endpoint = _env(ctx, "AZURE_AI_PROJECT_ENDPOINT")
    mcp_uri = _env(ctx, "SERVICE_MCP_URI").rstrip("/")
    missing = [
        k
        for k, v in {
            "AZURE_KEY_VAULT_ENDPOINT": vault,
            "AZURE_AI_PROJECT_ID": project_id,
            "SERVICE_MCP_URI": mcp_uri,
        }.items()
        if not v
    ]
    if missing:
        return _result("skip", f"{', '.join(missing)} not set", started)
    if _env(ctx, "JR_AUTH_MODE", "identity").strip().lower() == "keys":
        # The Foundry Agent Service data plane takes Entra ID only (Azure AI User on the project).
        return _result("skip", "JR_AUTH_MODE=keys: Foundry Agent Service needs Entra ID RBAC (issue #30)", started)
    from jrhooks.azure import arm, request

    secret = f"mcp-key-{CONNECTION_TENANT}"
    got = request("GET", f"{vault}/secrets/{secret}?api-version={KV_API}", VAULT_SCOPE, ok_statuses=(404,))
    if got.status_code == 404:
        return _result("fail", f"{secret} missing; step 34 creates it", started, resource=CONNECTION)
    if got.status_code in (401, 403):
        return _result(
            "fail",
            f"cannot read {secret}",
            started,
            resource=CONNECTION,
            missingRole="Key Vault Secrets Officer on kv-jr-*",
        )
    if got.status_code >= 400:
        return _result("fail", f"GET {secret} HTTP {got.status_code}", started, resource=CONNECTION)
    key = current_key(got.json().get("value", ""))
    if not key:
        return _result("fail", f"{secret} is empty", started, resource=CONNECTION)

    mcp_url = f"{mcp_uri}/mcp"
    body = {"properties": connection_properties(mcp_url, key)}
    resp = arm("PUT", f"{project_id}/connections/{CONNECTION}", ARM_API, body)
    del key, body
    if resp.status_code in (401, 403):
        return _result(
            "fail",
            f"{CONNECTION} HTTP {resp.status_code}",
            started,
            resource=CONNECTION,
            missingRole="Foundry Project Manager on ai-jr-eus2-*",
        )
    if resp.status_code >= 400:
        return _result("fail", f"{CONNECTION} HTTP {resp.status_code}", started, resource=CONNECTION)

    if not project_endpoint:
        return _result(
            "warn",
            f"{CONNECTION} ready; AZURE_AI_PROJECT_ENDPOINT not set, agent not checked",
            started,
            resource=CONNECTION,
            changes=1,
        )
    agent = _attach_agent(request, project_endpoint, mcp_url)
    if agent == "missing":
        return _result(
            "warn",
            f"{CONNECTION} ready; {AGENT} (008) not found, {SERVER_LABEL} not attached yet",
            started,
            resource=CONNECTION,
            changes=1,
        )
    if agent not in {"attached", "unchanged"}:
        return _result("warn", f"{CONNECTION} ready; {agent}", started, resource=AGENT, changes=1)
    changes = 2 if agent == "attached" else 1
    return _result(
        "pass",
        f"{CONNECTION} ready; {AGENT} tool {SERVER_LABEL} {agent} (approval always)",
        started,
        resource=AGENT,
        changes=changes,
    )


if __name__ == "__main__":
    if str(REPO / "infra" / "hooks") not in sys.path:
        sys.path.insert(0, str(REPO / "infra" / "hooks"))
    from jrhooks import context

    print(json.dumps(run(context.load()), indent=2))
