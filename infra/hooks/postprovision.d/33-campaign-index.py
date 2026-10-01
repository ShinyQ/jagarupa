"""Post-provision extension step 33_campaign_index (feature 011, research R13).

Adds the campaign library fields of `contracts/campaign-library/assets-idx.campaign-fields.json` to the
shared search index `assets-idx` additively (002 core step 20 creates it, 003 step 31 adds the library
fields):

- reads the live index definition (GET), appends missing fields and adds `campaignLabel` to the
  content fields of the semantic configuration `sem`,
- PUTs the merged definition only when something changed (never DELETE or recreate),
- refuses to change the type or key flag of an existing field.

The same merge is committed in `infra/data/search/assets-idx.json` so core step 20 does not drop the
fields; `python 33-campaign-index.py --write-data` refreshes that file. Keyless (Search Service
Contributor of the deployer, row D1). Idempotent.
"""

from __future__ import annotations

import copy
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

STEP = "33_campaign_index"
OWNER = "011-campaign-library-mcp"
REPO = Path(__file__).resolve().parents[3]
FRAGMENT = REPO / "contracts" / "campaign-library" / "assets-idx.campaign-fields.json"
DATA_FILE = REPO / "infra" / "data" / "search" / "assets-idx.json"
SEARCH_SCOPE = "https://search.azure.com/.default"
FIELD_ATTRS = ("type", "key", "searchable", "filterable", "facetable", "sortable", "retrievable", "analyzer")
IMMUTABLE = ("type", "key")
SEMANTIC_CONFIG = "sem"


def load_fragment(path: Path = FRAGMENT) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def field_body(spec: dict[str, Any]) -> dict[str, Any]:
    body = {"name": spec["name"]}
    body.update({attr: spec[attr] for attr in FIELD_ATTRS if attr in spec})
    return body


def merge_index(current: dict[str, Any], fragment: dict[str, Any]) -> tuple[dict[str, Any], int, list[str]]:
    """Return (merged definition, number of changes, conflicts). Pure; never removes anything."""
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

    content_add = (fragment.get("semanticAdd") or {}).get("contentFields") or []
    if content_add:
        configs = (merged.setdefault("semantic", {})).setdefault("configurations", [])
        config = next((c for c in configs if c.get("name") == SEMANTIC_CONFIG), None)
        if config is None:
            conflicts.append(f"semantic configuration {SEMANTIC_CONFIG} missing; run 002 step 20 and 003 step 31 first")
        else:
            prioritized = config.setdefault("prioritizedFields", {})
            content = prioritized.setdefault("prioritizedContentFields", [])
            have = {c.get("fieldName") for c in content}
            for name in content_add:
                if name not in by_name or not by_name[name].get("searchable"):
                    conflicts.append(f"semantic content field {name} must be a searchable field")
                elif name not in have:
                    content.append({"fieldName": name})
                    changes += 1
    return merged, changes, conflicts


def write_data_file(path: Path = DATA_FILE) -> int:
    """Merge the fragment into the committed index definition; returns the number of changes."""
    current = json.loads(path.read_text(encoding="utf-8"))
    merged, changes, conflicts = merge_index(current, load_fragment())
    if conflicts:
        raise ValueError("; ".join(conflicts))
    if changes:
        path.write_text(json.dumps(merged, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return changes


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


def run(ctx: Any = None) -> dict[str, Any]:
    started = time.monotonic()
    fragment = load_fragment()
    endpoint = _env(ctx, "AZURE_SEARCH_ENDPOINT").rstrip("/")
    index = fragment["index"]
    if not endpoint:
        return _result("skip", "AZURE_SEARCH_ENDPOINT not set", started)
    from jrhooks.azure import request

    url = f"{endpoint}/indexes('{index}')?api-version={fragment['apiVersion']}"
    resp = request("GET", url, SEARCH_SCOPE)
    if resp.status_code == 404:
        return _result("fail", f"index {index} not found; run 002 step 20 first", started, resource=index)
    if resp.status_code in (401, 403):
        return _result(
            "fail",
            "not authorized to read the index",
            started,
            resource=index,
            missingRole="Search Service Contributor on srch-jr-*",
        )
    if resp.status_code >= 400:
        return _result("fail", f"GET index failed: HTTP {resp.status_code}", started, resource=index)

    current = {k: v for k, v in resp.json().items() if not k.startswith("@odata")}
    merged, changes, conflicts = merge_index(current, fragment)
    if conflicts:
        return _result("fail", "conflict: " + "; ".join(conflicts), started, resource=index)
    if not changes:
        return _result("pass", "campaign fields already present", started, resource=index, changes=0)
    from jrhooks.azure import with_vectorizer_key

    merged = with_vectorizer_key(merged, _env(ctx, "AZURE_AI_ACCOUNT_NAME"))
    put = request("PUT", url, SEARCH_SCOPE, json_body=merged)
    if put.status_code >= 400:
        return _result("fail", f"PUT index failed: HTTP {put.status_code}", started, resource=index)
    return _result("pass", f"added {changes} campaign field(s) or config", started, resource=index, changes=changes)


if __name__ == "__main__":
    if "--write-data" in sys.argv[1:]:
        print(f"{DATA_FILE.relative_to(REPO)}: {write_data_file()} change(s)")
    else:
        print(json.dumps(run(), indent=2))
