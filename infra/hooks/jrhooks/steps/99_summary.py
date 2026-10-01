"""Readiness summary: URLs, deployed image tags, step results."""

from __future__ import annotations

from jrhooks.steps._common import now, result


def run(ctx) -> dict:
    started = now()
    results = getattr(ctx, "results", [])
    counts = {s: sum(1 for r in results if r["status"] == s) for s in ("pass", "warn", "fail", "skip")}
    print("\n  Endpoints")
    for key in (
        "SERVICE_WEB_URI",
        "SERVICE_MCP_URI",
        "SERVICE_API_URI",
        "AZURE_AI_PROJECT_ENDPOINT",
        "AZURE_SEARCH_ENDPOINT",
    ):
        print(f"    {key:<28} {ctx.get(key, '-')}")
    print("  Images")
    for svc in ("WEB", "API", "MCP"):
        print(f"    {svc.lower():<28} {ctx.get(f'SERVICE_{svc}_IMAGE_NAME', 'placeholder (not deployed yet)')}")
    if ctx.keys_mode:
        print("  JR_AUTH_MODE=keys (dev-only exception, issue #30): switch back to identity once the")
        print("  Owner RBAC grant lands (docs/deployment/05-deployment-runbook.md Part E).")
    elif not ctx.role_assignments_deployed:
        print("  ARM role assignments are OFF: an Owner runs infra/scripts/grant-rbac.sh (or grants RBAC")
        print("  Administrator and sets JR_DEPLOY_ROLE_ASSIGNMENTS=true) before azd deploy.")
    summary = f"{counts['pass']} pass, {counts['warn']} warn, {counts['fail']} fail"
    return result("99_summary", "fail" if counts["fail"] else "pass", summary, started)
