"""Approval decisions (T023, T031, FR-005 to FR-015, FR-022, FR-037, research R9).

One request per campaign result. Seller decisions follow the frozen workflow; every write uses
the request etag and the round from the view (`APPROVAL_CONFLICT` otherwise). There is no
separate approve step (user, 2026-09-30): the owner's explicit download, ZIP or share action is
recorded as `approve_by_export` with its method (workflowVersion 2). It checks the gates
(eligible assets, current hashes, no open items), then seals one asset audit record per approved
asset through the chained `AuditService` and only then commits `approved` (seal-then-commit).
`recover` completes an approval interrupted between sealing and commit.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import TYPE_CHECKING, Any

from app.approval import approved_assets, eligibility, revision
from app.approval.clearances import ConfirmationPort, RuleConfirmations
from app.approval.notifications import Notifications
from app.approval.repository import ApprovalRepository, approval_id_for
from app.approval.telemetry import approval_span, record_lead_time
from app.approval.workflow import Workflow, workflow
from app.audit.record_builder import SealInputs, build_record, validate_record
from app.core.errors import JrError
from app.core.ids import iso, ulid
from app.db.errors import Conflict, PreconditionFailed

if TYPE_CHECKING:
    from app.audit.service import AuditService
    from app.campaign.repository import CampaignRepository
    from app.library.approved import ApprovedLibrary
    from app.runs.repository import RunRepository
    from app.tenancy.audit import AuditWriter
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)

LIBRARY_ATTEMPTS = 3
APPROVE = "approve_by_export"
# Approvals sealed under workflowVersion 1 (before 2026-09-30) used this action; they stay readable.
LEGACY_APPROVE = "seller_approve"
EXPORT_METHODS = ("download", "zip", "share")
RUN_KINDS = ("campaign", "campaign_replay")


@dataclass
class ApprovalDeps:
    repo: ApprovalRepository
    campaign_repo: CampaignRepository
    runs: RunRepository
    audit: AuditService
    writer: AuditWriter
    users: Any = None
    library_repo: Any = None
    confirmations: ConfirmationPort | None = None
    listener: Any = None  # 011 CampaignLibraryService (on_decision)
    brand_repo: Any = None
    rules: Any = None  # 008 RulesViews (`run_rules`: open MAJOR findings and confirmations)
    library: ApprovedLibrary | None = None
    flow: Workflow = field(default_factory=workflow)


def _seconds_between(start: str | None, end: str) -> float:
    try:
        a = datetime.fromisoformat(str(start).replace("Z", "+00:00"))
        b = datetime.fromisoformat(end.replace("Z", "+00:00"))
    except ValueError:
        return 0.0
    return (b - a).total_seconds()


class ApprovalService:
    def __init__(self, deps: ApprovalDeps) -> None:
        self.deps = deps
        self.notifications = Notifications(deps.repo)
        self.confirmations: ConfirmationPort = deps.confirmations or RuleConfirmations(
            deps.campaign_repo, deps.writer
        )
        self._locks: dict[str, asyncio.Lock] = {}
        self._tasks: set[asyncio.Task] = set()

    def _lock(self, approval_id: str) -> asyncio.Lock:
        lock = self._locks.get(approval_id)
        if lock is None:
            lock = self._locks[approval_id] = asyncio.Lock()
        return lock

    # Reads ------------------------------------------------------------------------------------

    async def _run(self, ctx: TenantContext, run_id: str) -> Any:
        run = await self.deps.runs.get(ctx, run_id)
        if run is None or run.tenantId != ctx.tenant_id or run.kind not in RUN_KINDS:
            raise JrError("NOT_FOUND")
        return run

    async def _load(self, ctx: TenantContext, approval_id: str) -> tuple[dict[str, Any], str]:
        found = await self.deps.repo.get(ctx, approval_id)
        if found is None or found[0].get("tenantId") not in (None, ctx.tenant_id):
            raise JrError("NOT_FOUND")
        return found

    async def _actor_name(self, user_id: str) -> str:
        if self.deps.users is None or user_id == "system":
            return user_id
        try:
            found = await self.deps.users.system_get(user_id)
        except Exception:  # noqa: BLE001 - the id is the fallback display value
            return user_id
        if found is None:
            return user_id
        return (found[0].display_name or user_id)[:120]

    def _role(self, ctx: TenantContext) -> str:
        if ctx.system:
            return "system"
        if "owner" not in ctx.roles:
            raise JrError("ROLE_FORBIDDEN", details={"required": ["owner"]})
        return "owner"

    def _frozen(self, request: dict[str, Any]) -> dict[str, str]:
        rnd = int(request.get("round") or 0)
        return {
            a["composedAssetId"]: a["contentHash"]
            for a in request.get("assets") or []
            if int(a.get("round") or 0) == rnd
        }

    def _freeze(self, request: dict[str, Any], rnd: int, elig: eligibility.Eligibility) -> None:
        kept = [a for a in request.get("assets") or [] if int(a.get("round") or 0) != rnd]
        kept += [
            {
                "round": rnd,
                "composedAssetId": a["composedAssetId"],
                "channelId": a["channelId"],
                "contentHash": a["contentHash"],
            }
            for a in elig.eligible
        ]
        request["assets"] = kept[-100:]

    def view(
        self,
        ctx: TenantContext,
        request: dict[str, Any],
        etag: str,
        elig: eligibility.Eligibility | None,
        chain_status: str | None = None,
    ) -> dict[str, Any]:
        state = request["state"]
        frozen = self._frozen(request)
        sealed = {s["composedAssetId"]: s["recordId"] for s in request.get("sealedRecords") or []}
        flow = self.deps.flow
        if state == "approved":
            # The approved set is the frozen final round, not a recomputation.
            eligible = [
                {
                    "composedAssetId": a,
                    "channelId": next(
                        (
                            x["channelId"]
                            for x in request.get("assets") or []
                            if x["composedAssetId"] == a
                        ),
                        "",
                    ),
                    "contentHash": h,
                    "current": True,
                    "approved": True,
                    "auditRecordId": sealed.get(a),
                }
                for a, h in frozen.items()
            ]
            open_items: list[dict[str, Any]] = []
            excluded = request.get("excluded") or []
        else:
            elig = elig or eligibility.Eligibility()
            eligible = [
                {
                    **a,
                    "current": frozen.get(a["composedAssetId"]) == a["contentHash"],
                    "approved": False,
                    "auditRecordId": None,
                }
                for a in elig.eligible
            ]
            open_items = elig.open_items
            excluded = elig.excluded
        role = "owner" if "owner" in ctx.roles or ctx.system else "none"
        allowed = flow.allowed(state, role, demo=ctx.demo)
        if not flow.is_terminal(state) and any(
            i["kind"] == "major_unconfirmed" for i in open_items
        ):
            allowed.append("confirm")
        blocked = None
        if flow.is_terminal(state):
            blocked = "terminal"
        elif not eligible:
            blocked = "no_eligible_assets"
        elif any(not a["current"] for a in eligible):
            blocked = "stale"
        elif open_items:
            blocked = "open_items"
        return {
            "schemaVersion": 1,
            "approvalId": request["id"],
            "state": state,
            "runId": request["runId"],
            "resultId": request["resultId"],
            "brandId": request.get("brandId") or "",
            "titleKey": request.get("titleKey") or "approval.title.fallback",
            "titleParams": request.get("titleParams") or {},
            "round": int(request.get("round") or 0),
            "etag": etag,
            "runStartedBy": request.get("runStartedBy") or "",
            "createdAt": request["createdAt"],
            "decidedAt": request.get("decidedAt"),
            "revisionOf": request.get("revisionOf"),
            "supersededBy": request.get("supersededBy"),
            "allowedActions": allowed,
            "blockedReason": blocked,
            "eligibleAssets": eligible[:20],
            "excludedAssets": excluded[:20],
            "openItems": open_items[:100],
            "decisions": [self._decision_view(d) for d in request.get("decisions") or []][:200],
            "libraryIndexing": request.get("libraryIndexing") or "none",
            "chainStatus": chain_status,
        }

    @staticmethod
    def _decision_view(d: dict[str, Any]) -> dict[str, Any]:
        keys = (
            "decisionId",
            "action",
            "fromState",
            "toState",
            "round",
            "actorId",
            "actorName",
            "actorRole",
            "at",
            "comment",
            "reasonChips",
            "note",
            "method",
            "exportTargets",
            "acknowledgements",
            "clearances",
        )
        out = {k: d[k] for k in keys if k in d}
        if out.get("action") == LEGACY_APPROVE:
            # workflowVersion 1 approval: shown as the approval it was, without an export method.
            out.update(action=APPROVE, method=None)
        return out

    @staticmethod
    def not_applicable(run_id: str, reason: str) -> dict[str, Any]:
        return {
            "schemaVersion": 1,
            "approvalId": None,
            "state": "not_applicable",
            "notApplicableReason": reason,
            "runId": run_id,
            "round": 0,
            "allowedActions": [],
            "blockedReason": None,
            "eligibleAssets": [],
            "excludedAssets": [],
            "openItems": [],
            "decisions": [],
        }

    async def _run_rules(self, ctx: TenantContext, run_id: str) -> dict[str, Any] | None:
        """008 `GET /runs/{runId}/rules` view (in process); None when the run has no rules."""
        if self.deps.rules is None:
            return None
        try:
            return await self.deps.rules.run_rules(ctx, run_id)
        except JrError as exc:
            if exc.code == "NOT_FOUND":
                return None
            raise

    async def _eligibility(
        self, ctx: TenantContext, request: dict[str, Any], ack: set[str] | None = None
    ) -> tuple[eligibility.Eligibility, eligibility.RunSnapshot]:
        snap = await eligibility.load(self.deps.campaign_repo, ctx, request["runId"])
        eligibility.attach_rules(snap, await self._run_rules(ctx, request["runId"]))
        return eligibility.evaluate(snap, ack), snap

    async def export_readiness(self, ctx: TenantContext, run_id: str) -> dict[str, dict[str, bool]]:
        """009 listing pack port: eligible assets, and whether an open item (MAJOR without a
        confirmation, unacknowledged severity 2) must be resolved in the export action sheet
        before `approve_by_export` can succeed. Run-level items apply to every asset."""
        snap = await eligibility.load(self.deps.campaign_repo, ctx, run_id)
        eligibility.attach_rules(snap, await self._run_rules(ctx, run_id))
        elig = eligibility.evaluate(snap)
        run_level = any(i.get("composedAssetId") is None for i in elig.open_items)
        flagged = {i.get("composedAssetId") for i in elig.open_items}
        return {
            a["composedAssetId"]: {
                "eligible": True,
                "needsConfirmation": run_level or a["composedAssetId"] in flagged,
            }
            for a in elig.eligible
        }

    async def get(self, ctx: TenantContext, approval_id: str) -> dict[str, Any]:
        await self._load(ctx, approval_id)
        async with self._lock(approval_id):
            return await self._get_locked(ctx, approval_id)

    async def _get_locked(self, ctx: TenantContext, approval_id: str) -> dict[str, Any]:
        request, etag = await self._load(ctx, approval_id)
        request, etag = await self.recover(ctx, request, etag)
        if request["state"] == "approved":
            if request.get("effects") == "pending":
                request, etag = await self._apply_effects(ctx, request, etag)
            return self.view(ctx, request, etag, None)
        elig, _ = await self._eligibility(ctx, request)
        current = {a["composedAssetId"]: a["contentHash"] for a in elig.eligible}
        if not self.deps.flow.is_terminal(request["state"]) and current != self._frozen(request):
            # FR-009: the view reloads the current assets; decisions compare against this freeze.
            self._freeze(request, int(request.get("round") or 0), elig)
            request["excluded"] = elig.excluded
            try:
                etag = await self.deps.repo.replace(ctx, request, etag)
            except PreconditionFailed:
                request, etag = await self._load(ctx, approval_id)
        return self.view(ctx, request, etag, elig)

    async def for_run(self, ctx: TenantContext, run_id: str) -> dict[str, Any]:
        run = await self._run(ctx, run_id)
        if run.kind == "campaign_replay":
            return self.not_applicable(run_id, "replay")
        found = await self.deps.repo.by_run(ctx, run_id)
        if found is None:
            if run.state not in ("succeeded",):
                return self.not_applicable(run_id, "run_not_succeeded")
            return self.not_applicable(run_id, "no_composed_assets")
        return await self.get(ctx, found[0]["id"])

    # Creation (save hook) ---------------------------------------------------------------------

    async def create_for_result(
        self, ctx: TenantContext, result: dict[str, Any], run_audit: dict[str, Any]
    ) -> dict[str, Any] | None:
        """Idempotent per result; None when the result is not applicable."""
        run_id = result["runId"]
        if result.get("replay") or not result.get("composedAssetIds"):
            return None
        run = await self.deps.runs.get(ctx, run_id)
        run_input = dict(run.input or {}) if run is not None else {}
        approval_id = approval_id_for(result["resultId"])
        existing = await self.deps.repo.get(ctx, approval_id)
        if existing is not None:
            return existing[0]
        snapshot = await self.deps.campaign_repo.list_run_docs(
            ctx, run_id, "campaign_brand_snapshot"
        )
        brand = snapshot[0] if snapshot else {}
        product = (brand.get("product") or {}).get("name") or (brand.get("product") or {}).get(
            "productName"
        )
        now = iso()
        request: dict[str, Any] = {
            "id": approval_id,
            "approvalId": approval_id,
            "runId": run_id,
            "resultId": result["resultId"],
            "brandId": str(brand.get("brandId") or ""),
            "policy": {
                "workflowVersion": self.deps.flow.version,
                "steps": list(self.deps.flow.policy_steps),
            },
            "state": "pending_approval",
            "round": 0,
            "runStartedBy": run.requestedBy if run is not None else ctx.user_id,
            "assets": [],
            "excluded": [],
            "revisionOf": run_input.get("revisionOf"),
            "supersededBy": None,
            "decisions": [],
            "sealedRecords": [],
            "libraryIndexing": "none",
            "libraryAttempts": 0,
            "createdAt": now,
            "decidedAt": None,
            "titleKey": "approval.title.campaign" if product else "approval.title.fallback",
            "titleParams": {"product": str(product)[:80]} if product else {},
            # FR-058 run audit (ids, hashes, enums and numbers only), copied for sealing.
            "runAudit": {
                k: run_audit.get(k)
                for k in (
                    "rulesPacks",
                    "rubric",
                    "models",
                    "deployments",
                    "engineRequested",
                    "engineServed",
                    "engineSwitches",
                    "cost",
                    "loopsUsed",
                    "loopCap",
                    "referenceAssetIds",
                    "kitVersion",
                )
                if k in run_audit
            },
        }
        elig, _ = await self._eligibility(ctx, request)
        self._freeze(request, 0, elig)
        request["excluded"] = elig.excluded
        try:
            await self.deps.repo.create(ctx, request)
        except Conflict:
            found = await self.deps.repo.get(ctx, approval_id)
            return found[0] if found else None
        await self.deps.writer.record(
            ctx,
            "approval.created",
            f"approval:{approval_id}",
            after={"approvalId": approval_id, "runId": run_id, "state": "pending_approval"},
        )
        if request.get("revisionOf"):
            await self._supersede(ctx, request["revisionOf"], approval_id)
        recipient = request["runStartedBy"] if not ctx.system else request["runStartedBy"]
        await self.notifications.ready_for_approval(
            ctx, recipient, approval_id, run_id, str(product) if product else None
        )
        return request

    async def _supersede(self, ctx: TenantContext, old_id: str, new_id: str) -> None:
        """FR-022: the revised request becomes `withdrawn` (action `superseded`, system)."""
        for _ in range(3):
            found = await self.deps.repo.get(ctx, old_id)
            if found is None:
                return
            request, etag = found
            transition = self.deps.flow.find(request["state"], "superseded")
            if transition is None:
                return
            now = iso()
            request["decisions"] = [
                *(request.get("decisions") or []),
                {
                    "decisionId": f"d-{ulid()}",
                    "action": "superseded",
                    "fromState": request["state"],
                    "toState": transition.to_state,
                    "round": int(request.get("round") or 0),
                    "actorId": "system",
                    "actorName": "system",
                    "actorRole": "system",
                    "at": now,
                    "supersededBy": new_id,
                },
            ]
            request.update(state=transition.to_state, supersededBy=new_id, decidedAt=now)
            try:
                await self.deps.repo.replace(ctx, request, etag)
            except PreconditionFailed:
                continue
            await approved_assets.mirror_result(
                self.deps.campaign_repo, ctx, request, transition.to_state
            )
            await self.deps.writer.record(
                ctx,
                "approval.withdrawn",
                f"approval:{old_id}",
                after={"approvalId": old_id, "state": "withdrawn", "supersededBy": new_id},
            )
            return

    # Decisions --------------------------------------------------------------------------------

    def _check_version(self, request: dict[str, Any], etag: str, body: dict[str, Any]) -> None:
        if body.get("etag") != etag or int(body.get("round", -1)) != int(request.get("round") or 0):
            raise JrError(
                "APPROVAL_CONFLICT",
                details={"state": request["state"], "round": int(request.get("round") or 0)},
            )

    async def decide(
        self, ctx: TenantContext, approval_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        action = body.get("action")
        role = self._role(ctx)
        async with self._lock(approval_id):
            request, etag = await self._load(ctx, approval_id)
            request, etag = await self.recover(ctx, request, etag)
            self._check_version(request, etag, body)
            transition = self.deps.flow.transition(request["state"], str(action), role)
            if ctx.demo and not transition.demo_allowed:
                raise JrError("DEMO_READ_ONLY")
            with approval_span(
                "decide",
                ctx.tenant_id,
                approval=approval_id,
                action=action,
                state=request["state"],
                round=int(request.get("round") or 0),
            ):
                if action == APPROVE:
                    return await self._approve(ctx, request, etag, body, transition)
                if action == "seller_revise":
                    return await self._revise(ctx, request, etag, body, transition.to_state)
                return await self._withdraw(ctx, request, etag, body, transition)

    async def _decision(
        self, ctx: TenantContext, request: dict[str, Any], action: str, to_state: str, rnd: int
    ) -> dict[str, Any]:
        return {
            "decisionId": f"d-{ulid()}",
            "action": action,
            "fromState": request["state"],
            "toState": to_state,
            "round": rnd,
            "actorId": ctx.user_id,
            "actorName": await self._actor_name(ctx.user_id),
            "actorRole": "system" if ctx.system else "owner",
            "at": iso(),
            "demo": ctx.demo,
        }

    async def _commit(self, ctx: TenantContext, request: dict[str, Any], etag: str) -> str:
        try:
            return await self.deps.repo.replace(ctx, request, etag)
        except PreconditionFailed as exc:
            raise JrError(
                "APPROVAL_CONFLICT",
                details={"state": request["state"], "round": int(request.get("round") or 0)},
            ) from exc

    async def _withdraw(self, ctx, request, etag, body, transition) -> dict[str, Any]:
        comment = (body.get("comment") or "").strip() or None
        if comment and len(comment) > (transition.comment_max or 200):
            raise JrError(
                "APPROVAL_COMMENT_REQUIRED",
                details={"action": "withdraw", "min": 0, "max": transition.comment_max or 200},
            )
        rnd = int(request.get("round") or 0)
        decision = await self._decision(ctx, request, "withdraw", transition.to_state, rnd)
        decision["comment"] = comment
        request["decisions"] = [*(request.get("decisions") or []), decision]
        request.update(state=transition.to_state, decidedAt=decision["at"])
        etag = await self._commit(ctx, request, etag)
        await self._after_decision(ctx, request, "approval.withdrawn")
        return self.view(ctx, request, etag, (await self._eligibility(ctx, request))[0])

    async def _revise(self, ctx, request, etag, body, to_state) -> dict[str, Any]:
        chips, note = revision.validate(body.get("reasonChips"), body.get("note"))
        rnd = int(request.get("round") or 0) + 1
        elig, _ = await self._eligibility(ctx, request)
        decision = await self._decision(ctx, request, "seller_revise", to_state, rnd)
        decision.update(reasonChips=chips, note=note)
        request["decisions"] = [*(request.get("decisions") or []), decision]
        self._freeze(request, rnd, elig)
        request.update(state=to_state, round=rnd, decidedAt=decision["at"], excluded=elig.excluded)
        etag = await self._commit(ctx, request, etag)
        record_lead_time(_seconds_between(request.get("createdAt"), decision["at"]), "revise")
        await self._forward_chips(ctx, request, chips)
        await self._after_decision(ctx, request, "approval.seller_revised")
        return self.view(ctx, request, etag, elig)

    async def _forward_chips(self, ctx: TenantContext, request: dict[str, Any], chips: list[str]):
        """Chips mapped to 006 reason chips update the brand preset weights (FR-014)."""
        mapped = revision.mapped_006(chips)
        if not mapped:
            return
        from app.campaign import preferences

        repo = self.deps.campaign_repo
        try:
            result = await repo.get_doc(ctx, request["resultId"], "campaign_result") or {}
            cand_id = result.get("pickedCandidateId") or result.get("candidateId")
            if not cand_id:
                return
            candidate = await repo.get_doc(ctx, cand_id, "campaign_candidate")
            if candidate is None:
                return
            await preferences.record_chips(
                repo,
                ctx,
                request["runId"],
                [{"candidateId": cand_id, "chip": c} for c in mapped],
                {cand_id: candidate},
            )
        except Exception:  # noqa: BLE001 - preference learning never blocks a decision
            logger.warning("revision chips not forwarded for %s", request["id"])

    async def _approve(self, ctx, request, etag, body, transition) -> dict[str, Any]:
        """`approve_by_export` (FR-057): the owner's explicit download, ZIP or share action is the
        approval. Gates as before; the files are delivered by 009 only after this commits."""
        to_state = transition.to_state
        methods = transition.methods or EXPORT_METHODS
        method = body.get("method")
        if method not in methods:
            raise JrError("APPROVAL_METHOD_REQUIRED", details={"allowed": list(methods)})
        ack = set(body.get("acknowledgeSafetyReview") or [])
        elig, snap = await self._eligibility(ctx, request, ack)
        targets = list(dict.fromkeys(body.get("composedAssetIds") or []))
        eligible_ids = elig.by_id()
        if any(t not in eligible_ids for t in targets):
            raise JrError("APPROVAL_METHOD_REQUIRED", details={"allowed": list(methods)})
        if not elig.eligible:
            raise JrError(
                "APPROVAL_NO_ELIGIBLE_ASSETS",
                details={
                    "excluded": [
                        {"channelId": e["channelId"], "reason": e["reason"]} for e in elig.excluded
                    ]
                },
            )
        frozen = self._frozen(request)
        stale = [
            a["channelId"]
            for a in elig.eligible
            if frozen.get(a["composedAssetId"], a["contentHash"]) != a["contentHash"]
            or a["composedAssetId"] not in frozen
        ]
        if stale:
            # Re-freeze so the reloaded view shows (and can approve) the current assets.
            self._freeze(request, int(request.get("round") or 0), elig)
            request["excluded"] = elig.excluded
            try:
                await self.deps.repo.replace(ctx, request, etag)
            except PreconditionFailed:
                pass
            raise JrError("APPROVAL_STALE", details={"channelIds": stale})
        if elig.open_items:
            raise JrError(
                "APPROVAL_OPEN_ITEMS",
                details={
                    "items": [
                        {
                            "kind": i["kind"],
                            "ruleId": i.get("ruleId"),
                            "composedAssetId": i.get("composedAssetId"),
                        }
                        for i in elig.open_items
                    ]
                },
            )
        rnd = int(request.get("round") or 0) + 1
        # Sealing marker: `recover` completes this approval only when every listed asset has
        # its sealed record (never a partial set).
        marker = {"round": rnd, "assetIds": [a["composedAssetId"] for a in elig.eligible]}
        etag = await self._commit(ctx, {**request, "sealing": marker}, etag)
        request["sealing"] = marker
        # Requests opened under workflowVersion 1 are approved under the current policy.
        request["policy"] = {
            "workflowVersion": self.deps.flow.version,
            "steps": list(self.deps.flow.policy_steps),
        }
        decision = await self._decision(ctx, request, APPROVE, to_state, rnd)
        decision.update(method=method, exportTargets=targets[:20])
        at = decision["at"]
        decision["acknowledgements"] = [
            {"composedAssetId": a, "kind": "safety_review"}
            for a in sorted(ack)
            if a in elig.by_id()
        ]
        decision["clearances"] = [
            str(c.get("confirmationId") or c.get("id")) for c in snap.confirmations
        ][:50]
        request["decisions"] = [*(request.get("decisions") or []), decision]
        self._freeze(request, rnd, elig)
        request["excluded"] = elig.excluded
        with approval_span(
            "seal", ctx.tenant_id, approval=request["id"], records=len(elig.eligible)
        ):
            sealed = await self._seal(ctx, request, rnd, elig, snap, at)
        request.update(state=to_state, round=rnd, decidedAt=at, sealedRecords=sealed)
        request["libraryIndexing"] = "pending" if self.deps.library is not None else "none"
        request["effects"] = "pending"
        request.pop("sealing", None)
        etag = await self._commit(ctx, request, etag)
        record_lead_time(_seconds_between(request.get("createdAt"), at), "approve")
        await self._record_decision(ctx, request, "approval.approved_by_export", decision)
        request, etag = await self._apply_effects(ctx, request, etag)
        return self.view(ctx, request, etag, None)

    async def _seal(
        self,
        ctx: TenantContext,
        request: dict[str, Any],
        rnd: int,
        elig: eligibility.Eligibility,
        snap: eligibility.RunSnapshot,
        at: str,
    ) -> list[dict[str, Any]]:
        """Seal one record per approved asset (idempotent per `(approvalId, round, asset)`)."""
        existing = {
            r["asset"]["composedAssetId"]: r
            for r in await self.deps.audit.repo.records_for(ctx, request["id"])
            if int((r.get("request") or {}).get("rounds") or 0) == rnd
        }
        run = await self.deps.runs.get(ctx, request["runId"])
        run_doc = run.model_dump(mode="json") if run is not None else {"id": request["runId"]}
        result = await self.deps.campaign_repo.get_doc(ctx, request["resultId"], "campaign_result")
        brand_snaps = await self.deps.campaign_repo.list_run_docs(
            ctx, request["runId"], "campaign_brand_snapshot"
        )
        brand = dict(brand_snaps[0]) if brand_snaps else {}
        brand["name"] = await self._brand_name(ctx) or brand.get("brandId")
        candidates = await self.deps.campaign_repo.list_run_docs(
            ctx, request["runId"], "campaign_candidate"
        )
        chosen_id = (result or {}).get("candidateId")
        chosen = next((c for c in candidates if c.get("id") == chosen_id), None)
        in_loop = list((chosen or {}).get("verdicts") or [])
        names = {}
        for c in snap.confirmations:
            by = str(c.get("confirmedBy") or "")
            if by and by not in names:
                names[by] = await self._actor_name(by)
        acks = {
            a["composedAssetId"]: {"by": ctx.user_id, "at": at}
            for a in request["decisions"][-1].get("acknowledgements") or []
        }
        by_id = {a["id"]: a for a in snap.assets}
        sealed: list[dict[str, Any]] = []
        pending: list[tuple[str, str, dict[str, Any]]] = []
        for item in elig.eligible:
            asset_id = item["composedAssetId"]
            if asset_id in existing:
                rec = existing[asset_id]
                sealed.append(
                    {"composedAssetId": asset_id, "recordId": rec["id"], "seq": rec["seq"]}
                )
                continue
            asset = by_id[asset_id]
            record_id = f"aar-{ulid()}"
            inputs = SealInputs(
                tenant_id=ctx.tenant_id,
                tenant_name=ctx.tenant.display_name,
                request=request,
                decisions=request["decisions"],
                round=rnd,
                run=run_doc,
                result=result or {},
                asset=asset,
                final_verdict=snap.verdicts.get(asset_id),
                in_loop=in_loop,
                confirmations=snap.confirmations,
                confirmer_names=names,
                library_assets=await self._library_assets(ctx, asset, request),
                brand=brand,
                rules_snapshot=snap.rules_snapshot,
                copy_findings=list((snap.copy or {}).get("findings") or []),
                rules_findings=list(snap.rules_findings),
                acknowledgements=acks,
                approved_at=at,
            )
            record = build_record(record_id, inputs)
            validate_record({**record, "chain": _placeholder_chain()})
            pending.append((asset_id, record_id, record))
        for asset_id, record_id, record in pending:
            stored = await self.deps.audit.append(
                ctx,
                "asset.audit_sealed",
                f"approval:{request['id']}",
                doc_type="asset_audit_record",
                body=record,
                doc_id=record_id,
                created_at=at,
            )
            sealed.append(_sealed(asset_id, record_id, stored["seq"]))
        return sealed

    async def _brand_name(self, ctx: TenantContext) -> str | None:
        repo = self.deps.brand_repo
        if repo is None:
            return None
        try:
            found = await repo.get_brand(ctx)
        except Exception:  # noqa: BLE001 - brand id is the fallback
            return None
        return found[0].name if found else None

    async def _library_assets(
        self, ctx: TenantContext, asset: dict[str, Any], request: dict[str, Any]
    ) -> list[dict[str, Any]]:
        ids: dict[str, str] = {}
        for ref in (request.get("runAudit") or {}).get("referenceAssetIds") or []:
            role, _, asset_id = str(ref).partition(":")
            if asset_id:
                ids.setdefault(asset_id, role or "reference")
        for asset_id in (asset.get("lineage") or {}).get("libraryAssetIds") or []:
            ids.setdefault(str(asset_id), "composition")
        out: list[dict[str, Any]] = []
        for asset_id, role in list(ids.items())[:30]:
            entry: dict[str, Any] = {
                "assetId": asset_id[:60],
                "role": role[:30],
                "category": None,
                "contentHash": "",
                "consentAtUse": "not_applicable",
                "deleted": True,
            }
            found = None
            if self.deps.library_repo is not None:
                try:
                    found = await self.deps.library_repo.get_asset(ctx, asset_id)
                except Exception:  # noqa: BLE001 - recorded as deleted when unreadable
                    found = None
            if found is not None:
                lib = found[0]
                entry.update(
                    category=lib.category,
                    contentHash=lib.fingerprint.sha256,
                    consentAtUse=lib.people.consent,
                    deleted=lib.status == "deleted",
                )
            out.append(entry)
        return out

    async def _record_decision(
        self,
        ctx: TenantContext,
        request: dict[str, Any],
        action: str,
        decision: dict[str, Any] | None = None,
    ):
        after: dict[str, Any] = {
            "approvalId": request["id"],
            "state": request["state"],
            "round": int(request.get("round") or 0),
        }
        if decision is not None and decision.get("method"):
            after.update(
                method=decision["method"],
                exportTargets=list(decision.get("exportTargets") or []),
                assetIds=list(self._frozen(request)),
            )
        await self.deps.writer.record(ctx, action, f"approval:{request['id']}", after=after)

    async def _after_decision(self, ctx: TenantContext, request: dict[str, Any], action: str):
        state = request["state"]
        await approved_assets.mirror_result(self.deps.campaign_repo, ctx, request, state)
        await self.deps.writer.record(
            ctx,
            action,
            f"approval:{request['id']}",
            after={
                "approvalId": request["id"],
                "state": state,
                "round": int(request.get("round") or 0),
            },
        )
        ids = [a["composedAssetId"] for a in request.get("assets") or []]
        await approved_assets.notify_listener(
            self.deps.listener, ctx, request["runId"], list(dict.fromkeys(ids)), state
        )

    async def _apply_effects(
        self, ctx: TenantContext, request: dict[str, Any], etag: str
    ) -> tuple[dict[str, Any], str]:
        """Idempotent post-commit effects of an approval (asset marks, result mirror, 011
        listener, library indexing). Tracked by `effects` so a failure is retried on the next
        read of the request."""
        asset_ids = list(self._frozen(request))
        await approved_assets.mark_approved(
            self.deps.campaign_repo, ctx, request["id"], asset_ids, request["decidedAt"]
        )
        await approved_assets.mirror_result(self.deps.campaign_repo, ctx, request, "approved")
        await approved_assets.notify_listener(
            self.deps.listener, ctx, request["runId"], asset_ids, "approved"
        )
        try:
            etag = await self.deps.repo.replace(ctx, {**request, "effects": "done"}, etag)
            request["effects"] = "done"
        except PreconditionFailed:
            request, etag = await self._load(ctx, request["id"])
        self.schedule_indexing(ctx, request["id"])
        return request, etag

    # Recovery ---------------------------------------------------------------------------------

    async def recover(
        self, ctx: TenantContext, request: dict[str, Any], etag: str
    ) -> tuple[dict[str, Any], str]:
        """Complete an approval whose records were sealed but whose commit did not happen."""
        if self.deps.flow.is_terminal(request["state"]):
            return request, etag
        nxt = int(request.get("round") or 0) + 1
        marker = request.get("sealing") or {}
        if int(marker.get("round") or 0) != nxt or not marker.get("assetIds"):
            return request, etag
        by_asset = {
            r["asset"]["composedAssetId"]: r
            for r in await self.deps.audit.repo.records_for(ctx, request["id"])
            if int((r.get("request") or {}).get("rounds") or 0) == nxt
        }
        if any(a not in by_asset for a in marker["assetIds"]):
            return request, etag  # partial seal: never commit a subset
        records = [by_asset[a] for a in marker["assetIds"]]
        decision = (records[0].get("decisions") or [])[-1:] or []
        approve = next((d for d in decision if d.get("action") in (APPROVE, LEGACY_APPROVE)), None)
        if approve is None:
            return request, etag
        at = records[0]["sealedAt"]
        restored = {
            "decisionId": f"d-{ulid()}",
            "action": APPROVE,
            "fromState": request["state"],
            "toState": "approved",
            "round": nxt,
            "actorId": approve.get("actorId"),
            "actorName": approve.get("actorName"),
            "actorRole": approve.get("actorRole") or "owner",
            "at": approve.get("at") or at,
        }
        if approve.get("method"):
            restored.update(
                method=approve["method"], exportTargets=list(approve.get("exportTargets") or [])
            )
        request["decisions"] = [*(request.get("decisions") or []), restored]
        request["assets"] = [
            a for a in request.get("assets") or [] if int(a.get("round") or 0) != nxt
        ] + [
            {
                "round": nxt,
                "composedAssetId": r["asset"]["composedAssetId"],
                "channelId": r["asset"]["channelId"],
                "contentHash": r["asset"]["contentHash"],
            }
            for r in records
        ]
        request.update(
            state="approved",
            round=nxt,
            decidedAt=at,
            sealedRecords=[
                {
                    "composedAssetId": r["asset"]["composedAssetId"],
                    "recordId": r["id"],
                    "seq": r["seq"],
                }
                for r in records
            ],
            libraryIndexing="pending" if self.deps.library is not None else "none",
            effects="pending",
        )
        request.pop("sealing", None)
        try:
            etag = await self.deps.repo.replace(ctx, request, etag)
        except PreconditionFailed:
            found = await self._load(ctx, request["id"])
            return found
        logger.warning("approval %s recovered after an interrupted seal", request["id"])
        await self._record_decision(ctx, request, "approval.approved_by_export", restored)
        return await self._apply_effects(ctx, request, etag)

    # Clearances -------------------------------------------------------------------------------

    async def clear(
        self, ctx: TenantContext, approval_id: str, body: dict[str, Any]
    ) -> dict[str, Any]:
        self._role(ctx)
        async with self._lock(approval_id):
            request, etag = await self._load(ctx, approval_id)
            if self.deps.flow.is_terminal(request["state"]):
                raise JrError(
                    "APPROVAL_INVALID_TRANSITION",
                    details={"state": request["state"], "action": "confirm"},
                )
            _, snap = await self._eligibility(ctx, request)
            findings = eligibility.run_findings(snap)
            fp = str(body.get("findingFingerprint") or "")
            finding = findings.get(fp)
            if finding is None or (body.get("ruleId") and body["ruleId"] != finding.get("ruleId")):
                raise JrError("FINDING_NOT_OPEN")
            if finding.get("severity") != "MAJOR":
                raise JrError("RULE_NOT_OVERRIDABLE", details={"ruleId": finding.get("ruleId")})
            if any(c.get("findingFingerprint") == fp for c in snap.confirmations):
                raise JrError("FINDING_NOT_OPEN")
            text_ids: frozenset[str] = frozenset()
            if self.deps.rules is not None and hasattr(self.deps.rules, "_text_reason_ids"):
                run = await self._run(ctx, request["runId"])
                text_ids = self.deps.rules._text_reason_ids(ctx, run)
            doc = await self.confirmations.confirm(
                ctx,
                request["runId"],
                finding,
                str(body.get("reasonId") or ""),
                body.get("reasonText"),
                text_ids,
            )
            await self.deps.writer.record(
                ctx,
                "approval.cleared",
                f"approval:{approval_id}",
                after={
                    "approvalId": approval_id,
                    "kind": "confirm",
                    "confirmationId": doc.get("confirmationId") or doc.get("id"),
                    "ruleId": finding.get("ruleId"),
                },
            )
            elig, _ = await self._eligibility(ctx, request)
            return self.view(ctx, request, etag, elig)

    # Revision prefill -------------------------------------------------------------------------

    async def revision_prefill(self, ctx: TenantContext, approval_id: str) -> dict[str, Any]:
        request, _ = await self._load(ctx, approval_id)
        if request["state"] != "changes_requested":
            raise JrError(
                "APPROVAL_INVALID_TRANSITION",
                details={"state": request["state"], "action": "seller_revise"},
            )
        run = await self._run(ctx, request["runId"])
        last = next(
            (d for d in reversed(request.get("decisions") or []) if d["action"] == "seller_revise"),
            None,
        )
        return revision.prefill(dict(run.input or {}), approval_id, last)

    async def validate_revision_of(
        self, ctx: TenantContext, approval_id: str, brand_id: str | None = None
    ) -> None:
        """Admission check for `brief.revisionOf` (same tenant, `changes_requested`)."""
        found = await self.deps.repo.get(ctx, approval_id)
        if found is None or found[0]["state"] != "changes_requested":
            raise JrError("APPROVAL_REVISION_INVALID")
        if brand_id and found[0].get("brandId") and found[0]["brandId"] != brand_id:
            raise JrError("APPROVAL_REVISION_INVALID")

    # Library indexing (R15) -------------------------------------------------------------------

    def schedule_indexing(self, ctx: TenantContext, approval_id: str) -> None:
        if self.deps.library is None:
            return
        task = asyncio.create_task(self.index_library(ctx, approval_id))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def index_library(self, ctx: TenantContext, approval_id: str) -> str:
        library = self.deps.library
        if library is None:
            return "none"
        for attempt in range(LIBRARY_ATTEMPTS):
            found = await self.deps.repo.get(ctx, approval_id)
            if found is None:
                return "none"
            request, etag = found
            if request.get("libraryIndexing") != "pending":
                return str(request.get("libraryIndexing"))
            result = await self.deps.campaign_repo.get_doc(
                ctx, request["resultId"], "campaign_result"
            )
            candidate = (result or {}).get("pickedCandidateId") or (result or {}).get("candidateId")
            try:
                for asset_id in self._frozen(request):
                    await library.add_approved(ctx, asset_id, candidate)
                status = "done"
            except Exception:  # noqa: BLE001 - retried, never undoes the approval
                logger.warning(
                    "library indexing attempt %s failed for %s", attempt + 1, approval_id
                )
                status = "failed" if attempt == LIBRARY_ATTEMPTS - 1 else "pending"
            attempts = int(request.get("libraryAttempts") or 0) + 1
            try:
                await self.deps.repo.replace(
                    ctx, {**request, "libraryIndexing": status, "libraryAttempts": attempts}, etag
                )
            except PreconditionFailed:
                continue
            if status != "pending":
                return status
            await asyncio.sleep(0.5 * (attempt + 1))
        return "failed"

    async def resume_indexing(self, ctx: TenantContext) -> int:
        pending = await self.deps.repo.list_indexing(ctx)
        for request in pending:
            self.schedule_indexing(ctx, request["id"])
        return len(pending)

    async def shutdown(self) -> None:
        for task in list(self._tasks):
            task.cancel()


def _sealed(asset_id: str, record_id: str, seq: int) -> dict[str, Any]:
    return {"composedAssetId": asset_id, "recordId": record_id, "seq": seq}


def _placeholder_chain() -> dict[str, Any]:
    return {"seq": 1, "prevHash": "0" * 64, "hash": "0" * 64, "retainUntil": iso()}
