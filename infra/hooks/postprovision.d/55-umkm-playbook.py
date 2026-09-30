"""Post-provision extension step 55_umkm_playbook (feature 008, T064, T065, FR-071, FR-079, FR-084).

Runs after the 002 core steps that create Blob container `playbooks`, knowledge source
`ks-playbooks`, knowledge base `kb-umkm-playbook` and project connection `jr-kb-playbook-mcp`:

1. uploads `infra/data/playbook/umkm/*.md` to `playbooks/umkm/` and `manifest.json` to
   `playbooks/umkm/manifest.json` (skips blobs whose sha256 metadata already matches),
2. runs the indexer generated for `ks-playbooks` and polls until it finished with 0 failed items,
3. verifies the 002 `kb-umkm-playbook` definition 008 relies on (extractive output, default effort
   `low`, retrieve defaults 30 s / 8 documents / 6,000 tokens); mismatches are warnings,
4. adds tool call and tool response controls to `jr-guardrail` (`infra/data/foundry/guardrails/
   jr-guardrail.json`, additive: 002 entries are never removed),
5. creates or updates the prompt agent `jr-playbook-agent` from
   `infra/data/foundry/jr-playbook-agent.instructions.md` on `chat` (falls back to `kb-model` when
   Agent Service rejects the model and writes `PLAYBOOK_AGENT_MODEL` to the azd env), with the MCP
   tool over `jr-kb-playbook-mcp` (`knowledge_base_retrieve` only, approval `never`) and
   `jr-guardrail`, keeping every tool other features attached (011 `jagarupa_campaigns`),
6. runs the playbook probe set (`infra/data/playbook/probes.yaml`) at effort `low`; results are
   reported, never blocking.

Idempotent and keyless (az login or managed identity through `jrhooks.azure`). A missing 002 object
is a named warning, not a crash. Secrets are never printed.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import time
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from typing import Any

STEP = "55_umkm_playbook"
OWNER = "008-rules-packs-compliance"
INFRA = Path(__file__).resolve().parents[2]
PLAYBOOK_DIR = INFRA / "data" / "playbook"
INSTRUCTIONS = INFRA / "data" / "foundry" / "jr-playbook-agent.instructions.md"
GUARDRAIL = INFRA / "data" / "foundry" / "guardrails" / "jr-guardrail.json"
CONTAINER = "playbooks"
KNOWLEDGE_SOURCE = "ks-playbooks"
KNOWLEDGE_BASE = "kb-umkm-playbook"
CONNECTION = "jr-kb-playbook-mcp"
AGENT = "jr-playbook-agent"
SERVER_LABEL = "kb_umkm_playbook"
KB_TOOL = "knowledge_base_retrieve"
SEARCH_API = "2026-08-01-preview"
AGENT_API = "v1"
CONNECTION_API = "2025-10-01-preview"
BLOB_VERSION = "2023-11-03"
SEARCH_SCOPE = "https://search.azure.com/.default"
STORAGE_SCOPE = "https://storage.azure.com/.default"
AI_SCOPE = "https://ai.azure.com/.default"
MODELS = ("chat", "kb-model")
KB_EXPECTED = {"maxRuntimeInSeconds": 30, "maxOutputDocuments": 8, "maxOutputSizeInTokens": 6000}
INDEXER_TIMEOUT = 600.0
RULE_TAG = re.compile(r"^\s{0,3}#{1,6}\s+.+?\[(?P<ids>[A-Z0-9][A-Z0-9 ,;-]*)\]\s*$", re.M)

Http = Callable[..., Any]


# Pure helpers (unit tested without Azure) ---------------------------------------------------


def playbook_files(root: Path = PLAYBOOK_DIR) -> list[tuple[str, Path]]:
    """(blob name, local path): every `umkm/*.md` plus the manifest as `umkm/manifest.json`."""
    files = [(f"umkm/{p.name}", p) for p in sorted((root / "umkm").glob("*.md"))]
    manifest = root / "manifest.json"
    if manifest.exists():
        files.append(("umkm/manifest.json", manifest))
    return files


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def find_indexer(knowledge_source: Mapping[str, Any], indexer_names: Iterable[str]) -> str | None:
    """Name of the indexer Search generated for the knowledge source."""
    for params in knowledge_source.values():
        if isinstance(params, Mapping):
            created = params.get("createdResources") or {}
            if isinstance(created, Mapping) and created.get("indexer"):
                return str(created["indexer"])
    names = sorted(indexer_names)
    for name in names:
        if name.startswith(KNOWLEDGE_SOURCE):
            return name
    return None


def indexer_done(status: Mapping[str, Any], started_after: str) -> tuple[bool, str | None]:
    """(finished, problem). `started_after` is an ISO time before the run was requested."""
    last = status.get("lastResult") or {}
    state = str(last.get("status") or "")
    start = str(last.get("startTime") or "")
    if not start or start < started_after or state in {"inProgress", "reset", ""}:
        return False, None
    failed = int(last.get("itemsFailed") or last.get("failedItemCount") or 0)
    if state != "success":
        return True, f"indexer status {state}"
    if failed:
        return True, f"{failed} failed item(s)"
    return True, None


def kb_problems(kb: Mapping[str, Any]) -> list[str]:
    """Settings 008 relies on in the 002 knowledge base definition (FR-071)."""
    problems: list[str] = []
    if kb.get("outputMode") != "extractiveData":
        problems.append("outputMode is not extractiveData")
    effort = (kb.get("retrievalReasoningEffort") or {}).get("kind")
    if effort != "low":
        problems.append(f"default effort is {effort or 'unset'}, expected low")
    defaults = kb.get("retrieveDefaults") or {}
    for key, value in KB_EXPECTED.items():
        if defaults.get(key) != value:
            problems.append(f"retrieveDefaults.{key} is {defaults.get(key)}, expected {value}")
    return problems


def merge_filters(policy: Mapping[str, Any], fragment: Mapping[str, Any]) -> tuple[dict[str, Any], int]:
    """Add the fragment's content filters keyed by (name, source); never remove or change 002
    entries. Returns (properties to PUT, number of added filters)."""
    props = copy.deepcopy(dict(policy.get("properties") or {}))
    filters = list(props.get("contentFilters") or [])
    have = {(f.get("name"), f.get("source")) for f in filters}
    added = 0
    for wanted in fragment.get("contentFilters") or []:
        key = (wanted["name"], wanted["source"])
        if key not in have:
            filters.append(dict(wanted))
            have.add(key)
            added += 1
    props["contentFilters"] = filters
    return {k: v for k, v in props.items() if k != "type"}, added


def kb_tool(search_endpoint: str, connection_id: str) -> dict[str, Any]:
    return {
        "type": "mcp",
        "server_label": SERVER_LABEL,
        "server_url": f"{search_endpoint.rstrip('/')}/knowledgebases/{KNOWLEDGE_BASE}/mcp?api-version={SEARCH_API}",
        "project_connection_id": connection_id,
        "allowed_tools": [KB_TOOL],
        "require_approval": "never",
    }


def _is_kb_tool(tool: Mapping[str, Any]) -> bool:
    return tool.get("type") == "mcp" and (
        tool.get("server_label") == SERVER_LABEL or CONNECTION in str(tool.get("project_connection_id") or "")
    )


def desired_definition(
    current: Mapping[str, Any] | None,
    *,
    model: str,
    instructions: str,
    tool: Mapping[str, Any],
    rai_policy: str | None,
) -> dict[str, Any]:
    """Prompt agent definition: our instructions, model and KB tool, plus every tool other
    features attached (for example the 011 `jagarupa_campaigns` MCP tool, kept as is)."""
    others = [dict(t) for t in (current or {}).get("tools") or [] if not _is_kb_tool(t)]
    definition: dict[str, Any] = {
        "kind": "prompt",
        "model": model,
        "instructions": instructions,
        "tools": [dict(tool), *others],
    }
    if rai_policy:
        definition["rai_config"] = {"rai_policy_name": rai_policy}
    return definition


def same_definition(current: Mapping[str, Any] | None, desired: Mapping[str, Any]) -> bool:
    if not current:
        return False
    keys = ("kind", "model", "instructions", "tools", "rai_config")
    return all(_norm(current.get(k)) == _norm(desired.get(k)) for k in keys if k in desired)


def _norm(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {k: _norm(v) for k, v in value.items() if v is not None}
    if isinstance(value, list):
        return [_norm(v) for v in value]
    return value


def latest_definition(agent: Mapping[str, Any] | None) -> dict[str, Any] | None:
    if not agent:
        return None
    versions = agent.get("versions") or {}
    latest = versions.get("latest") if isinstance(versions, Mapping) else None
    definition = (latest or {}).get("definition") or agent.get("definition")
    return dict(definition) if isinstance(definition, Mapping) else None


def passage_rule_ids(response: Mapping[str, Any]) -> list[list[str]]:
    """Rule id tags of each extractive passage, in rank order."""
    out: list[list[str]] = []
    for message in response.get("response") or []:
        for part in (message or {}).get("content") or []:
            try:
                chunks = json.loads(part.get("text") or "[]")
            except (TypeError, ValueError):
                continue
            for chunk in chunks if isinstance(chunks, list) else []:
                text = str((chunk or {}).get("content") or "")
                ids = [i for m in RULE_TAG.finditer(text) for i in re.split(r"[\s,;]+", m.group("ids")) if i]
                out.append(ids)
    return out


def probe_hit(response: Mapping[str, Any], expected: Iterable[str], top_k: int = 3) -> bool:
    wanted = set(expected)
    return any(wanted & set(ids) for ids in passage_rule_ids(response)[:top_k])


# Azure calls ------------------------------------------------------------------------------


def _env(ctx: Any, key: str, default: str = "") -> str:
    getter = getattr(ctx, "get", None)
    if callable(getter) and not isinstance(ctx, dict):
        value = getter(key)
        if value:
            return str(value)
    if isinstance(ctx, dict) and ctx.get(key):
        return str(ctx[key])
    return os.environ.get(key, default)


def _result(status: str, summary: str, started: float, **extra: Any) -> dict[str, Any]:
    out = {"step": STEP, "owner": OWNER, "status": status, "summary": summary[:300]}
    out.update({k: v for k, v in extra.items() if v not in (None, "")})
    out["durationMs"] = int((time.monotonic() - started) * 1000)
    return out


def _json(resp: Any) -> dict[str, Any]:
    try:
        data = resp.json()
    except Exception:  # noqa: BLE001 - empty or non-JSON body
        return {}
    return data if isinstance(data, dict) else {}


class Missing(Exception):
    """A 002 object this step depends on does not exist."""


def upload_playbook(blob_endpoint: str, files: list[tuple[str, Path]]) -> int:
    import httpx

    from jrhooks.azure import token

    base = f"{blob_endpoint.rstrip('/')}/{CONTAINER}"
    changed = 0
    for name, path in files:
        digest = sha256(path)
        headers = {"Authorization": f"Bearer {token(STORAGE_SCOPE)}", "x-ms-version": BLOB_VERSION}
        head = httpx.head(f"{base}/{name}", headers=headers, timeout=60)
        if head.status_code == 404 and name == files[0][0]:
            probe = httpx.get(f"{base}?restype=container", headers=headers, timeout=60)
            if probe.status_code == 404:
                raise Missing(f"container {CONTAINER}")
        if head.status_code in (401, 403):
            raise PermissionError("blob")
        if head.status_code == 200 and head.headers.get("x-ms-meta-sha256") == digest:
            continue
        content_type = "application/json" if name.endswith(".json") else "text/markdown; charset=utf-8"
        put = httpx.put(
            f"{base}/{name}",
            headers={
                **headers,
                "x-ms-blob-type": "BlockBlob",
                "x-ms-meta-sha256": digest,
                "x-ms-blob-content-type": content_type,
                "Content-Type": content_type,
            },
            content=path.read_bytes(),
            timeout=120,
        )
        if put.status_code in (401, 403):
            raise PermissionError("blob")
        put.raise_for_status()
        changed += 1
    return changed


def run_indexer(search: str, http: Http, sleep: Callable[[float], None] = time.sleep) -> str | None:
    """Run the `ks-playbooks` indexer and wait; returns a problem string or None."""
    ks = http("GET", f"{search}/knowledgesources/{KNOWLEDGE_SOURCE}?api-version={SEARCH_API}", SEARCH_SCOPE)
    if ks.status_code == 404:
        raise Missing(f"knowledge source {KNOWLEDGE_SOURCE}")
    listed = http("GET", f"{search}/indexers?api-version={SEARCH_API}&$select=name", SEARCH_SCOPE)
    names = [i.get("name", "") for i in _json(listed).get("value", [])]
    name = find_indexer(_json(ks), names)
    if name is None:
        raise Missing(f"indexer of {KNOWLEDGE_SOURCE}")
    started_after = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() - 5))
    resp = http("POST", f"{search}/indexers/{name}/run?api-version={SEARCH_API}", SEARCH_SCOPE, ok_statuses=(409,))
    if resp.status_code >= 400 and resp.status_code != 409:
        return f"indexer run HTTP {resp.status_code}"
    deadline = time.monotonic() + INDEXER_TIMEOUT
    while time.monotonic() < deadline:
        status = http("GET", f"{search}/indexers/{name}/status?api-version={SEARCH_API}", SEARCH_SCOPE)
        done, problem = indexer_done(_json(status), started_after)
        if done:
            return problem
        sleep(10)
    return "indexer did not finish in 10 minutes"


def ensure_guardrail(account: str) -> tuple[int, str | None, str]:
    """(filters added, problem, policy ARM id)."""
    from jrhooks.azure import arm
    from jrhooks.steps._common import RG_PATH

    fragment = json.loads(GUARDRAIL.read_text(encoding="utf-8"))
    path = f"{RG_PATH}/providers/Microsoft.CognitiveServices/accounts/{account}/raiPolicies/{fragment['policy']}"
    resp = arm("GET", path, fragment["apiVersion"])
    if resp.status_code == 404:
        return 0, "jr-guardrail missing (002)", path
    if resp.status_code >= 400:
        return 0, f"jr-guardrail GET HTTP {resp.status_code}", path
    props, added = merge_filters(_json(resp), fragment)
    if not added:
        return 0, None, path
    put = arm("PUT", path, fragment["apiVersion"], {"properties": props})
    if put.status_code >= 400:
        return 0, f"tool controls not accepted (HTTP {put.status_code})", path
    return added, None, path


def ensure_agent(ctx: Any, http: Http, rai_policy: str | None) -> tuple[str, bool, str | None]:
    """(model used, changed, fallback). Raises Missing when the connection does not exist."""
    from jrhooks.azure import arm

    project_endpoint = _env(ctx, "AZURE_AI_PROJECT_ENDPOINT").rstrip("/")
    project_id = _env(ctx, "AZURE_AI_PROJECT_ID")
    search = _env(ctx, "AZURE_SEARCH_ENDPOINT")
    connection_id = CONNECTION
    if project_id:
        conn = arm("GET", f"{project_id}/connections/{CONNECTION}", CONNECTION_API)
        if conn.status_code == 404:
            raise Missing(f"connection {CONNECTION}")
        connection_id = _json(conn).get("id") or f"{project_id}/connections/{CONNECTION}"
    url = f"{project_endpoint}/agents/{AGENT}?api-version={AGENT_API}"
    current = http("GET", url, AI_SCOPE)
    existing = latest_definition(_json(current)) if current.status_code == 200 else None
    instructions = INSTRUCTIONS.read_text(encoding="utf-8")
    tool = kb_tool(search, connection_id)
    last_error = None
    for index, model in enumerate(MODELS):
        desired = desired_definition(
            existing, model=model, instructions=instructions, tool=tool, rai_policy=rai_policy
        )
        fallback = "agent-on-kb-model" if index else None
        if same_definition(existing, desired):
            return model, False, fallback
        resp = http(
            "POST",
            f"{project_endpoint}/agents/{AGENT}/versions?api-version={AGENT_API}",
            AI_SCOPE,
            json_body={"definition": desired, "description": "JagaRupa Tanya aturan (008)"},
        )
        if resp.status_code < 400:
            return model, True, fallback
        last_error = f"agent version HTTP {resp.status_code}"
        if resp.status_code not in (400, 404, 422):
            break
    raise RuntimeError(last_error or "agent not created")


def run_probes(search: str, http: Http) -> tuple[int, int]:
    import yaml

    data = yaml.safe_load((PLAYBOOK_DIR / "probes.yaml").read_text(encoding="utf-8")) or {}
    top_k = int(data.get("topK") or 3)
    probes = data.get("probes") or []
    hits = 0
    for probe in probes:
        body = {
            "messages": [{"role": "user", "content": [{"type": "text", "text": probe["question"]}]}],
            "retrievalReasoningEffort": {"kind": "low"},
            "outputMode": "extractiveData",
        }
        resp = http(
            "POST", f"{search}/knowledgebases/{KNOWLEDGE_BASE}/retrieve?api-version={SEARCH_API}", SEARCH_SCOPE,
            json_body=body,
        )
        if resp.status_code < 400 and probe_hit(_json(resp), probe.get("expectedRuleIds") or [], top_k):
            hits += 1
    return hits, len(probes)


def _set_env(key: str, value: str) -> None:
    os.environ[key] = value
    try:
        from jrhooks.context import azd_env_set

        azd_env_set(key, value)
    except Exception:  # noqa: BLE001 - azd missing (tests, manual runs); the value stays in env
        pass


def run(ctx: Any = None, http: Http | None = None) -> dict[str, Any]:
    started = time.monotonic()
    search = _env(ctx, "AZURE_SEARCH_ENDPOINT").rstrip("/")
    blob = _env(ctx, "AZURE_STORAGE_BLOB_ENDPOINT")
    project = _env(ctx, "AZURE_AI_PROJECT_ENDPOINT")
    if not (search and blob and project):
        return _result("skip", "search, blob or Foundry project endpoint not set", started)
    if ctx is not None and getattr(ctx, "role_assignments_deployed", True) is False:
        return _result(
            "skip",
            "waiting for role assignments (Search cannot read playbooks yet)",
            started,
            resource=AGENT,
            missingRole="Storage Blob Data Contributor for the operator on container playbooks",
        )
    if http is None:
        from jrhooks.azure import request as http
    warnings: list[str] = []
    changes = 0
    fallback: str | None = None

    try:
        changes += upload_playbook(blob, playbook_files())
    except Missing as exc:
        return _result("warn", f"002 object missing: {exc}; run 002 provisioning first", started, resource=CONTAINER)
    except PermissionError:
        return _result(
            "fail", "not authorized to write blobs", started, resource=CONTAINER,
            missingRole="Storage Blob Data Contributor on container playbooks",
        )

    try:
        problem = run_indexer(search, http)
        if problem:
            warnings.append(f"ks-playbooks: {problem}")
    except Missing as exc:
        warnings.append(f"002 object missing: {exc}")

    kb = http("GET", f"{search}/knowledgebases/{KNOWLEDGE_BASE}?api-version={SEARCH_API}", SEARCH_SCOPE)
    if kb.status_code == 404:
        warnings.append(f"002 object missing: knowledge base {KNOWLEDGE_BASE}")
    elif kb.status_code < 400:
        warnings.extend(f"{KNOWLEDGE_BASE} {p}" for p in kb_problems(_json(kb)))
        if (_json(kb).get("retrievalReasoningEffort") or {}).get("kind") != "low":
            fallback = "ga_minimal"

    rai_policy: str | None = None
    account = _env(ctx, "AZURE_AI_ACCOUNT_NAME")
    if account:
        added, problem, rai_policy = ensure_guardrail(account)
        changes += added
        if problem:
            warnings.append(problem)
            if "missing" in problem:
                rai_policy = None

    try:
        model, changed, agent_fallback = ensure_agent(ctx, http, rai_policy)
        changes += int(changed)
        fallback = agent_fallback or fallback
        _set_env("PLAYBOOK_AGENT_MODEL", model)
    except Missing as exc:
        warnings.append(f"002 object missing: {exc}; Tanya aturan runs in direct mode")
    except RuntimeError as exc:
        warnings.append(f"{AGENT}: {exc}; Tanya aturan runs in direct mode")

    try:
        hits, total = run_probes(search, http)
        if total and hits < total - 1:
            warnings.append(f"probes {hits}/{total}")
    except Exception as exc:  # noqa: BLE001 - probes never block provisioning (FR-084)
        warnings.append(f"probes not run: {type(exc).__name__}")
        hits = total = 0

    summary = f"playbook uploaded, {AGENT} ready, probes {hits}/{total}"
    if warnings:
        return _result(
            "warn", summary + "; " + "; ".join(warnings), started,
            resource=AGENT, changes=changes, fallbackApplied=fallback,
        )
    return _result("pass", summary, started, resource=AGENT, changes=changes, fallbackApplied=fallback)


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
