"""Rule confirmations (T046, FR-046 to FR-051, data-model section 6).

A confirmation records the tenant owner's reason for one open MAJOR finding of a run. It lives in
`jr/runs` (HPK `/tenantId,/id`, `type: rule_confirmation`) next to the run, is unique per
`(runId, findingFingerprint)` (the id is derived from both, so a repeated create returns the stored
record), is always `final` and is never deleted. When the finding it was given for is no longer
part of the run (evidence changed) the record stays for audit with `superseded: true` and a new
confirmation is required.

BLOCKER, MINOR and INFO findings are never confirmable (`RULE_NOT_OVERRIDABLE`). The reason is a
pack reason id offered by the rule or `other`; `other` and reasons flagged `requiresText` need 10
to 300 characters of text (`CONFIRMATION_REASON_INVALID`). The reason text is tenant business data:
stored and returned to the tenant, never put in audit entries, events, logs or telemetry.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterable, Mapping
from typing import TYPE_CHECKING, Any

from app.core.errors import JrError
from app.core.ids import iso
from app.rules.findings import OTHER_REASON

if TYPE_CHECKING:
    from app.campaign.repository import CampaignRepository
    from app.tenancy.audit import AuditWriter
    from app.tenancy.context import TenantContext

DOC_TYPE = "rule_confirmation"
AUDIT_ACTION = "rules.major_confirmed"
CONFIRMER_ROLE = "owner"
REASON_TEXT_MIN, REASON_TEXT_MAX = 10, 300
# rule-confirmation.v1 fields returned to clients (storage adds tenantId, type, superseded).
PUBLIC_FIELDS = (
    "schemaVersion",
    "confirmationId",
    "runId",
    "stage",
    "ruleId",
    "packId",
    "packVersion",
    "severity",
    "findingFingerprint",
    "reasonId",
    "reasonText",
    "confirmedBy",
    "confirmedRole",
    "confirmedAt",
    "status",
    "verified",
)


def confirmation_id(run_id: str, fingerprint: str) -> str:
    """Deterministic `rc-` id per (run, fingerprint): the idempotency key of the create."""
    return "rc-" + hashlib.sha256(f"{run_id}|{fingerprint}".encode()).hexdigest()[:26]


def public(doc: Mapping[str, Any]) -> dict[str, Any]:
    return {k: doc[k] for k in PUBLIC_FIELDS if doc.get(k) is not None}


def _get(finding: Any, key: str) -> Any:
    if isinstance(finding, Mapping):
        return finding.get(key)
    return getattr(finding, key, None)


def text_reason_ids(finding: Any) -> frozenset[str]:
    """Reason ids of a finding that need free text: `other` plus the pack reasons flagged
    `requiresText` (the finding's `confirmReasonsRequiringText`)."""
    private = getattr(finding, "_text_reason_ids", None)
    public = _get(finding, "confirmReasonsRequiringText") or ()
    return frozenset({OTHER_REASON, *(private or ()), *public})


def validate_reason(
    finding: Any,
    reason_id: str,
    reason_text: str | None,
    text_ids: Iterable[str] = (),
) -> str | None:
    """Return the normalized reason text or raise `CONFIRMATION_REASON_INVALID`."""
    rule_id = _get(finding, "ruleId")
    allowed = {*(_get(finding, "confirmReasonIds") or []), OTHER_REASON}
    text = (reason_text or "").strip() or None
    needs_text = reason_id == OTHER_REASON or reason_id in {*text_ids, *text_reason_ids(finding)}
    bad_text = text is not None and not (REASON_TEXT_MIN <= len(text) <= REASON_TEXT_MAX)
    if reason_id not in allowed or bad_text or (needs_text and text is None):
        raise JrError(
            "CONFIRMATION_REASON_INVALID", details={"ruleId": rule_id, "reasonId": reason_id}
        )
    return text


def require_owner(ctx: TenantContext) -> None:
    if not ctx.system and CONFIRMER_ROLE not in ctx.roles:
        raise JrError("ROLE_FORBIDDEN", details={"required": [CONFIRMER_ROLE]})


def refuse_not_overridable(finding: Any) -> None:
    severity = _get(finding, "severity")
    if severity != "MAJOR":
        raise JrError(
            "RULE_NOT_OVERRIDABLE",
            details={"ruleId": _get(finding, "ruleId"), "severity": severity},
        )


class ConfirmationService:
    """Create and list confirmations of one tenant's runs (every call keyed by the context)."""

    def __init__(self, repo: CampaignRepository, audit: AuditWriter | None = None) -> None:
        self.repo = repo
        self.audit = audit

    async def list(
        self, ctx: TenantContext, run_id: str, *, include_superseded: bool = False
    ) -> list[dict[str, Any]]:
        docs = await self.repo.list_run_docs(ctx, run_id, DOC_TYPE)
        docs = [d for d in docs if d.get("tenantId") in (None, ctx.tenant_id)]
        if not include_superseded:
            docs = [d for d in docs if not d.get("superseded")]
        return sorted(docs, key=lambda d: (d.get("confirmedAt") or "", d["id"]))

    async def get(self, ctx: TenantContext, run_id: str, fingerprint: str) -> dict[str, Any] | None:
        doc = await self.repo.get_doc(ctx, confirmation_id(run_id, fingerprint), DOC_TYPE)
        if doc is None or doc.get("runId") != run_id:
            return None
        return doc

    async def create(
        self,
        ctx: TenantContext,
        run_id: str,
        stage: str,
        finding: Any,
        reason_id: str,
        reason_text: str | None,
        text_ids: Iterable[str] = (),
    ) -> tuple[dict[str, Any], bool]:
        """Record a confirmation of one MAJOR finding. Returns `(stored doc, created)`; an existing
        confirmation for the same fingerprint is returned unchanged (idempotent)."""
        require_owner(ctx)
        refuse_not_overridable(finding)
        fingerprint = str(_get(finding, "fingerprint") or "")
        existing = await self.get(ctx, run_id, fingerprint)
        if existing is not None and not existing.get("superseded"):
            return existing, False
        text = validate_reason(finding, reason_id, reason_text, text_ids)
        doc: dict[str, Any] = {
            "id": confirmation_id(run_id, fingerprint),
            "type": DOC_TYPE,
            "schemaVersion": 1,
            "confirmationId": confirmation_id(run_id, fingerprint),
            "runId": run_id,
            "stage": stage,
            "ruleId": _get(finding, "ruleId"),
            "packId": _get(finding, "packId"),
            "packVersion": int(_get(finding, "packVersion") or 1),
            "severity": "MAJOR",
            "findingFingerprint": fingerprint,
            "reasonId": reason_id,
            "confirmedBy": ctx.user_id,
            "confirmedRole": CONFIRMER_ROLE,
            "confirmedAt": iso(),
            "status": "final",
            "superseded": False,
        }
        if text is not None:
            doc["reasonText"] = text
        verified = _get(finding, "verified")
        if isinstance(verified, bool):
            doc["verified"] = verified
        await self.repo.put_doc(ctx, doc)
        if self.audit is not None:
            await self.audit.record(
                ctx,
                AUDIT_ACTION,
                target=run_id,
                after={
                    "runId": run_id,
                    "ruleId": doc["ruleId"],
                    "packId": doc["packId"],
                    "packVersion": doc["packVersion"],
                    "reasonId": reason_id,
                    "status": "final",
                },
            )
        return doc, True

    async def record_precheck(
        self, ctx: TenantContext, run_id: str, brief: Any, findings: Iterable[Any]
    ) -> list[dict[str, Any]]:
        """Store the `majorConfirmations` a run was admitted with (pre-check stage). Admission has
        already enforced them (`admission.enforce_precheck`); fingerprint-less 006 findings have no
        record here."""
        by_fp = {
            _get(f, "fingerprint"): f
            for f in findings
            if _get(f, "fingerprint") and _get(f, "severity") == "MAJOR"
        }
        stored: list[dict[str, Any]] = []
        for item in getattr(brief, "majorConfirmations", None) or []:
            finding = by_fp.get(item.findingFingerprint)
            if finding is None or _get(finding, "ruleId") != item.ruleId:
                continue
            doc, _ = await self.create(
                ctx,
                run_id,
                "precheck",
                finding,
                item.reasonId,
                item.reasonText,
                text_reason_ids(finding),
            )
            stored.append(doc)
        return stored

    async def supersede_stale(
        self, ctx: TenantContext, run_id: str, current: Iterable[str]
    ) -> list[dict[str, Any]]:
        """Mark confirmations whose fingerprint no longer matches a finding of the run."""
        keep = set(current)
        changed: list[dict[str, Any]] = []
        for doc in await self.list(ctx, run_id):
            if doc["findingFingerprint"] in keep:
                continue
            doc = {**doc, "superseded": True}
            await self.repo.put_doc(ctx, doc)
            changed.append(doc)
        return changed
