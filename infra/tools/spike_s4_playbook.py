"""Spike S4 check for the UMKM playbook (008 T066, research R22, FR-084). Manual, against `dev`.

    uv run --project infra/hooks python infra/tools/spike_s4_playbook.py [--json]

Needs `az login` (or a managed identity) with Search Index Data Reader on `srch-jr-*` and Azure AI
User on the Foundry project, and the azd env values `AZURE_SEARCH_ENDPOINT` and
`AZURE_AI_PROJECT_ENDPOINT` (read from `azd env get-values` or the process environment).

Checks:
  (a) `kb-umkm-playbook` retrieve at effort `low` (Search calling `kb-model` across regions),
  (b) retrieve at effort `minimal` (no model),
  (c) `jr-playbook-agent` in the East US 2 project calling the knowledge base MCP endpoint,
  (d) the probe set `infra/data/playbook/probes.yaml` (6 in scope with the rule id expected among
      the top 3 passages, 3 out of scope) through retrieval.
Each failure maps to a documented fallback: (a) fails -> `ga_minimal` (api `retrieve` falls back
to `minimal`); agent creation on `chat` rejected -> agent on `kb-model` (step 55 does it);
(c) fails -> "Tanya aturan" direct mode only. Record the outcome in `.agent/memory` and the S4 row
of `docs/deployment/01-overview.md`. Nothing is written by this script; it prints a summary.
"""

from __future__ import annotations

import importlib.util
import json
import sys
import time
from pathlib import Path
from typing import Any

INFRA = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(INFRA / "hooks"))

from jrhooks import context  # noqa: E402
from jrhooks.azure import request  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "jr_ext_55_umkm_playbook", INFRA / "hooks" / "postprovision.d" / "55-umkm-playbook.py"
)
step = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(step)  # type: ignore[union-attr]

AI_SCOPE = "https://ai.azure.com/.default"


def retrieve(search: str, question: str, effort: str) -> tuple[bool, dict[str, Any], int]:
    if effort == "minimal":
        body = {
            "intents": [{"type": "semantic", "search": question}],
            "retrievalReasoningEffort": {"kind": "minimal"},
            "outputMode": "extractiveData",
        }
    else:
        body = {
            "messages": [{"role": "user", "content": [{"type": "text", "text": question}]}],
            "retrievalReasoningEffort": {"kind": effort},
            "outputMode": "extractiveData",
        }
    started = time.monotonic()
    resp = request(
        "POST",
        f"{search}/knowledgebases/{step.KNOWLEDGE_BASE}/retrieve?api-version={step.SEARCH_API}",
        step.SEARCH_SCOPE,
        json_body=body,
        attempts=2,
    )
    ms = int((time.monotonic() - started) * 1000)
    ok = resp.status_code < 400
    return ok, (resp.json() if ok else {"status": resp.status_code, "error": resp.text[:200]}), ms


def ask_agent(project: str, question: str) -> tuple[bool, dict[str, Any], int]:
    started = time.monotonic()
    resp = request(
        "POST",
        f"{project.rstrip('/')}/openai/v1/responses",
        AI_SCOPE,
        json_body={
            "input": question,
            "store": False,
            "agent_reference": {"type": "agent_reference", "name": step.AGENT},
        },
        attempts=2,
    )
    ms = int((time.monotonic() - started) * 1000)
    if resp.status_code >= 400:
        return False, {"status": resp.status_code, "error": resp.text[:200]}, ms
    data = resp.json()
    output = data.get("output") or []
    tools = [o.get("name") for o in output if o.get("type") == "mcp_call"]
    approvals = [o.get("name") for o in output if o.get("type") == "mcp_approval_request"]
    text = "".join(
        c.get("text", "")
        for o in output
        if o.get("type") == "message"
        for c in o.get("content") or []
    )
    return True, {"model": data.get("model"), "tools": tools, "approvals": approvals, "chars": len(text)}, ms


def main(argv: list[str]) -> int:
    ctx = context.load()
    search = ctx.get("AZURE_SEARCH_ENDPOINT").rstrip("/")
    project = ctx.get("AZURE_AI_PROJECT_ENDPOINT")
    if not search or not project:
        print("AZURE_SEARCH_ENDPOINT and AZURE_AI_PROJECT_ENDPOINT are required (azd env get-values)")
        return 2
    import yaml

    probes = yaml.safe_load((step.PLAYBOOK_DIR / "probes.yaml").read_text(encoding="utf-8"))
    first = probes["probes"][0]["question"]
    report: dict[str, Any] = {"fallbacks": []}

    ok_low, _, ms_low = retrieve(search, first, "low")
    report["a_low"] = {"ok": ok_low, "ms": ms_low}
    ok_min, _, ms_min = retrieve(search, first, "minimal")
    report["b_minimal"] = {"ok": ok_min, "ms": ms_min}
    if not ok_low:
        report["fallbacks"].append("ga_minimal" if ok_min else "playbook unavailable")

    ok_agent, agent, ms_agent = ask_agent(project, first)
    report["c_agent"] = {"ok": ok_agent, "ms": ms_agent, **agent}
    if not ok_agent or step.KB_TOOL not in (agent.get("tools") or []):
        report["fallbacks"].append("direct mode only")
    elif "gpt-5.6" in str(agent.get("model")):
        report["fallbacks"].append("agent on kb-model")

    effort = "low" if ok_low else "minimal"
    top_k = int(probes.get("topK") or 3)
    hits = []
    for probe in probes["probes"]:
        ok, data, ms = retrieve(search, probe["question"], effort)
        hits.append(
            {"id": probe["id"], "hit": ok and step.probe_hit(data, probe["expectedRuleIds"], top_k), "ms": ms}
        )
    oos = []
    for probe in probes.get("outOfScope") or []:
        ok, data, _ = retrieve(search, probe["question"], effort)
        tagged = [ids for ids in step.passage_rule_ids(data)[:top_k] if ids] if ok else []
        oos.append({"id": probe["id"], "taggedPassagesTop3": len(tagged)})
    report["d_probes"] = {
        "effort": effort,
        "inScopeHits": sum(1 for h in hits if h["hit"]),
        "inScope": len(hits),
        "items": hits,
        "outOfScope": oos,
    }

    if "--json" in argv:
        print(json.dumps(report, indent=2))
    else:
        d = report["d_probes"]
        print("S4 playbook spike")
        print(f"  (a) retrieve low      ok={ok_low} {ms_low} ms")
        print(f"  (b) retrieve minimal  ok={ok_min} {ms_min} ms")
        print(f"  (c) agent via MCP     ok={ok_agent} {ms_agent} ms tools={agent.get('tools')}")
        print(f"  (d) probes {d['inScopeHits']}/{d['inScope']} at {effort}; out of scope {d['outOfScope']}")
        print(f"  fallbacks: {', '.join(report['fallbacks']) or 'none'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
