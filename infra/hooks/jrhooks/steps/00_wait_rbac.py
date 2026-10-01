"""Wait until data-plane access works (role propagation takes minutes). Up to 10 minutes."""

from __future__ import annotations

import time
from email.utils import formatdate

import httpx

from jrhooks.azure import request, token
from jrhooks.steps._common import COGNITIVE_SCOPE, SEARCH_SCOPE, now, result

MAX_SECONDS = 600


def _cosmos(ctx) -> int:
    endpoint = ctx.get("AZURE_COSMOS_ENDPOINT")
    tok = token(f"{endpoint.rstrip('/').replace(':443', '')}/.default")
    headers = {
        "Authorization": f"type=aad&ver=1.0&sig={tok}",
        "x-ms-date": formatdate(usegmt=True),
        "x-ms-version": "2018-12-31",
    }
    return httpx.get(f"{endpoint.rstrip('/')}/dbs/jr", headers=headers, timeout=30).status_code


def _search(ctx) -> int:
    url = f"{ctx.get('AZURE_SEARCH_ENDPOINT')}/indexes?api-version=2026-04-01&$select=name"
    return request("GET", url, SEARCH_SCOPE, attempts=1).status_code


def _blob(ctx) -> int:
    url = f"{ctx.get('AZURE_STORAGE_BLOB_ENDPOINT').rstrip('/')}/?comp=list&maxresults=1"
    tok = token("https://storage.azure.com/.default")
    headers = {"Authorization": f"Bearer {tok}", "x-ms-version": "2023-11-03"}
    return httpx.get(url, headers=headers, timeout=30).status_code


def _foundry(ctx) -> int:
    url = f"{ctx.get('AZURE_OPENAI_ENDPOINT').rstrip('/')}/openai/deployments?api-version=2024-10-21"
    return request("GET", url, COGNITIVE_SCOPE, attempts=1).status_code


def run(ctx) -> dict:
    started = now()
    # Cosmos uses its own SQL RBAC (always assigned); the others need ARM role assignments.
    planes = {"cosmos": (_cosmos, "Cosmos DB Built-in Data Contributor on cosmos-jr-dev")}
    if ctx.keys_mode:
        # Keys mode: Search and Foundry answer to account keys; Blob uses the shared key in the apps.
        planes |= {
            "search": (_search, "local auth on srch-jr-* (JR_AUTH_MODE=keys)"),
            "foundry": (_foundry, "local auth on ai-jr-eus2-* (JR_AUTH_MODE=keys)"),
        }
    elif ctx.role_assignments_deployed:
        planes |= {
            "search": (_search, "Search Service Contributor on srch-jr-*"),
            "blob": (_blob, "Storage Blob Data Contributor on stjr*"),
            "foundry": (_foundry, "Cognitive Services User on ai-jr-eus2-*"),
        }
    pending = dict(planes)
    deadline = time.monotonic() + MAX_SECONDS
    delay = 5.0
    while pending and time.monotonic() < deadline:
        for name, (probe, _) in list(pending.items()):
            try:
                if probe(ctx) < 400:
                    pending.pop(name)
            except (httpx.HTTPError, RuntimeError):
                pass
        if pending:
            time.sleep(delay)
            delay = min(delay * 2, 60)
    if pending:
        missing = "; ".join(role for _, role in pending.values())
        return result(
            "00_wait_rbac",
            "fail",
            f"no data-plane access after 10 min: {', '.join(pending)}",
            started,
            missingRole=missing,
        )
    ready = ctx.role_assignments_deployed or ctx.keys_mode
    note = " (ARM role assignments off: only Cosmos probed)" if not ready else ""
    if ctx.keys_mode:
        note = " (JR_AUTH_MODE=keys)"
    status = "pass" if ready else "warn"
    return result("00_wait_rbac", status, f"data planes reachable: {', '.join(planes)}{note}", started)
