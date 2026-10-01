"""Asset audit record builder (T022, FR-037 to FR-041, research R9).

Builds one self-contained `asset-audit-record.v1` per approved composed asset by copying values
(not references) from the 006 run, result and run audit, 005 generations, 003 library assets,
007 verdicts, 008 snapshot and confirmations, 009 composed asset and lineage, and the request
decisions. Personal data is limited to person id, display name and role. The record is validated
against the frozen schema before it is sealed.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

from app.audit.retention import audit_config

ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATHS = (
    ROOT.parent.parent / "contracts" / "audit" / "asset-audit-record.v1.schema.json",
    ROOT / "contracts" / "audit" / "asset-audit-record.v1.schema.json",
)
RULE_STAGES = ("precheck", "copy", "in_loop", "final")
EFFORTS = ("low", "medium", "high", "xhigh")
SEVERITIES = ("BLOCKER", "MAJOR", "MINOR", "INFO")
OUTCOMES = ("passed", "needs_review", "partial")
_TRACE_ID = re.compile(r"^[0-9a-f]{32}$")


@lru_cache
def record_schema() -> dict[str, Any] | None:
    for path in SCHEMA_PATHS:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    return None


def validate_record(record: dict[str, Any]) -> None:
    schema = record_schema()
    if schema is None:
        return
    errors = sorted(
        Draft202012Validator(schema, format_checker=FormatChecker()).iter_errors(record),
        key=lambda e: list(e.path),
    )
    if errors:
        first = errors[0]
        path = "/".join(str(p) for p in first.path)
        raise ValueError(f"asset audit record invalid at {path}: {first.message}")


@dataclass
class SealInputs:
    tenant_id: str
    tenant_name: str
    request: dict[str, Any]
    decisions: list[dict[str, Any]]
    round: int
    run: dict[str, Any]
    result: dict[str, Any]
    asset: dict[str, Any]
    final_verdict: dict[str, Any] | None
    in_loop: list[dict[str, Any]] = field(default_factory=list)
    confirmations: list[dict[str, Any]] = field(default_factory=list)
    confirmer_names: dict[str, str] = field(default_factory=dict)
    library_assets: list[dict[str, Any]] = field(default_factory=list)
    brand: dict[str, Any] = field(default_factory=dict)
    rules_snapshot: dict[str, Any] | None = None
    copy_findings: list[dict[str, Any]] = field(default_factory=list)
    rules_findings: list[dict[str, Any]] = field(default_factory=list)
    acknowledgements: dict[str, dict[str, Any]] = field(default_factory=dict)
    approved_at: str = ""


def _int(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _enum(value: Any, allowed: tuple[Any, ...], default: Any = None) -> Any:
    return value if value in allowed else default


def _str(value: Any, limit: int) -> str:
    return str(value or "")[:limit]


def _pack(ref: str) -> dict[str, Any] | None:
    pack_id, _, version = str(ref).partition("@")
    try:
        number = int(version)
    except ValueError:
        return None
    return {"packId": pack_id[:80], "version": max(1, number)} if pack_id else None


def _finding(raw: dict[str, Any], stage: str, source: str, fp: str | None) -> dict[str, Any]:
    out: dict[str, Any] = {
        "ruleId": _str(raw.get("ruleId"), 40),
        "severity": raw.get("severity") if raw.get("severity") in SEVERITIES else "INFO",
        "stage": stage,
        "source": source,
    }
    for key, limit in (("messageKey", 128), ("evidence", 300), ("evidenceRef", 512)):
        if raw.get(key):
            out[key] = _str(raw[key], limit)
    region = raw.get("region")
    if isinstance(region, list) and len(region) <= 4:
        out["region"] = region
    if isinstance(raw.get("verified"), bool):
        out["verified"] = raw["verified"]
    if raw.get("packId"):
        out["packId"] = _str(raw["packId"], 80)
    if isinstance(raw.get("packVersion"), int) and raw["packVersion"] >= 1:
        out["packVersion"] = raw["packVersion"]
    if fp:
        out["fingerprint"] = fp
    return out


def _models(run_audit: dict[str, Any]) -> list[dict[str, Any]]:
    by_deployment = audit_config().get("modelsByDeployment") or {}
    seen: dict[tuple[str, str], dict[str, Any]] = {}
    for call in run_audit.get("models") or []:
        if call.get("failed") or not call.get("deployment"):
            continue
        key = (str(call.get("role")), str(call["deployment"]))
        effort = call.get("effort")
        seen.setdefault(
            key,
            {
                "role": _str(call.get("role"), 40),
                "deployment": _str(call["deployment"], 60),
                "model": _str(by_deployment.get(call["deployment"], call["deployment"]), 60),
                "version": None,
                "reasoningEffort": effort if effort in EFFORTS else None,
            },
        )
    return list(seen.values())[:12]


def _verified(item: dict[str, Any]) -> dict[str, Any]:
    return {"verified": item["verified"]} if isinstance(item.get("verified"), bool) else {}


def build_record(record_id: str, src: SealInputs) -> dict[str, Any]:
    """The record body without its `chain` block (added from the stored chain fields)."""
    from app.approval.eligibility import fingerprint

    run = src.run
    result = src.result
    request = src.request
    run_audit = request.get("runAudit") or {}
    asset = src.asset
    file = asset.get("file") or {}
    campaign = run.get("campaign") or {}
    image = run.get("image") or {}
    final = src.final_verdict or {}
    body = final.get("verdict") or {}
    versions = final.get("versions") or {}

    final_findings = [
        _finding(f, "final", "guardian", fingerprint(f, "final", asset["id"]))
        for f in body.get("findings") or []
    ] + [
        _finding(f, "final", "rules", fingerprint(f, "final", asset["id"]))
        for f in final.get("rulesFindings") or []
    ]
    run_findings = [
        _finding(f, "copy", "copy", fingerprint(f, "copy", None)) for f in src.copy_findings
    ]
    seen = {f.get("fingerprint") for f in run_findings}
    for item in src.rules_findings:
        raw = item.get("finding") or {}
        stage = item.get("stage") if item.get("stage") in RULE_STAGES else "final"
        fp = raw.get("fingerprint")
        if fp in seen:
            continue
        seen.add(fp)
        run_findings.append(_finding(raw, stage, "rules", fp))
    run_findings = run_findings[:200]
    gates = [
        {"gateId": _str(g.get("gateId") or g.get("id"), 40), "status": g.get("status")}
        for g in (body.get("gates") or final.get("gates") or [])
        if g.get("status") in ("pass", "fail", "delegated", "not_evaluated", "satisfied")
    ][:100]
    in_loop = [
        {
            "loop": int(v.get("loop") or 0),
            "verdict": v.get("verdict")
            if v.get("verdict") in ("pass", "refine", "fail", "not_evaluated")
            else "not_evaluated",
            "score": v.get("score") if isinstance(v.get("score"), int) else None,
            "slopScore": v.get("slopScore") if isinstance(v.get("slopScore"), int) else None,
        }
        for v in src.in_loop
    ][-4:]

    packs = []
    raw_snapshot = src.rules_snapshot or {}
    rules_snapshot = dict(raw_snapshot.get("summary") or raw_snapshot)
    for pack in rules_snapshot.get("packs") or []:
        if pack.get("packId") and isinstance(pack.get("version"), int):
            packs.append(
                {
                    "packId": _str(pack["packId"], 80),
                    "version": max(1, int(pack["version"])),
                    **(
                        {"verified": pack["verified"]}
                        if isinstance(pack.get("verified"), bool)
                        else {}
                    ),
                }
            )
    if not packs:
        packs = [p for p in (_pack(r) for r in run_audit.get("rulesPacks") or []) if p]
    rubric = str(run_audit.get("rubric") or "")
    rubric_id, _, rubric_version = rubric.partition("@")
    catalog_version = (asset.get("versions") or {}).get("catalogVersion")
    group = asset.get("versions") or {}

    clearances = []
    for c in src.confirmations:
        if c.get("severity") != "MAJOR":
            continue
        clearances.append(
            {
                "confirmationId": c.get("confirmationId") or c.get("id"),
                "kind": "confirmation",
                "ruleId": _str(c.get("ruleId"), 40),
                "packId": _str(c.get("packId") or "unknown/unverified", 80),
                "packVersion": max(1, int(c.get("packVersion") or 1)),
                "severity": "MAJOR",
                "stage": c.get("stage") if c.get("stage") in RULE_STAGES else "final",
                "fingerprint": c.get("findingFingerprint"),
                "reasonId": _str(c.get("reasonId"), 42),
                "reasonText": c.get("reasonText"),
                "confirmedBy": _str(c.get("confirmedBy"), 80),
                "confirmedByName": _str(
                    src.confirmer_names.get(str(c.get("confirmedBy"))) or c.get("confirmedBy"), 120
                ),
                "confirmedRole": "owner",
                "confirmedAt": c.get("confirmedAt"),
                "status": "final",
                **_verified(c),
            }
        )

    ack = src.acknowledgements.get(asset["id"]) or {}
    safety = asset.get("safety") or {}
    worst = int(safety.get("worstSeverity") or 0)
    lineage = asset.get("lineage") or {}
    metadata = asset.get("metadata") or {}
    source_type = metadata.get("digitalSourceType")
    if source_type not in ("compositeSynthetic", "trainedAlgorithmicMedia", "none"):
        source_type = "none"
    cost = run_audit.get("cost") or {}
    credits = run.get("credits") or {}
    outcome = result.get("outcome")
    brand = src.brand
    record: dict[str, Any] = {
        "schemaVersion": 1,
        "recordId": record_id,
        "sealedAt": src.approved_at,
        "tenant": {"tenantId": src.tenant_id, "name": _str(src.tenant_name, 120)},
        "brand": {
            "brandId": _str(brand.get("brandId") or request.get("brandId") or "unknown", 60),
            "name": _str(brand.get("name") or brand.get("brandId") or "unknown", 120),
            "kitVersion": brand.get("kitVersion")
            if isinstance(brand.get("kitVersion"), int)
            else None,
        },
        "request": {
            "approvalId": request["id"],
            "rounds": max(1, src.round),
            "finalState": "approved",
            "policySteps": list(
                (request.get("policy") or {}).get("steps") or ["seller_export_approval"]
            ),
            "workflowVersion": int((request.get("policy") or {}).get("workflowVersion") or 1),
            "revisionOf": request.get("revisionOf"),
        },
        "decisions": [
            {
                "action": _str(d.get("action"), 20),
                "actorId": _str(d.get("actorId"), 80),
                "actorName": _str(d.get("actorName") or d.get("actorId"), 120),
                "actorRole": d.get("actorRole")
                if d.get("actorRole") in ("owner", "system")
                else "owner",
                "at": d.get("at"),
                "round": int(d.get("round") or 0),
                "comment": d.get("comment"),
                "reasonChips": list(d.get("reasonChips") or [])[:10],
                "note": d.get("note"),
                "demo": bool(d.get("demo", False)),
                **(
                    {
                        "method": d.get("method"),
                        "exportTargets": list(d.get("exportTargets") or [])[:20],
                    }
                    if d.get("method")
                    else {}
                ),
            }
            for d in src.decisions
        ][:200],
        "run": {
            "runId": run["id"],
            "resultId": result.get("resultId") or result.get("id"),
            "candidateId": result.get("candidateId"),
            "pickedCandidateId": result.get("pickedCandidateId"),
            "startedBy": _str(run.get("requestedBy"), 80),
            "startedAt": run.get("startedAt") or run.get("createdAt"),
            **({"endedAt": run["endedAt"]} if run.get("endedAt") else {}),
            "outcome": outcome if outcome in OUTCOMES else "needs_review",
            "loopsUsed": int(result.get("loopsUsed") or 0),
            "loopCap": max(1, int(result.get("loopCap") or 1)),
            **({"traceId": run["traceId"]} if _TRACE_ID.match(run.get("traceId") or "") else {}),
        },
        "brief": {
            "campaignBrief": dict(run.get("input") or {}),
            "structuredBrief": dict(campaign.get("structuredBrief") or {}),
        },
        "libraryAssets": src.library_assets[:30],
        "rules": {
            "packs": packs[:40],
            "rulesFingerprint": _str(
                rules_snapshot.get("fingerprint")
                or rules_snapshot.get("rulesFingerprint")
                or "none",
                80,
            ),
            "channelCatalogVersion": str(catalog_version) if catalog_version is not None else None,
            "packGroups": (
                [{"groupId": _str(group["groupId"], 60), "version": str(group.get("groupVersion"))}]
                if group.get("groupId")
                else []
            ),
            "rubricId": rubric_id[:60] or versions.get("rubricId"),
            "rubricVersion": int(rubric_version) if rubric_version.isdigit() else None,
            "slopDefinitionVersion": (
                str(versions["slopDefinitionVersion"])[:20]
                if versions.get("slopDefinitionVersion")
                else None
            ),
            "calibrationVersion": (
                str(versions["calibrationVersion"])[:20]
                if versions.get("calibrationVersion")
                else None
            ),
        },
        "models": _models(run_audit),
        "imageEngine": {
            "requested": _str(
                image.get("requestedEngine") or run_audit.get("engineRequested") or "none", 60
            ),
            "served": _str(
                image.get("servedEngine") or run_audit.get("engineServed") or "none", 60
            ),
            "modelVersion": None,
            "fallback": bool(image.get("switches") or run_audit.get("engineSwitches")),
            "generationIds": [str(g)[:60] for g in lineage.get("rawGenerationIds") or []][:20],
        },
        "guardian": {
            "inLoop": in_loop,
            "final": {
                "verdict": body.get("verdict")
                if body.get("verdict") in ("pass", "refine", "fail", "not_evaluated")
                else "not_evaluated",
                "judge": _str(body.get("judge"), 20) or None,
                "score": body.get("score") if isinstance(body.get("score"), int) else None,
                "passMark": body.get("passMark") if isinstance(body.get("passMark"), int) else None,
                "slopScore": body.get("slopScore")
                if isinstance(body.get("slopScore"), int)
                else None,
                "slopBand": body.get("slopBand")
                if body.get("slopBand") in ("pass", "refine", "fail")
                else None,
                "gates": gates,
                "findings": final_findings[:300],
            },
            "runFindings": run_findings,
        },
        "clearances": clearances[:100],
        "safety": {
            "worstSeverity": worst if worst in (0, 2, 4, 6) else 0,
            "source": "composer" if safety else None,
            "acknowledgedBy": ack.get("by"),
            "acknowledgedAt": ack.get("at"),
        },
        "asset": {
            "composedAssetId": asset["id"],
            "channelId": _str(asset.get("channelId"), 60),
            "width": int(file.get("width") or 1),
            "height": int(file.get("height") or 1),
            "format": file.get("format") if file.get("format") in ("jpg", "png") else "jpg",
            "bytes": max(1, int(file.get("bytes") or 1)),
            "contentHash": file.get("contentHash"),
            "generationMode": _str(asset.get("generationMode") or "generate", 40),
            "approvedAt": src.approved_at,
        },
        "provenance": {
            "rawGenerationRefs": [str(g)[:120] for g in lineage.get("rawGenerationIds") or []][:10],
            "c2paManifestPresent": bool(lineage.get("c2paPresent", False)),
            "iptcDigitalSourceType": source_type,
            "xmpLineageWritten": bool(metadata.get("xmpWritten", False)),
            "lineageRef": f"run:{run['id']}#composed_asset:{asset['id']}",
            "composedContentHash": file.get("contentHash"),
            "fontsUsed": [str(f)[:60] for f in lineage.get("fonts") or []][:6],
            "logoVariant": (asset.get("logo") or {}).get("variant"),
            "operations": [str(o)[:60] for o in lineage.get("operations") or []][:20],
        },
        "cost": {
            "credits": float(
                credits.get("charged") or credits.get("reserved") or cost.get("credits") or 0
            ),
            "idr": int(cost.get("idr") or (result.get("cost") or {}).get("idr") or 0),
            "usdEstimate": float(cost["usd"]) if isinstance(cost.get("usd"), int | float) else None,
        },
    }
    return record


def stored_document(record: dict[str, Any]) -> dict[str, Any]:
    """Stored chain entry of a record (what the chain hash covers): the record without its
    `chain` block, plus id, type, tenantId, action and createdAt. A third party can rebuild it
    from an export: `id = recordId`, `tenantId = tenant.tenantId`, `createdAt = sealedAt`,
    constant type and action, and the chain fields `seq`, `prevHash`, `retainUntil`,
    `chainVersion` (1)."""
    body = {k: v for k, v in record.items() if k != "chain"}
    return {
        **body,
        "id": record["recordId"],
        "type": "asset_audit_record",
        "tenantId": record["tenant"]["tenantId"],
        "action": "asset.audit_sealed",
        "createdAt": record["sealedAt"],
    }


def record_view(doc: dict[str, Any]) -> dict[str, Any]:
    """API view of a stored record: the record body plus its `chain` block."""
    skip = {"id", "type", "tenantId", "action", "createdAt", "seq", "prevHash", "hash"}
    skip |= {"retainUntil", "chainVersion"}
    body = {k: v for k, v in doc.items() if k not in skip and not k.startswith("_")}
    body["chain"] = {
        "seq": int(doc["seq"]),
        "prevHash": doc["prevHash"],
        "hash": doc["hash"],
        "retainUntil": doc["retainUntil"],
    }
    return body
