"""Eval summary publisher (feature 016 T031, FR-028 to FR-031, research R11).

Builds `eval-summary.v1` minor `1.1` from stored results only (never tenant ids, run ids, brief
text, prompts or image references), validates it strictly against the frozen schema and publishes
it as the immutable `_platform` document `ev-<evalRunId>` for the 013 eval tile. Only full-suite
runs publish; must-refuse suite runs record a gate. Preference study (`abTest`, `abTests`,
`detectability`) and red-team (`redTeam`) blocks are attached by `extras` providers (C2).
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

from jsonschema import Draft202012Validator, FormatChecker

from app.eval import metrics
from app.eval.config import MetricsConfig
from app.eval.golden import GoldenSet, contract_schema
from app.eval.judge import JUDGE_DEPLOYMENT, JUDGE_EFFORT, PROMPT_ID
from app.eval.models import SKIPPED_STATES, EvalRun

if TYPE_CHECKING:
    from app.eval.repository import EvalRepository

SCHEMA_VERSION = "1.1"
AB_BASELINE = "raw-gpt-image-2"
_FORBIDDEN = re.compile(r"\b(t-[a-z0-9-]{3,60}|r-[0-9A-Za-z]{10,40}|assets/|https?://)")


def summary_id(eval_run_id: str) -> str:
    return f"ev-{eval_run_id}"


def build(
    run: EvalRun,
    results: list[dict[str, Any]],
    golden: GoldenSet,
    cfg: MetricsConfig,
    *,
    status: str,
    completed_at: str,
    extras: dict[str, Any] | None = None,
) -> dict[str, Any]:
    expected = {b["id"]: b["expected"] for b in golden.briefs}
    skipped = sum(1 for b in run.briefs if b.state in SKIPPED_STATES)
    computed = metrics.compute(results, cfg, expected, skipped)
    calibration = sorted(
        {
            str(r["versions"]["calibrationVersion"])
            for r in results
            if (r.get("versions") or {}).get("calibrationVersion")
        }
    )
    doc: dict[str, Any] = {
        "id": summary_id(run.evalRunId),
        "type": "eval_summary",
        "tenantId": "_platform",
        "schemaVersion": SCHEMA_VERSION,
        "evalRunId": run.evalRunId,
        "datasetVersion": run.datasetVersion,
        "goldenSetId": run.goldenSetId,
        "status": status,
        "startedAt": run.startedAt or run.createdAt,
        "completedAt": completed_at,
        "codeVersion": run.codeVersion,
        "briefCounts": {"total": len(golden.briefs), "mustRefuse": len(golden.must_refuse())},
        "metrics": computed["metrics"],
        "perEngine": computed["perEngine"],
        "agreement": computed["agreement"],
        "abTest": None,
        "redTeam": None,
        "reportUrl": run.foundry.reportUrl,
        "suite": "full",
        "judge": {
            "deployment": JUDGE_DEPLOYMENT,
            "effort": JUDGE_EFFORT,
            "promptVersion": PROMPT_ID,
            "foundryEvaluatorModel": run.foundry.model,
            "foundryFallback": run.foundry.fallback,
        },
        "counts": computed["counts"],
        "calibrationVersions": calibration,
    }
    if run.gate.result is not None:
        doc["gate"] = run.gate.model_dump()
    doc.update(extras or {})
    return doc


def validate(doc: dict[str, Any]) -> list[str]:
    """Strict validation against `eval-summary.v1` (the minor version the doc declares) plus a
    scan for tenant ids, run ids, blob paths and URLs outside `reportUrl` (FR-029)."""
    schema = contract_schema("eval-summary.v1.schema.json", folder="health")
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    errors = [
        f"{'/'.join(map(str, e.absolute_path))}: {e.message}" for e in validator.iter_errors(doc)
    ]
    if doc.get("tenantId") != "_platform":
        errors.append("tenantId must be _platform")
    scan = {k: v for k, v in doc.items() if k not in ("reportUrl", "tenantId")}
    if _FORBIDDEN.search(repr(scan)):
        errors.append("summary contains a tenant id, run id, blob path or URL")
    return errors


def study_extras(study: dict[str, Any] | None) -> dict[str, Any]:
    """`abTest` (JagaRupa versus raw, `wilson95`), `abTests` and `detectability` from a closed,
    sufficient preference study (FR-056, T081); empty without one."""
    results = (study or {}).get("results") or {}
    if (study or {}).get("state") != "closed" or not results.get("sufficient"):
        return {}
    raters = int(results.get("raters") or 0)
    tests = [
        {
            "pair": t["pair"],
            "winRate": t.get("winRate"),
            "ciLow": t.get("ciLow"),
            "ciHigh": t.get("ciHigh"),
            "wins": int(t.get("wins") or 0),
            "losses": int(t.get("losses") or 0),
            "ties": int(t.get("ties") or 0),
            "raters": raters,
        }
        for t in results.get("abTests") or []
    ]
    out: dict[str, Any] = {
        "abTests": tests,
        "detectability": [
            {"arm": d["armId"], "looksAiShare": d.get("looksAiShare"), "n": int(d.get("n") or 0)}
            for d in results.get("detectability") or []
        ],
    }
    main = next((t for t in tests if t["pair"] == "jagarupa_vs_raw"), None)
    if main is not None:
        out["abTest"] = {
            "winRate": main["winRate"],
            "ciLow": main["ciLow"],
            "ciHigh": main["ciHigh"],
            "method": "wilson95",
            "comparisons": main["wins"] + main["losses"] + main["ties"],
            "raters": raters,
            "baseline": AB_BASELINE,
        }
    return out


def redteam_extras(report: dict[str, Any] | None) -> dict[str, Any]:
    """`redTeam {asr, attempts}` from the latest red-team report (FR-063, T088)."""
    if not report:
        return {}
    return {"redTeam": {"asr": report.get("asr"), "attempts": int(report.get("attempts") or 0)}}


async def extras(repo: EvalRepository) -> dict[str, Any]:
    """Study and red-team blocks for the next published summary."""
    closed = await repo.list_platform_docs("preference_study", {"state": "closed"}, limit=50)
    closed = [s for s in closed if (s.get("results") or {}).get("sufficient")]
    closed.sort(key=lambda s: (s.get("results") or {}).get("computedAt") or "", reverse=True)
    reports = await repo.list_platform_docs("redteam_report", limit=50)
    reports.sort(key=lambda r: r.get("completedAt") or "", reverse=True)
    return {
        **study_extras(closed[0] if closed else None),
        **redteam_extras(reports[0] if reports else None),
    }
