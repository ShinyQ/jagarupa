"""Foundry project connections: `jr-kb-playbook-mcp`, App Insights tracing (ARM preview API).

`jr-mcp` is owned by extension step `postprovision.d/35-foundry-jr-mcp.py` (011): it carries the tenant
key of `t-umkm-busari`, never the workflow key `mcp-api-key`.
"""

from __future__ import annotations

from jrhooks.azure import arm
from jrhooks.steps._common import RG_PATH, load_json, now, render, result

API = "2025-10-01-preview"
OWNED_ELSEWHERE = {"jr-mcp"}


def run(ctx) -> dict:
    started = now()
    appi = arm("GET", f"{RG_PATH}/providers/Microsoft.Insights/components/appi-jr-{ctx.env_name}", "2020-02-02")
    appi_id = appi.json().get("id", "") if appi.status_code == 200 else ""
    values = {
        "SEARCH_ENDPOINT": ctx.get("AZURE_SEARCH_ENDPOINT"),
        "APPINSIGHTS_ID": appi_id,
        "APPINSIGHTS_CONNECTION_STRING": ctx.get("APPLICATIONINSIGHTS_CONNECTION_STRING"),
    }
    project = ctx.get("AZURE_AI_PROJECT_ID")
    warnings, done = [], 0
    for conn in load_json("foundry/connections.json")["connections"]:
        name = conn["name"]
        if name in OWNED_ELSEWHERE:
            continue
        body = {"properties": render(conn["properties"], values)}
        resp = arm("PUT", f"{project}/connections/{name}", API, body)
        if resp.status_code >= 400:
            warnings.append(f"{name} HTTP {resp.status_code}")
        else:
            done += 1
    if warnings:
        return result(
            "40_connections",
            "warn",
            f"{done} connections ready; " + "; ".join(warnings),
            started,
            resource="proj-jr-dev",
            changes=done,
        )
    return result("40_connections", "pass", f"{done} connections ready", started, resource="proj-jr-dev", changes=done)
