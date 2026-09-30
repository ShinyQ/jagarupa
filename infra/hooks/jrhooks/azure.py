"""Azure helpers: `az` subprocess wrapper, ARM and data-plane REST with retry."""

from __future__ import annotations

import fnmatch
import json
import subprocess
import time
from typing import Any

import httpx
from azure.identity import AzureCliCredential, ChainedTokenCredential, DefaultAzureCredential

from jrhooks import RESOURCE_GROUP, SUBSCRIPTION_ID

ARM = "https://management.azure.com"
RG_ID = f"/subscriptions/{SUBSCRIPTION_ID}/resourceGroups/{RESOURCE_GROUP}"
RETRY_STATUS = {408, 429, 500, 502, 503, 504}


class AzError(RuntimeError):
    pass


def az(*args: str, parse: bool = True, timeout: int = 180) -> Any:
    """Run `az ... -o json`. Error text is truncated and never includes the command arguments."""
    cmd = ["az", *args, "-o", "json", "--only-show-errors"]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if proc.returncode != 0:
        raise AzError((proc.stderr or proc.stdout).strip()[:500])
    if not parse:
        return proc.stdout
    return json.loads(proc.stdout) if proc.stdout.strip() else None


_credential = None


def credential():
    global _credential
    if _credential is None:
        _credential = ChainedTokenCredential(
            AzureCliCredential(process_timeout=30),
            DefaultAzureCredential(exclude_cli_credential=True, exclude_interactive_browser_credential=True),
        )
    return _credential


def token(scope: str) -> str:
    return credential().get_token(scope).token


def request(
    method: str,
    url: str,
    scope: str,
    *,
    json_body: Any = None,
    attempts: int = 5,
    ok_statuses: tuple[int, ...] = (),
) -> httpx.Response:
    """REST call with bearer token and exponential backoff on throttling and 5xx."""
    delay = 2.0
    last: httpx.Response | None = None
    for _ in range(attempts):
        headers = {"Authorization": f"Bearer {token(scope)}", "Content-Type": "application/json"}
        try:
            last = httpx.request(method, url, headers=headers, json=json_body, timeout=60)
        except httpx.HTTPError:
            time.sleep(delay)
            delay *= 2
            continue
        if last.status_code in ok_statuses or last.status_code < 400:
            return last
        if last.status_code not in RETRY_STATUS:
            return last
        time.sleep(float(last.headers.get("retry-after", delay)))
        delay *= 2
    if last is None:
        raise AzError(f"{method} {url.split('?')[0]} failed: no response")
    return last


def arm(method: str, path: str, api_version: str, body: Any = None) -> httpx.Response:
    sep = "&" if "?" in path else "?"
    url = f"{ARM}{path}{sep}api-version={api_version}"
    return request(method, url, f"{ARM}/.default", json_body=body)


def can_write_role_assignments(scope: str = RG_ID) -> bool:
    resp = arm("GET", f"{scope}/providers/Microsoft.Authorization/permissions", "2022-04-01")
    if resp.status_code != 200:
        return False
    return permissions_allow(resp.json().get("value", []), "Microsoft.Authorization/roleAssignments/write")


def _match(pattern: str, action: str) -> bool:
    return fnmatch.fnmatchcase(action.lower(), pattern.lower())


def permissions_allow(permissions: list[dict], action: str) -> bool:
    """Evaluate ARM permissions (actions minus notActions) for one action."""
    for perm in permissions:
        allowed = any(_match(a, action) for a in perm.get("actions", []))
        denied = any(_match(n, action) for n in perm.get("notActions", []))
        if allowed and not denied:
            return True
    return False
