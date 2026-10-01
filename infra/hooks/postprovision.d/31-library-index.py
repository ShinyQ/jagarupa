"""Post-provision extension step 31_library_index (feature 003, research R10, FR-026).

Extends the shared search index `assets-idx` (created by 002 core step 20_search_index) with the
fields owned by the Smart Asset Library for documents of `kind: library`, additively:

- reads the live index definition (GET), merges the field set from
  `contracts/library/assets-idx.library-fields.json` and the semantic configuration `sem`,
- PUTs the merged definition only when something changed (idempotent),
- refuses to change the type, dimensions or key flag of an existing field: that needs
  `--recreate-index` in 002 followed by `services/api/scripts/reindex_library.py --all`.

Runner contract (002 `postprovision-step.schema.json`): `run(ctx) -> dict` StepResult. `ctx` may
be a mapping or an object exposing `env` (provisioning outputs); values fall back to os.environ.
Auth comes from `jrhooks.azure.auth_headers`: the operator's Entra token (`Search Service
Contributor`), or the Search admin key when JR_AUTH_MODE=keys (dev-only exception).
"""

from __future__ import annotations

import copy
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

STEP = "31_library_index"
OWNER = "003-smart-asset-library"
REPO = Path(__file__).resolve().parents[3]
FRAGMENT = REPO / "contracts" / "library" / "assets-idx.library-fields.json"
FIELD_ATTRS = (
    "type",
    "key",
    "searchable",
    "filterable",
    "facetable",
    "sortable",
    "retrievable",
    "analyzer",
    "dimensions",
    "vectorSearchProfile",
)
IMMUTABLE = ("type", "key", "dimensions")


def load_fragment(path: Path = FRAGMENT) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def field_body(spec: dict[str, Any]) -> dict[str, Any]:
    body = {"name": spec.get("mapsTo") or spec["name"]}
    for attr in FIELD_ATTRS:
        if attr in spec:
            body[attr] = spec[attr]
    return body


def semantic_body(sem: dict[str, Any]) -> dict[str, Any]:
    return {
        "name": sem["name"],
        "prioritizedFields": {
            "titleField": {"fieldName": sem["titleField"]},
            "prioritizedContentFields": [{"fieldName": f} for f in sem["contentFields"]],
            "prioritizedKeywordsFields": [{"fieldName": f} for f in sem["keywordsFields"]],
        },
    }


def merge_index(current: dict[str, Any], fragment: dict[str, Any]) -> tuple[dict[str, Any], int, list[str]]:
    """Return (merged definition, number of changes, conflicts). Pure; no network."""
    merged = copy.deepcopy(current)
    fields: list[dict[str, Any]] = merged.setdefault("fields", [])
    by_name = {f["name"]: f for f in fields}
    changes = 0
    conflicts: list[str] = []
    for spec in fragment["fields"]:
        wanted = field_body(spec)
        existing = by_name.get(wanted["name"])
        if existing is None:
            fields.append(wanted)
            by_name[wanted["name"]] = wanted
            changes += 1
            continue
        for attr in IMMUTABLE:
            if attr in wanted and existing.get(attr, wanted[attr]) != wanted[attr]:
                conflicts.append(f"{wanted['name']}.{attr}: {existing.get(attr)} != {wanted[attr]}")
    profiles = {p.get("name") for p in (merged.get("vectorSearch") or {}).get("profiles", []) or []}
    for spec in fragment["fields"]:
        profile = spec.get("vectorSearchProfile")
        if profile and profiles and profile not in profiles:
            conflicts.append(f"{spec['name']}: vector profile {profile} missing")
    sem = semantic_body(fragment["semantic"])
    semantic = merged.setdefault("semantic", {})
    configs = semantic.setdefault("configurations", [])
    idx = next((i for i, c in enumerate(configs) if c.get("name") == sem["name"]), None)
    if idx is not None:
        # Keep content fields added by later features (011 step 33 adds campaignLabel).
        owned = {f["fieldName"] for f in sem["prioritizedFields"]["prioritizedContentFields"]}
        current_content = (configs[idx].get("prioritizedFields") or {}).get("prioritizedContentFields") or []
        sem["prioritizedFields"]["prioritizedContentFields"] += [
            {"fieldName": f["fieldName"]} for f in current_content if f.get("fieldName") not in owned
        ]
    if idx is None:
        configs.append(sem)
        changes += 1
    elif configs[idx].get("prioritizedFields") != sem["prioritizedFields"]:
        # Compare only what we own: the service adds fields such as rankingOrder on read.
        configs[idx] = {**configs[idx], "prioritizedFields": sem["prioritizedFields"]}
        changes += 1
    if not semantic.get("defaultConfiguration"):
        semantic["defaultConfiguration"] = sem["name"]
        changes += 1
    return merged, changes, conflicts


def _env(ctx: Any, key: str, default: str = "") -> str:
    source = getattr(ctx, "env", None) if ctx is not None and not isinstance(ctx, dict) else ctx
    if isinstance(source, dict) and source.get(key):
        return str(source[key])
    return os.environ.get(key, default)


def _request(method: str, url: str, headers: dict[str, str], body: dict[str, Any] | None = None) -> Any:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    for name, value in headers.items():
        req.add_header(name, value)
    req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=60) as resp:  # noqa: S310 - https endpoint
        raw = resp.read()
    return json.loads(raw) if raw else None


def _result(status: str, summary: str, started: float, **extra: Any) -> dict[str, Any]:
    out = {
        "step": STEP,
        "owner": OWNER,
        "status": status,
        "summary": summary[:300],
        "durationMs": int((time.monotonic() - started) * 1000),
    }
    out.update({k: v for k, v in extra.items() if v is not None})
    return out


def run(ctx: Any = None) -> dict[str, Any]:
    started = time.monotonic()
    endpoint = _env(ctx, "AZURE_SEARCH_ENDPOINT").rstrip("/")
    fragment = load_fragment()
    index = _env(ctx, "AZURE_SEARCH_INDEX", fragment["index"])
    api_version = _env(ctx, "AZURE_SEARCH_API_VERSION", fragment["apiVersion"])
    if not endpoint:
        return _result("skip", "AZURE_SEARCH_ENDPOINT not set", started)
    try:
        from jrhooks.azure import SEARCH_SCOPE, auth_headers

        url = f"{endpoint}/indexes('{index}')?api-version={api_version}"
        headers = auth_headers(url, SEARCH_SCOPE)
        current = _request("GET", url, headers)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return _result("fail", f"index {index} not found; run 002 step 20 first", started)
        if exc.code in (401, 403):
            return _result(
                "fail",
                "not authorized to read the index",
                started,
                missingRole="Search Service Contributor on the search service",
            )
        return _result("fail", f"GET index failed: HTTP {exc.code}", started)
    except Exception as exc:  # noqa: BLE001 - reported as a step failure
        return _result("fail", f"GET index failed: {type(exc).__name__}", started)

    current = {k: v for k, v in current.items() if not k.startswith("@odata")}
    merged, changes, conflicts = merge_index(current, fragment)
    if conflicts:
        return _result(
            "fail",
            "type conflict: " + "; ".join(conflicts) + ". Recreate with 002 --recreate-index, "
            "then run services/api/scripts/reindex_library.py --all",
            started,
            resource=index,
        )
    if not changes:
        return _result("pass", "library fields already present", started, resource=index, changes=0)
    try:
        from jrhooks.azure import with_vectorizer_key

        merged = with_vectorizer_key(merged, _env(ctx, "AZURE_AI_ACCOUNT_NAME"))
        _request("PUT", url, headers, merged)
    except urllib.error.HTTPError as exc:
        return _result("fail", f"PUT index failed: HTTP {exc.code}", started, resource=index)
    return _result(
        "pass",
        f"added {changes} library field(s) or config",
        started,
        resource=index,
        changes=changes,
    )


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
