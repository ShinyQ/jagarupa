"""Findings utilities (T017, research R9): rule-finding.v1 construction, fingerprints, filled
seller explanations, notice mapping and conversion to the 006 `PrecheckFinding` and
guardian-verdict.v1 `Finding` shapes."""

from __future__ import annotations

import hashlib
import string
from typing import TYPE_CHECKING, Any

from app.rules.models import SEVERITY_RANK
from app.rules.normalize import normalize

if TYPE_CHECKING:
    from app.campaign.models import Finding as VerdictFinding
    from app.campaign.models import PrecheckFinding
    from app.rules.resolve import EffectiveRule

OTHER_REASON = "other"
MAX_PARAMS = 8


def fingerprint(rule_id: str, field: str, evidence: str) -> str:
    """First 16 hex of SHA-256(`ruleId|field|normalizedEvidence`)."""
    norm = normalize(evidence or "", "basic").text
    return hashlib.sha256(f"{rule_id}|{field}|{norm}".encode()).hexdigest()[:16]


class _Keep(dict):
    def __missing__(self, key: str) -> str:
        return "{" + key + "}"


def fill(template: str, params: dict[str, Any]) -> str:
    """`{param}` placeholders from finding params; unknown placeholders stay as written."""
    try:
        return string.Formatter().vformat(
            template, (), _Keep({k: str(v) for k, v in params.items()})
        )
    except (ValueError, IndexError):
        return template


def _scalar_params(params: dict[str, Any] | None) -> dict[str, str | int | float | bool] | None:
    out: dict[str, str | int | float | bool] = {}
    for key, value in (params or {}).items():
        if value is None or len(out) >= MAX_PARAMS:
            continue
        if isinstance(value, bool | int | float):
            out[key] = value
        else:
            out[key] = str(value)[:120]
    return out or None


def make_finding(
    rule: EffectiveRule,
    field: str,
    *,
    detector: str = "deterministic",
    evidence: dict[str, Any] | None = None,
    params: dict[str, Any] | None = None,
    suggestion: str | None = None,
    severity: str | None = None,
) -> dict[str, Any]:
    """rule-finding.v1 dict for one rule hit; notice-window rules become INFO."""
    evidence = {k: v for k, v in (evidence or {}).items() if v is not None}
    if "quote" in evidence:
        evidence["quote"] = str(evidence["quote"])[:160]
    for key in ("expected", "found"):
        if key in evidence:
            evidence[key] = str(evidence[key])[:300]
    key_evidence = (
        evidence.get("quote")
        or "|".join(str(evidence.get(k, "")) for k in ("expected", "found", "missingField"))
        or ""
    )
    sev = severity or rule.severity
    if rule.status == "notice":
        sev, detector = "INFO", "notice"
    scalar = _scalar_params(
        {**(params or {}), **({"suggestion": suggestion} if suggestion else {})}
    )
    explain = (rule.explain or {}).get("seller") or {}
    fill_params = {**(scalar or {}), **{k: v for k, v in evidence.items() if isinstance(v, str)}}
    finding: dict[str, Any] = {
        "ruleId": rule.id,
        "severity": sev,
        "ruleSeverity": rule.severity,
        "field": field[:60],
        "messageKey": rule.message_key,
        "checkType": rule.check_type,
        "detector": detector,
        "fixHint": str((rule.fix_hint or {}).get("en") or "")[:300] or None,
        "fix": rule.fix,
        "target": rule.target,
        "sourceCitations": list(rule.source_citations)[:5] or None,
        "packId": rule.pack_id,
        "packVersion": rule.pack_version,
        "verified": rule.verified,
        "confirmable": sev == "MAJOR",
        "fingerprint": fingerprint(rule.id, field, key_evidence),
        "explanation": {
            "seller": {
                "id": fill(str(explain.get("id") or ""), fill_params)[:500],
                "en": fill(str(explain.get("en") or ""), fill_params)[:500],
            }
        },
    }
    if scalar:
        finding["params"] = scalar
    if evidence:
        finding["evidence"] = evidence
    if suggestion:
        finding["suggestion"] = suggestion[:120]
    if sev == "MAJOR":
        finding["confirmReasonIds"] = [*rule.confirm_reason_ids, OTHER_REASON][:9]
        finding["confirmReasonsRequiringText"] = [*rule.text_reason_ids, OTHER_REASON][:9]
    return {k: v for k, v in finding.items() if v is not None}


def dedupe(findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for f in findings:
        if f["fingerprint"] in seen:
            continue
        seen.add(f["fingerprint"])
        out.append(f)
    return out


def sort_findings(findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(findings, key=lambda f: (-SEVERITY_RANK[f["severity"]], f["ruleId"], f["field"]))


def to_precheck(
    finding: dict[str, Any], text_reason_ids: frozenset[str] = frozenset()
) -> PrecheckFinding:
    from app.campaign.models import PrecheckFinding

    out = PrecheckFinding.model_validate(finding)
    out._text_reason_ids = frozenset(
        {OTHER_REASON, *text_reason_ids, *(finding.get("confirmReasonsRequiringText") or [])}
    )
    return out


FIX_TO_VERDICT = {"input": "none", "rewrite": "rewrite", "post": "post", "regenerate": "regenerate"}
TARGET_TO_AGENT = {
    "copywriter": "copywriter",
    "composer": "composer",
    "art_director": "art_director",
}


def to_verdict_finding(finding: dict[str, Any]) -> VerdictFinding:
    """guardian-verdict.v1 finding (`fix: input` and `target: user` map to `none`)."""
    from app.campaign.models import Finding

    evidence = finding.get("evidence") or {}
    summary = evidence.get("quote") or evidence.get("found") or evidence.get("missingField")
    return Finding(
        ruleId=finding["ruleId"],
        severity=finding["severity"],
        fix=FIX_TO_VERDICT.get(finding["fix"], "none"),
        targetAgent=TARGET_TO_AGENT.get(finding["target"], "none"),
        messageKey=finding["messageKey"],
        params=finding.get("params"),
        region=evidence.get("region"),
        verified=finding["verified"],
        fixHint=finding.get("fixHint"),
        evidence=str(summary)[:300] if summary else None,
    )
