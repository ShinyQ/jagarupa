"""Guardian report projection and evidence links (T054, data-model section 11, research R16).

The report is computed on read from the run's `guardian_verdict` documents (no extra document):
verdicts ordered by stage, loop and attempt; finding statuses (`resolved` when a later loop no
longer has the rule, `fixed_in_post` when a later final verdict of the same candidate no longer
has a post finding, else `open`); seller groups; a fidelity block per product; message keys only,
plus the 008 "Panduan JagaRupa" playbook citations of text-phase rule findings.
Evidence links are issued only for refs that belong to the named verdict of this run.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from app.core.errors import JrError
from app.guardian.evidence import parse_ref
from app.guardian.models import GuardianReport

if TYPE_CHECKING:
    from app.tenancy.context import TenantContext

CAMPAIGN_KINDS = frozenset({"campaign", "campaign_replay"})
STAGE_ORDER = {"in_loop": 0, "final": 1}
VERDICT_ORDER = {"fail": 3, "refine": 2, "not_evaluated": 1, "pass": 0}
REPORT_FINDING_KEYS = (
    "ruleId",
    "checkId",
    "severity",
    "fix",
    "targetAgent",
    "messageKey",
    "params",
    "region",
    "evidence",
    "evidenceRef",
    "gate",
    "method",
    "criterionId",
    "needsReview",
    "verified",
)


def _order(doc: dict[str, Any]) -> tuple[int, int, int, str]:
    return (
        STAGE_ORDER.get(doc.get("stage", ""), 2),
        int(doc.get("loop") or 0),
        int(doc.get("attempt") or 1),
        str(doc.get("createdAt") or ""),
    )


def _rules(doc: dict[str, Any]) -> set[str]:
    return {f.get("ruleId") for f in (doc.get("verdict") or {}).get("findings") or []}


def finding_status(
    doc: dict[str, Any], finding: dict[str, Any], later: list[dict[str, Any]]
) -> str:
    rule = finding.get("ruleId")
    if doc.get("stage") == "in_loop":
        loops = [d for d in later if d.get("stage") == "in_loop"]
        if loops and rule not in _rules(loops[-1]):
            return "resolved"
        if finding.get("fix") == "post":
            finals = [
                d
                for d in later
                if d.get("stage") == "final" and d.get("candidateId") == doc.get("candidateId")
            ]
            if finals and rule not in _rules(finals[-1]):
                return "fixed_in_post"
        return "open"
    retries = [
        d for d in later if d.get("stage") == "final" and d.get("subjectId") == doc.get("subjectId")
    ]
    if retries and finding.get("fix") == "post" and rule not in _rules(retries[-1]):
        return "fixed_in_post"
    return "open"


def seller_group(finding: dict[str, Any], status: str) -> str:
    if status == "fixed_in_post":
        return "fixed"
    if finding.get("fix") == "regenerate" or status == "resolved":
        return "remade"
    return "check"


def _fidelity_row(doc: dict[str, Any], later: list[dict[str, Any]]) -> dict[str, Any] | None:
    fid = doc.get("fidelity")
    if not fid:
        return None
    metrics = fid.get("metrics") or {}
    status = fid.get("status")
    if status == "pass":
        outcome = "same"
    elif status == "fail":
        fixed = any(
            (d.get("fidelity") or {}).get("status") == "pass"
            and d.get("candidateId") == doc.get("candidateId")
            for d in later
        )
        outcome = "fixed_in_post" if fixed else "different"
    else:
        outcome = "not_applicable"
    row: dict[str, Any] = {"verdictId": doc["id"], "outcome": outcome}
    if doc.get("skuClusterId"):
        row["skuClusterId"] = str(doc["skuClusterId"])[:60]
    for key, source in (("origRef", "origRef"), ("candRef", "candRef")):
        if fid.get(source):
            row[key] = fid[source]
    for key, metric, cast in (
        ("phashDistance", "phash", int),
        ("ssim", "ssim", float),
        ("deltaE", "deltaE", float),
        ("cosine", "cosine", float),
        ("labelRatio", "labelRatio", float),
    ):
        if metrics.get(metric) is not None:
            row[key] = cast(metrics[metric])
    if "ssim" in row:
        row["ssim"] = max(-1.0, min(1.0, row["ssim"]))
    if "cosine" in row:
        row["cosine"] = max(-1.0, min(1.0, row["cosine"]))
    if "labelRatio" in row:
        row["labelRatio"] = max(0.0, min(1.0, row["labelRatio"]))
    if "phashDistance" in row:
        row["phashDistance"] = max(0, min(64, row["phashDistance"]))
    return row


def project(run_id: str, docs: list[dict[str, Any]], loops_used: int | None = None) -> dict:
    ordered = sorted(docs, key=_order)[-20:]
    verdicts: list[dict[str, Any]] = []
    for i, doc in enumerate(ordered):
        later = ordered[i + 1 :]
        v = doc.get("verdict") or {}
        findings = []
        cites = doc.get("playbookCitations") or {}
        for f in v.get("findings") or []:
            status = finding_status(doc, f, later)
            item = {k: f[k] for k in REPORT_FINDING_KEYS if f.get(k) is not None}
            if f.get("method") == "text" and cites.get(f.get("ruleId")):
                item["playbookCitations"] = cites[f["ruleId"]][:3]
            item["status"] = status
            item["group"] = seller_group(f, status)
            findings.append(item)
        versions = {
            k: val
            for k, val in (doc.get("versions") or {}).items()
            if k
            in ("rubricId", "rubricVersion", "slopVersion", "calibrationVersion", "gatesVersion")
            and val is not None
        }
        packs = (doc.get("versions") or {}).get("packs")
        if packs:
            versions["packs"] = packs[:30]
        cand = doc.get("candidateId")
        entry = {
            "verdictId": doc["id"],
            "subjectId": doc.get("subjectId"),
            "candidateId": cand if cand and str(cand).startswith("cand-") else None,
            "stage": doc.get("stage"),
            "loop": int(doc.get("loop") or 0),
            "attempt": int(doc.get("attempt") or 1),
            "channelId": doc.get("channelId"),
            "verdict": v.get("verdict", "not_evaluated"),
            "score": v.get("score"),
            "rawScore": v.get("rawScore"),
            "slopScore": v.get("slopScore"),
            "slopBand": (v.get("slop") or {}).get("band"),
            "judge": v.get("judge", "none"),
            "borderline": v.get("borderline"),
            "route": doc.get("route") or None,
            "criteria": v.get("criteria"),
            "hardGates": v.get("hardGates"),
            "findings": findings,
            "judges": v.get("judges"),
            "versions": versions or None,
            "overviewRef": doc.get("overviewRef"),
            "createdAt": doc.get("createdAt"),
        }
        verdicts.append({k: val for k, val in entry.items() if val is not None})
    fidelity = []
    for i, doc in enumerate(ordered):
        row = _fidelity_row(doc, ordered[i + 1 :])
        if row is not None:
            fidelity.append(row)
    fidelity = fidelity[-2:]
    finals = [d for d in ordered if d.get("stage") == "final"]
    if finals:
        last_attempt = max(int(d.get("attempt") or 1) for d in finals)
        pool = [d for d in finals if int(d.get("attempt") or 1) == last_attempt]
    else:
        pool = [d for d in ordered if d.get("stage") == "in_loop"][-1:]
    final_verdict = max(
        ((d.get("verdict") or {}).get("verdict", "not_evaluated") for d in pool),
        key=lambda v: VERDICT_ORDER.get(v, 0),
        default="not_evaluated",
    )
    status = next(
        (
            (d.get("versions") or {}).get("calibrationStatus")
            for d in reversed(ordered)
            if (d.get("versions") or {}).get("calibrationStatus")
        ),
        None,
    )
    summary = {
        "finalVerdict": final_verdict,
        "loopsUsed": min(
            3,
            loops_used
            if loops_used is not None
            else max((int(d.get("loop") or 0) for d in ordered), default=0),
        ),
        "recomposed": any(int(d.get("attempt") or 1) > 1 for d in finals),
        "escalations": sum(
            1
            for d in ordered
            for j in (d.get("verdict") or {}).get("judges") or []
            if j.get("role") == "final" and j.get("status") != "skipped"
        ),
    }
    if status:
        summary["calibrationStatus"] = status
    report = {"runId": run_id, "summary": summary, "verdicts": verdicts, "fidelity": fidelity}
    return GuardianReport.model_validate(report).model_dump(mode="json", exclude_none=True)


def refs_of(doc: dict[str, Any]) -> set[str]:
    refs = {
        f.get("evidenceRef")
        for f in (doc.get("verdict") or {}).get("findings") or []
        if f.get("evidenceRef")
    }
    fid = doc.get("fidelity") or {}
    refs.update(r for r in (fid.get("origRef"), fid.get("candRef")) if r)
    if doc.get("overviewRef"):
        refs.add(doc["overviewRef"])
    return refs


class GuardianReports:
    def __init__(self, repo: Any, runs: Any, evidence: Any) -> None:
        self.repo = repo
        self.runs = runs
        self.evidence = evidence

    async def _run(self, ctx: TenantContext, run_id: str) -> Any:
        run = await self.runs.get(ctx, run_id)
        if run is None or run.tenantId != ctx.tenant_id:
            raise JrError("NOT_FOUND")
        return run

    async def report(self, ctx: TenantContext, run_id: str) -> dict[str, Any]:
        run = await self._run(ctx, run_id)
        if run.kind not in CAMPAIGN_KINDS:
            raise JrError("GUARDIAN_REPORT_UNAVAILABLE", details={"state": run.state})
        docs = await self.repo.list_run_verdicts(ctx, run_id)
        docs = [d for d in docs if d.get("runId") == run_id and d.get("tenantId") == ctx.tenant_id]
        if not docs:
            raise JrError("GUARDIAN_REPORT_UNAVAILABLE", details={"state": run.state})
        loops = (run.campaign or {}).get("loopsUsed")
        return project(run_id, docs, int(loops) if isinstance(loops, int) else None)

    async def evidence_link(
        self, ctx: TenantContext, run_id: str, verdict_id: str, ref: str
    ) -> dict[str, str]:
        await self._run(ctx, run_id)
        parsed = parse_ref(ref)
        if parsed is None or parsed[0] != run_id or parsed[1] != verdict_id:
            raise JrError("GUARDIAN_EVIDENCE_NOT_FOUND")
        doc = await self.repo.get_verdict(ctx, verdict_id)
        if doc is None or doc.get("runId") != run_id or ref not in refs_of(doc):
            raise JrError("GUARDIAN_EVIDENCE_NOT_FOUND")
        if self.evidence is None:
            raise JrError("GUARDIAN_EVIDENCE_NOT_FOUND")
        url, expires = await self.evidence.read_link(ctx, ref)
        return {"url": url, "expiresAt": expires}
