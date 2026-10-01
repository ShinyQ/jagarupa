"""Rules reducer (T041, FR-019 to FR-021).

Occurrences come from Guardian findings (in-loop and final stage) and seller confirmations of
MAJOR pre-check findings (`run.campaign.claimConfirmations`, 008 `rule_confirmation` docs).
Findings are deduplicated per run by fingerprint (the finding `fingerprint` when recorded, else
the rule id), keeping the latest stage (final over in-loop). `fixed_in_post` is never a final
violation. BLOCKER findings are never confirmed. Pre-check refusals have no run and are reported
in the refusals section instead. Rule wording is never read (only ids, severities, pack ids).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.health.models import RuleOccurrence, RuleRow
from app.health.reducers.percentiles import rate
from app.health.reducers.scope import SEVERITY_RANK, findings_of, inner, served_engine

STAGE_RANK = {"precheck": 0, "in_loop": 1, "final": 2}


@dataclass
class Occurrence:
    rule_id: str
    run_id: str
    occurred_at: str
    stage: str
    status: str
    severity: str
    channel_id: str | None = None
    engine_id: str | None = None
    subject_id: str | None = None
    pack_id: str | None = None
    pack_versions: set[int] = field(default_factory=set)


def _pack(finding: dict[str, Any], verdict: dict[str, Any]) -> tuple[str | None, set[int]]:
    pack_id = finding.get("packId")
    versions: set[int] = set()
    if finding.get("packVersion") is not None:
        try:
            versions.add(int(finding["packVersion"]))
        except (TypeError, ValueError):
            pass
    if pack_id and not versions:
        for pv in inner(verdict).get("packVersions") or []:
            if isinstance(pv, dict) and pv.get("packId") == pack_id and pv.get("version"):
                versions.add(int(pv["version"]))
    return (str(pack_id) if pack_id else None), versions


def occurrences(
    runs: list[dict[str, Any]],
    verdicts: list[dict[str, Any]],
    confirmations: list[dict[str, Any]],
) -> list[Occurrence]:
    run_by_id = {str(r["id"]): r for r in runs}
    best: dict[tuple[str, str, str], Occurrence] = {}

    def keep(key: tuple[str, str, str], occ: Occurrence) -> None:
        current = best.get(key)
        if current is None:
            best[key] = occ
            return
        occ.pack_versions |= current.pack_versions
        rank = (STAGE_RANK[occ.stage], occ.occurred_at)
        if rank >= (STAGE_RANK[current.stage], current.occurred_at):
            best[key] = occ
        else:
            current.pack_versions |= occ.pack_versions

    for v in verdicts:
        run_id = str(v.get("runId"))
        run = run_by_id.get(run_id)
        stage = v.get("stage")
        if run is None or stage not in ("in_loop", "final"):
            continue
        for finding in findings_of(v):
            rule_id = finding.get("ruleId")
            if not rule_id:
                continue
            pack_id, versions = _pack(finding, v)
            status = finding.get("status") or "open"
            if status not in ("open", "fixed_in_post", "resolved"):
                status = "open"
            fingerprint = str(finding.get("fingerprint") or rule_id)
            keep(
                (run_id, str(rule_id), fingerprint),
                Occurrence(
                    rule_id=str(rule_id),
                    run_id=run_id,
                    occurred_at=str(v.get("createdAt") or ""),
                    stage=str(stage),
                    status=status,
                    severity=str(finding.get("severity") or "MINOR"),
                    channel_id=v.get("channelId"),
                    engine_id=v.get("engineId") or served_engine(run),
                    subject_id=v.get("subjectId") if stage == "final" else None,
                    pack_id=pack_id,
                    pack_versions=versions,
                ),
            )
    confirmed: list[tuple[str, dict[str, Any]]] = []
    for run in runs:
        campaign = run.get("campaign") or {}
        for item in (
            (campaign.get("claimConfirmations") or []) if isinstance(campaign, dict) else []
        ):
            if isinstance(item, dict) and item.get("ruleId"):
                confirmed.append((str(run["id"]), {**item, "createdAt": item.get("at")}))
    for doc in confirmations:
        confirmed.append((str(doc.get("runId")), doc))
    for run_id, item in confirmed:
        run = run_by_id.get(run_id)
        severity = str(item.get("severity") or "MAJOR")
        if run is None or severity == "BLOCKER":
            continue
        key = (run_id, str(item["ruleId"]), "precheck")
        if key in best:
            continue
        best[key] = Occurrence(
            rule_id=str(item["ruleId"]),
            run_id=run_id,
            occurred_at=str(
                item.get("confirmedAt") or item.get("createdAt") or run.get("createdAt") or ""
            ),
            stage="precheck",
            status="confirmed",
            severity=severity,
            engine_id=served_engine(run),
        )
    return list(best.values())


def rule_rows(current: list[Occurrence], previous: list[Occurrence]) -> list[RuleRow]:
    grouped: dict[str, list[Occurrence]] = {}
    for occ in current:
        grouped.setdefault(occ.rule_id, []).append(occ)
    prev_counts: dict[str, int] = {}
    for occ in previous:
        prev_counts[occ.rule_id] = prev_counts.get(occ.rule_id, 0) + 1
    rows = []
    for rule_id, occs in grouped.items():
        severity = min((o.severity for o in occs), key=lambda s: SEVERITY_RANK.get(s, 9))
        pack_ids = [o.pack_id for o in occs if o.pack_id]
        prev = prev_counts.get(rule_id, 0)
        rows.append(
            RuleRow(
                ruleId=rule_id,
                severity=severity if severity in SEVERITY_RANK else "MINOR",  # type: ignore[arg-type]
                packId=pack_ids[-1] if pack_ids else None,
                packVersions=sorted({v for o in occs for v in o.pack_versions}),
                occurrences=len(occs),
                runs=len({o.run_id for o in occs}),
                fixedInPostShare=rate(
                    sum(1 for o in occs if o.status == "fixed_in_post"), len(occs)
                ),
                confirmations=sum(1 for o in occs if o.status == "confirmed"),
                previousOccurrences=prev,
                delta=len(occs) - prev,
            )
        )
    rows.sort(key=lambda r: (-r.occurrences, SEVERITY_RANK.get(r.severity, 9), r.ruleId))
    return rows


def occurrence_rows(
    occs: list[Occurrence],
    *,
    brand_id: str | None,
    brand_name: str | None,
    composed_ids: set[str],
    audit_by_asset: dict[str, str],
    audit_by_run: dict[str, str],
) -> list[RuleOccurrence]:
    rows = []
    for occ in sorted(occs, key=lambda o: (o.occurred_at, o.run_id), reverse=True):
        asset = occ.subject_id if occ.subject_id in composed_ids else None
        audit_id = (audit_by_asset.get(asset) if asset else None) or audit_by_run.get(occ.run_id)
        rows.append(
            RuleOccurrence(
                occurredAt=occ.occurred_at,
                runId=occ.run_id,
                brandId=brand_id,
                brandName=brand_name,
                channelId=occ.channel_id,
                engineId=occ.engine_id,
                stage=occ.stage,  # type: ignore[arg-type]
                status=occ.status,  # type: ignore[arg-type]
                severity=occ.severity if occ.severity in SEVERITY_RANK else "MINOR",  # type: ignore[arg-type]
                composedAssetId=asset,
                auditRecordId=audit_id,
            )
        )
    return rows
