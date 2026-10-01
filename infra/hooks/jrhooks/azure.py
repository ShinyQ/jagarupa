"""Azure helpers: `az` subprocess wrapper, ARM and data-plane REST with retry.

This is the one credential factory of the hooks. With `JR_AUTH_MODE=keys` (dev-only exception,
constitution XI v2.3.0, issue #30) Search and Cognitive Services data-plane calls send the account
key (fetched with `az ... keys list` per run, cached in memory only, never printed or persisted);
ARM, Key Vault, Cosmos DB and Storage always use the Entra ID token.
"""

from __future__ import annotations

import fnmatch
import json
import os
import subprocess
import time
from typing import Any
from urllib.parse import urlparse

import httpx
from azure.identity import AzureCliCredential, ChainedTokenCredential, DefaultAzureCredential

from jrhooks import RESOURCE_GROUP, SUBSCRIPTION_ID

ARM = "https://management.azure.com"
RG_ID = f"/subscriptions/{SUBSCRIPTION_ID}/resourceGroups/{RESOURCE_GROUP}"
RETRY_STATUS = {408, 429, 500, 502, 503, 504}
SEARCH_SCOPE = "https://search.azure.com/.default"
COGNITIVE_SCOPE = "https://cognitiveservices.azure.com/.default"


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


def keys_mode() -> bool:
    return os.environ.get("JR_AUTH_MODE", "identity").strip().lower() == "keys"


_keys: dict[str, str] = {}


def _account(url: str) -> str:
    return (urlparse(url).hostname or "").split(".")[0]


def search_key(service: str) -> str:
    cache = f"search:{service}"
    if cache not in _keys:
        _keys[cache] = az(
            "search", "admin-key", "show", "--service-name", service, "-g", RESOURCE_GROUP, "--query", "primaryKey"
        )
    return _keys[cache]


def cognitive_key(account: str) -> str:
    cache = f"cog:{account}"
    if cache not in _keys:
        _keys[cache] = az(
            "cognitiveservices", "account", "keys", "list", "-n", account, "-g", RESOURCE_GROUP, "--query", "key1"
        )
    return _keys[cache]


def storage_key(account: str) -> str:
    cache = f"st:{account}"
    if cache not in _keys:
        _keys[cache] = az(
            "storage", "account", "keys", "list", "-n", account, "-g", RESOURCE_GROUP, "--query", "[0].value"
        )
    return _keys[cache]


def auth_headers(url: str, scope: str) -> dict[str, str]:
    """Data-plane auth headers: account key in keys mode for Search and Cognitive Services."""
    if keys_mode() and scope == SEARCH_SCOPE:
        return {"api-key": search_key(_account(url))}
    if keys_mode() and scope == COGNITIVE_SCOPE:
        key = cognitive_key(_account(url))
        return {"api-key": key, "Ocp-Apim-Subscription-Key": key}
    return {"Authorization": f"Bearer {token(scope)}"}


def with_vectorizer_key(body: Any, account: str) -> Any:
    """Keys mode: the Search index vectorizer calls Azure OpenAI with the Foundry key, because the
    Search identity has no role assignment yet (S2, S3). Search stores the key encrypted and never
    returns it, so every PUT of the index must set it again. Identity mode returns the body unchanged."""
    if not keys_mode() or not account:
        return body
    for vectorizer in (body.get("vectorSearch") or {}).get("vectorizers") or []:
        params = vectorizer.get("azureOpenAIParameters")
        if isinstance(params, dict):
            params["apiKey"] = cognitive_key(account)
    return body


def keys_env(values: dict[str, str]) -> dict[str, str]:
    """Process-only env for api scripts run by the hooks in keys mode (never written to azd env)."""
    if not keys_mode():
        return {}
    out = {"JR_AUTH_MODE": "keys"}
    sources = {
        "AZURE_AI_API_KEY": ("AZURE_AI_ACCOUNT_NAME", cognitive_key),
        "AZURE_VISION_API_KEY": ("AZURE_VISION_ACCOUNT_NAME", cognitive_key),
        "AZURE_SEARCH_API_KEY": ("AZURE_SEARCH_NAME", search_key),
        "AZURE_STORAGE_ACCOUNT_KEY": ("AZURE_STORAGE_ACCOUNT_NAME", storage_key),
    }
    for env_name, (name_key, fetch) in sources.items():
        name = values.get(name_key, "")
        if name:
            out[env_name] = fetch(name)
    return out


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
        headers = {**auth_headers(url, scope), "Content-Type": "application/json"}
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
