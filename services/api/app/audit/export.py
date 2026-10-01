"""Audit viewer and export (T047, T048, FR-042 to FR-045).

Records are listed as `audit-record-summary.v1` (filters: date range, brand, channel, rule id;
20 per page) and returned as `asset-audit-record.v1` with their chain block. The authoritative
export (`audit-export.v1`) holds every record sealed for one approved request plus the chain
verification (incremental when a full verification is younger than 24 hours, else full) and
writes `audit.exported`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Literal

from app.audit.record_builder import record_view
from app.audit.telemetry import audit_span
from app.audit.verify import ChainVerifier
from app.core.errors import JrError
from app.core.ids import iso, ulid

if TYPE_CHECKING:
    from app.approval.repository import ApprovalRepository
    from app.audit.service import AuditService
    from app.tenancy.audit import AuditWriter
    from app.tenancy.context import TenantContext

PAGE_SIZE = 20
APPROVE_ACTIONS = ("approve_by_export", "seller_approve")
GENERATOR = "jagarupa-api/010"


def _rule_ids(doc: dict[str, Any]) -> set[str]:
    rules = {str(f.get("ruleId")) for f in doc.get("findings") or []}
    final = ((doc.get("guardian") or {}).get("final") or {}).get("findings") or []
    rules |= {str(f.get("ruleId")) for f in final}
    rules |= {str(c.get("ruleId")) for c in doc.get("clearances") or []}
    return rules


def summary(doc: dict[str, Any]) -> dict[str, Any]:
    brand = doc.get("brand") or {}
    approvers = []
    seen = set()
    for d in doc.get("decisions") or []:
        # `seller_approve` is the workflowVersion 1 action of records sealed before 2026-09-30.
        if d.get("action") not in APPROVE_ACTIONS:
            continue
        key = (d.get("actorName"), d.get("actorRole"))
        if key in seen:
            continue
        seen.add(key)
        approvers.append(
            {
                "name": str(d.get("actorName") or d.get("actorId") or "")[:120],
                "role": d.get("actorRole")
                if d.get("actorRole") in ("owner", "system")
                else "owner",
            }
        )
    out: dict[str, Any] = {
        "recordId": doc["id"],
        "approvalId": doc.get("approvalId") or (doc.get("request") or {}).get("approvalId"),
        "runId": doc.get("runId") or (doc.get("run") or {}).get("runId"),
        "channelId": doc.get("channelId") or (doc.get("asset") or {}).get("channelId"),
        "sealedAt": doc["sealedAt"],
        "seq": int(doc["seq"]),
        "approvers": approvers[:5],
        "majorCleared": len(doc.get("clearances") or []),
    }
    if brand.get("brandId"):
        out["brandId"] = str(brand["brandId"])[:60]
    if brand.get("name"):
        out["brandName"] = str(brand["name"])[:120]
    return out


class AuditViewer:
    def __init__(
        self, audit: AuditService, writer: AuditWriter, approvals: ApprovalRepository | None
    ) -> None:
        self.audit = audit
        self.writer = writer
        self.approvals = approvals
        self.verifier = ChainVerifier(audit)

    async def list_records(
        self,
        ctx: TenantContext,
        *,
        date_from: str | None = None,
        date_to: str | None = None,
        brand_id: str | None = None,
        channel_id: str | None = None,
        rule_id: str | None = None,
        page: int = 1,
    ) -> dict[str, Any]:
        rows = await self.audit.repo.record_summaries(ctx)
        matched = []
        for doc in rows:
            item = summary(doc)
            day = str(item["sealedAt"])[:10]
            if date_from and day < date_from:
                continue
            if date_to and day > date_to:
                continue
            if brand_id and item.get("brandId") != brand_id:
                continue
            if channel_id and item.get("channelId") != channel_id:
                continue
            if rule_id and rule_id not in _rule_ids(doc):
                continue
            matched.append(item)
        matched.sort(key=lambda i: i["seq"], reverse=True)
        page = max(1, page)
        start = (page - 1) * PAGE_SIZE
        return {"page": page, "total": len(matched), "items": matched[start : start + PAGE_SIZE]}

    async def get_record(self, ctx: TenantContext, record_id: str) -> dict[str, Any]:
        doc = await self.audit.repo.get(ctx, record_id)
        if doc is None or doc.get("type") != "asset_audit_record":
            raise JrError("NOT_FOUND")
        return record_view(doc)

    async def verify(
        self, ctx: TenantContext, mode: Literal["full", "incremental"], *, record: bool = True
    ) -> dict[str, Any]:
        with audit_span("verify", ctx.tenant_id, mode=mode):
            result = await self.verifier.verify(ctx, mode)
        if record:
            await self.writer.record(
                ctx,
                "audit.verified",
                f"tenant:{ctx.tenant_id}",
                after={
                    "mode": result["mode"],
                    "status": result["status"],
                    "headSeq": result["headSeq"],
                    "firstBreakSeq": result["firstBreakSeq"],
                },
            )
        return result

    async def export(
        self,
        ctx: TenantContext,
        approval_id: str,
        fmt: Literal["json", "pdf"] = "json",
        locale: Literal["id", "en"] = "id",
    ) -> dict[str, Any]:
        if self.approvals is None:
            raise JrError("NOT_FOUND")
        found = await self.approvals.get(ctx, approval_id)
        if found is None:
            raise JrError("NOT_FOUND")
        request = found[0]
        if request["state"] != "approved":
            raise JrError(
                "APPROVAL_INVALID_TRANSITION",
                details={"state": request["state"], "action": "export"},
            )
        sealed = {s["recordId"] for s in request.get("sealedRecords") or []}
        docs = [d for d in await self.audit.repo.records_for(ctx, approval_id) if d["id"] in sealed]
        if not docs:
            raise JrError("NOT_FOUND")
        head = await self.audit.head(ctx)
        recent = head is not None and self.verifier.full_is_recent(head[0])
        with audit_span("export", ctx.tenant_id, records=len(docs)):
            chain = await self.verifier.verify(ctx, "incremental" if recent else "full")
        await self.writer.record(
            ctx,
            "audit.exported",
            f"approval:{approval_id}",
            after={"approvalId": approval_id, "format": fmt, "records": len(docs)},
        )
        return {
            "schemaVersion": 1,
            "exportId": f"ax-{ulid()}",
            "generatedAt": iso(),
            "generator": GENERATOR,
            "approvalId": approval_id,
            "locale": locale,
            "records": [record_view(d) for d in docs][:20],
            "chain": {
                "status": chain["status"],
                "mode": chain["mode"],
                "verifiedAt": chain["verifiedAt"],
                "headSeq": max(1, chain["headSeq"]),
                "headHash": chain["headHash"],
                "entriesChecked": chain["entriesChecked"],
                "fromSeq": chain["startSeq"],
                "firstBreakSeq": chain["firstBreakSeq"],
                "breakKind": chain["breakKind"],
            },
            "disclaimerKey": "audit.export.disclaimer",
        }
