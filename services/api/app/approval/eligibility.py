"""Eligibility, open items and hash currency (T021, FR-008 to FR-011, research R4).

An asset is eligible only when its 009 status is `composed` with a file, the latest 007 final
verdict for it exists and is evaluated, and that verdict has no BLOCKER finding. Open items on
eligible assets: an open MAJOR finding (copy, rules or final gate) without an owner
confirmation (008 `rule_confirmation`, status `final`), and a safety result of severity 2
without an owner acknowledgement. MINOR and INFO never gate.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from app.campaign.repository import CampaignRepository
    from app.tenancy.context import TenantContext


STAGES = ("copy", "in_loop", "final", "precheck")


@dataclass
class RunSnapshot:
    run_id: str
    assets: list[dict[str, Any]]
    verdicts: dict[str, dict[str, Any] | None]
    copy: dict[str, Any] | None
    confirmations: list[dict[str, Any]]
    rules_snapshot: dict[str, Any] | None = None
    # 008 run rules view: every rules finding `{stage, finding, subjectId?}` and open MAJORs.
    rules_findings: list[dict[str, Any]] = field(default_factory=list)
    rules_open: list[dict[str, Any]] = field(default_factory=list)


def attach_rules(snap: RunSnapshot, view: dict[str, Any] | None) -> None:
    """Merge the 008 run rules view (`GET /runs/{runId}/rules`) into the snapshot."""
    if not view:
        return
    snap.rules_findings = list(view.get("findings") or [])
    known = {str(c.get("findingFingerprint")) for c in snap.confirmations}
    for c in view.get("confirmations") or []:
        if c.get("status") == "final" and str(c.get("findingFingerprint")) not in known:
            snap.confirmations.append(dict(c))
    snap.rules_open = list(view.get("openMajor") or [])


@dataclass
class Eligibility:
    eligible: list[dict[str, Any]] = field(default_factory=list)
    excluded: list[dict[str, Any]] = field(default_factory=list)
    open_items: list[dict[str, Any]] = field(default_factory=list)

    def by_id(self) -> dict[str, dict[str, Any]]:
        return {a["composedAssetId"]: a for a in self.eligible}


def fingerprint(finding: dict[str, Any], stage: str, subject: str | None) -> str:
    """008 fingerprint when present, else a stable hash of the finding identity."""
    value = str(finding.get("fingerprint") or finding.get("findingFingerprint") or "")
    if len(value) >= 16 and all(c in "0123456789abcdef" for c in value):
        return value
    raw = "|".join(
        [
            str(finding.get("ruleId") or ""),
            stage,
            subject or "",
            str(finding.get("messageKey") or ""),
            str(finding.get("evidenceRef") or ""),
        ]
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def _latest_final(verdicts: list[dict[str, Any]], asset: dict[str, Any]) -> dict[str, Any] | None:
    ref = asset.get("finalVerdictRef")
    if ref:
        found = next((v for v in verdicts if v.get("id") == ref), None)
        if found is not None:
            return found
    mine = [
        v for v in verdicts if v.get("stage") == "final" and v.get("subjectId") == asset.get("id")
    ]
    if not mine:
        return None
    return max(mine, key=lambda v: (int(v.get("attempt") or 1), str(v.get("createdAt") or "")))


async def load(repo: CampaignRepository, ctx: TenantContext, run_id: str) -> RunSnapshot:
    assets = sorted(
        [
            a
            for a in await repo.list_run_docs(ctx, run_id, "composed_asset")
            if a.get("tenantId") in (None, ctx.tenant_id)
        ],
        key=lambda d: (str(d.get("channelId") or ""), str(d.get("id"))),
    )
    verdicts = await repo.list_run_docs(ctx, run_id, "guardian_verdict")
    copies = await repo.list_run_docs(ctx, run_id, "campaign_copy")
    confirmations = await repo.list_run_docs(ctx, run_id, "rule_confirmation")
    snapshots = await repo.list_run_docs(ctx, run_id, "run_rules_snapshot")
    return RunSnapshot(
        run_id=run_id,
        assets=assets,
        verdicts={a["id"]: _latest_final(verdicts, a) for a in assets},
        copy=max(copies, key=lambda d: str(d.get("createdAt") or "")) if copies else None,
        confirmations=[
            c for c in confirmations if c.get("status") == "final" and not c.get("superseded")
        ],
        rules_snapshot=snapshots[0] if snapshots else None,
    )


def _verdict_findings(verdict: dict[str, Any]) -> list[dict[str, Any]]:
    body = verdict.get("verdict") or {}
    return [*(body.get("findings") or []), *(verdict.get("rulesFindings") or [])]


def _blocker_rules(asset: dict[str, Any]) -> list[str]:
    return [
        str(p.get("ruleId"))
        for p in asset.get("preflight") or []
        if p.get("status") == "fail" and p.get("severity") == "BLOCKER"
    ]


def evaluate(snap: RunSnapshot, acknowledged: set[str] | None = None) -> Eligibility:
    out = Eligibility()
    confirmed = {str(c.get("findingFingerprint")): c for c in snap.confirmations}
    acknowledged = acknowledged or set()
    for asset in snap.assets:
        base = {"composedAssetId": asset["id"], "channelId": str(asset.get("channelId") or "")}
        file = asset.get("file") or {}
        if asset.get("status") == "missing" or not file.get("contentHash"):
            out.excluded.append({**base, "reason": "missing"})
            continue
        blockers = _blocker_rules(asset)
        if asset.get("status") == "blocked" or blockers:
            out.excluded.append({**base, "reason": "blocked", "ruleIds": blockers[:20]})
            continue
        verdict = snap.verdicts.get(asset["id"])
        body = (verdict or {}).get("verdict") or {}
        if verdict is None or body.get("verdict") in (None, "not_evaluated"):
            out.excluded.append({**base, "reason": "final_gate_missing"})
            continue
        findings = _verdict_findings(verdict)
        blocker_ids = [str(f.get("ruleId")) for f in findings if f.get("severity") == "BLOCKER"]
        if blocker_ids:
            out.excluded.append({**base, "reason": "blocker_finding", "ruleIds": blocker_ids[:20]})
            continue
        out.eligible.append({**base, "contentHash": file["contentHash"]})
        for finding in findings:
            if finding.get("severity") != "MAJOR":
                continue
            fp = fingerprint(finding, "final", asset["id"])
            item = {
                "kind": "major_unconfirmed",
                "composedAssetId": asset["id"],
                "ruleId": str(finding.get("ruleId") or ""),
                "findingFingerprint": fp,
                "stage": "final",
                "messageKey": str(finding.get("messageKey") or "")[:128],
            }
            if fp in confirmed:
                continue
            out.open_items.append(item)
        severity = int((asset.get("safety") or {}).get("worstSeverity") or 0)
        needs_review = severity == 2 or any(f.get("needsReview") for f in findings)
        if needs_review and asset["id"] not in acknowledged:
            out.open_items.append({"kind": "safety_review", "composedAssetId": asset["id"]})
    if out.eligible:
        stages = {str(i["finding"].get("fingerprint")): i.get("stage") for i in snap.rules_findings}
        present = {i.get("findingFingerprint") for i in out.open_items}
        for finding in snap.rules_open:
            fp = str(finding.get("fingerprint") or "")
            if not fp or fp in confirmed or fp in present:
                continue
            present.add(fp)
            stage = stages.get(fp) or "final"
            out.open_items.append(
                {
                    "kind": "major_unconfirmed",
                    "composedAssetId": None,
                    "ruleId": str(finding.get("ruleId") or ""),
                    "findingFingerprint": fp,
                    "stage": stage
                    if stage in ("copy", "in_loop", "final", "precheck")
                    else "final",
                    "messageKey": str(finding.get("messageKey") or "")[:128],
                }
            )
    if out.eligible and snap.copy is not None:
        for finding in snap.copy.get("findings") or []:
            if finding.get("severity") != "MAJOR":
                continue
            fp = fingerprint(finding, "copy", None)
            if fp in confirmed or any(i.get("findingFingerprint") == fp for i in out.open_items):
                continue
            out.open_items.append(
                {
                    "kind": "major_unconfirmed",
                    "composedAssetId": None,
                    "ruleId": str(finding.get("ruleId") or ""),
                    "findingFingerprint": fp,
                    "stage": "copy",
                    "messageKey": str(finding.get("messageKey") or "")[:128],
                }
            )
    return out


def run_findings(snap: RunSnapshot) -> dict[str, dict[str, Any]]:
    """Every finding of the run keyed by fingerprint (clearance validation)."""
    out: dict[str, dict[str, Any]] = {}
    for asset in snap.assets:
        verdict = snap.verdicts.get(asset["id"])
        if verdict is None:
            continue
        for finding in _verdict_findings(verdict):
            fp = fingerprint(finding, "final", asset["id"])
            out[fp] = {**finding, "stage": "final", "fingerprint": fp}
    for finding in (snap.copy or {}).get("findings") or []:
        fp = fingerprint(finding, "copy", None)
        out[fp] = {**finding, "stage": "copy", "fingerprint": fp}
    for item in snap.rules_findings:
        finding = item.get("finding") or {}
        fp = str(finding.get("fingerprint") or "")
        if fp and (fp not in out or finding.get("severity") == "MAJOR"):
            out[fp] = {**finding, "stage": item.get("stage") or "final", "fingerprint": fp}
    return out
