"""Post-provision extension step 70_ops_workbook_url (feature 013, research section on the workbook).

Reads the provisioned workbook id (`AZURE_WORKBOOK_ID`, a Bicep output), checks the workbook exists
with an ARM GET (Reader on the resource group is enough), builds the portal link
`https://portal.azure.com/#@<tenant>/resource<workbookId>/workbook` and writes it to the azd env as
`OPS_WORKBOOK_URL` when it changed. The next `azd provision` passes it to `ca-jr-web` (the operator
view `/ops/health` links to it); until then Bicep derives the same link. Not a secret.
"""

from __future__ import annotations

import json
import os
import re
import time
from typing import Any

STEP = "70_ops_workbook_url"
OWNER = "013-brand-health-dashboard"
ARM_SCOPE = "https://management.azure.com/.default"
WORKBOOK_API = "2023-06-01"
WORKBOOK_ID_RE = re.compile(
    r"^/subscriptions/[0-9a-f-]{36}/resourceGroups/[^/]+/providers/Microsoft\.Insights/workbooks/[0-9a-f-]{36}$",
    re.IGNORECASE,
)
TENANT_RE = re.compile(r"^[0-9a-f-]{36}$", re.IGNORECASE)


def workbook_url(tenant_id: str, workbook_id: str) -> str:
    if not WORKBOOK_ID_RE.match(workbook_id):
        raise ValueError("AZURE_WORKBOOK_ID is not a workbook resource id")
    if not TENANT_RE.match(tenant_id):
        raise ValueError("AZURE_TENANT_ID is not a tenant id")
    return f"https://portal.azure.com/#@{tenant_id}/resource{workbook_id}/workbook"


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


def _exists(request, workbook_id: str) -> str:
    """Return 'ok' or an error text."""
    got = request(
        "GET", f"https://management.azure.com{workbook_id}?api-version={WORKBOOK_API}", ARM_SCOPE, ok_statuses=(404,)
    )
    if got.status_code == 200:
        return "ok"
    return f"workbook GET HTTP {got.status_code}"


def run(ctx: Any = None, request=None, env_set=None) -> dict[str, Any]:
    started = time.monotonic()
    workbook_id = _env(ctx, "AZURE_WORKBOOK_ID").strip()
    tenant_id = _env(ctx, "AZURE_TENANT_ID").strip()
    if not workbook_id:
        return _result("skip", "AZURE_WORKBOOK_ID not set (provision has not deployed wb-jr-*)", started)
    try:
        url = workbook_url(tenant_id, workbook_id)
    except ValueError as exc:
        return _result("fail", str(exc), started, resource="wb-jr-*")

    if request is None:
        from jrhooks.azure import request as arm_request

        request = arm_request
    outcome = _exists(request, workbook_id)
    if outcome != "ok":
        return _result("fail", outcome, started, resource="wb-jr-*")

    if _env(ctx, "OPS_WORKBOOK_URL") == url:
        return _result("pass", "OPS_WORKBOOK_URL up to date", started, resource="wb-jr-*", changes=0)
    if env_set is None:
        from jrhooks.context import azd_env_set

        env_set = azd_env_set
    try:
        env_set("OPS_WORKBOOK_URL", url)
    except Exception as exc:  # noqa: BLE001 - reported, never fatal for provisioning
        return _result("warn", f"could not write OPS_WORKBOOK_URL: {type(exc).__name__}", started, resource="wb-jr-*")
    return _result(
        "pass",
        "OPS_WORKBOOK_URL written to the azd env; ca-jr-web takes it on the next azd provision",
        started,
        resource="wb-jr-*",
        changes=1,
    )


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
