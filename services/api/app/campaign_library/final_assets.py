"""Final assets (feature 011, FR-020, FR-021, data-model section 1).

`FinalAssetService.save` turns one composed asset (009) of a finished campaign run into a
`final_asset` record and a search entry of kind `final`. Every field is derived server-side from
the tenant's records; no argument can set an approval state, and `approvalState` changes only
through `apply_decision`, called by the 010 decision listener with a human decision.
"""

from __future__ import annotations

import base64
import hashlib
import logging
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Literal

from app.campaign_library.labels import sanitize_text
from app.core.errors import JrError
from app.core.ids import iso
from app.db.errors import Conflict, PreconditionFailed

if TYPE_CHECKING:
    from app.campaign_library.ports import CampaignLibraryRepository
    from app.campaign_library.search import CampaignSearchIndex
    from app.tenancy.audit import AuditWriter
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)

IDEMPOTENCY = re.compile(r"^(r-[0-9A-Za-z]{10,40}):(ca-[0-9A-Za-z]{10,40})$")
APPROVAL_STATES = frozenset(
    {
        "pending_approval",
        "in_review",
        "awaiting_signoff",
        "changes_requested",
        "approved",
        "rejected",
        "withdrawn",
    }
)
SavedVia = Literal["mcp", "in_process"]


def final_asset_id(idempotency_key: str) -> str:
    digest = hashlib.sha256(idempotency_key.encode("utf-8")).digest()
    return "fa-" + base64.b32encode(digest).decode("ascii").rstrip("=")[:26]


class SaveRefused(Exception):
    """Tool-level refusal carrying the frozen `errorCode` of `save_asset`."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass
class SaveOutcome:
    doc: dict[str, Any]
    created: bool

    def tool_output(self) -> dict[str, Any]:
        return {
            "ok": True,
            "finalAssetId": self.doc["id"],
            "composedAssetId": self.doc["composedAssetId"],
            "campaignId": self.doc.get("campaignId") or "",
            "reviewStatus": self.doc["reviewStatus"],
            "version": int(self.doc.get("version", 1)),
            "indexed": bool(self.doc.get("indexed")),
            "createdAt": self.doc.get("createdAt", ""),
            "errorCode": "",
        }


def refused_output(code: str, composed_asset_id: str = "") -> dict[str, Any]:
    return {
        "ok": False,
        "finalAssetId": "",
        "composedAssetId": composed_asset_id,
        "campaignId": "",
        "reviewStatus": "none",
        "version": 0,
        "indexed": False,
        "createdAt": "",
        "errorCode": code,
    }


def _num(value: Any) -> float | None:
    if isinstance(value, dict):
        value = value.get("score")
    try:
        return None if value is None else float(value)
    except (TypeError, ValueError):
        return None


def derive_review(verdict_doc: dict[str, Any] | None) -> tuple[str, dict[str, Any], list[str]]:
    """`ready_for_approval` only when the final gate passed with no open BLOCKER and no open
    MAJOR flag (FR-020); anything else, including a missing verdict, is `needs_review`."""
    verdict = (verdict_doc or {}).get("verdict") or {}
    if isinstance(verdict, str):
        verdict = {"verdict": verdict}
    findings = [f for f in verdict.get("findings") or [] if f.get("status") not in ("resolved",)]
    blockers = [f for f in findings if str(f.get("severity", "")).upper() == "BLOCKER"]
    flags = sorted(
        {
            str(f.get("ruleId"))
            for f in findings
            if str(f.get("severity", "")).upper() == "MAJOR" and f.get("ruleId")
        }
    )
    brand = _num(verdict.get("score"))
    slop = _num(verdict.get("slopScore") or verdict.get("slop"))
    passed = verdict.get("verdict") == "pass"
    if slop is not None and verdict.get("slopPass") is False:
        flags.append("slop_below_pass")
    safety = (verdict_doc or {}).get("safety") or {}
    if int(safety.get("worstSeverity") or 0) >= 2:
        flags.append("safety_sev2")
    scores = {
        "brand": int(round(brand)) if brand is not None else 0,
        "slop": int(round(slop)) if slop is not None else 0,
        "finalPassed": bool(passed and not blockers),
    }
    ready = passed and not blockers and not flags
    return ("ready_for_approval" if ready else "needs_review"), scores, flags[:20]


class FinalAssetService:
    def __init__(
        self,
        repo: CampaignLibraryRepository,
        search: CampaignSearchIndex | None,
        audit: AuditWriter,
    ) -> None:
        self.repo = repo
        self.search = search
        self.audit = audit

    async def save(
        self,
        ctx: TenantContext,
        composed_asset_id: str,
        idempotency_key: str,
        *,
        run_id: str | None = None,
        saved_via: SavedVia = "mcp",
        actor: str = "mcp:workflow",
    ) -> SaveOutcome:
        """Raises `SaveRefused` with `NOT_FOUND`, `NOT_ELIGIBLE`, `BAD_ARGS` or
        `STORAGE_ERROR`."""
        match = IDEMPOTENCY.match(idempotency_key or "")
        if match is None or match.group(2) != composed_asset_id:
            raise SaveRefused("BAD_ARGS")
        key_run = match.group(1)
        if run_id and run_id != key_run:
            raise SaveRefused("NOT_FOUND")
        composed = await self.repo.get_run_doc(ctx, composed_asset_id, "composed_asset")
        if composed is None or composed.get("runId") != key_run:
            raise SaveRefused("NOT_FOUND")
        run = await self.repo.get_run_doc(ctx, key_run, "run")
        if run is None:
            raise SaveRefused("NOT_FOUND")
        if (
            composed.get("status") != "composed"
            or not composed.get("finalVerdictRef")
            or run.get("kind") != "campaign"
        ):
            raise SaveRefused("NOT_ELIGIBLE")

        final_id = final_asset_id(idempotency_key)
        content_hash = str((composed.get("file") or {}).get("contentHash") or "")
        existing = await self.repo.get_final_asset(ctx, final_id)
        if existing is not None and existing[0].get("contentHash") == content_hash:
            return SaveOutcome(doc=existing[0], created=False)

        verdict = await self.repo.get_run_doc(ctx, composed["finalVerdictRef"], "guardian_verdict")
        review, scores, flags = derive_review(verdict)
        doc = await self._build(
            ctx, final_id, composed, run, idempotency_key, content_hash, review, scores, flags
        )
        doc["savedVia"] = saved_via
        if existing is not None:
            prior, etag = existing
            doc["version"] = min(10, int(prior.get("version", 1)) + 1)
            doc["createdAt"] = prior.get("createdAt", doc["createdAt"])
            # New content was never reviewed: a decision on the old bytes does not carry over.
            doc["approvalState"] = "pending_approval"
        else:
            etag = None
        try:
            await self.repo.put_final_asset(ctx, doc, etag)
        except (Conflict, PreconditionFailed):
            again = await self.repo.get_final_asset(ctx, final_id)
            if again is not None:
                return SaveOutcome(doc=again[0], created=False)
            raise SaveRefused("STORAGE_ERROR") from None
        except Exception as exc:  # noqa: BLE001 - store failures are retryable for the caller
            logger.warning("final asset write failed: %s", type(exc).__name__)
            raise SaveRefused("STORAGE_ERROR") from exc

        await self.audit.record(
            ctx,
            "final_asset.saved",
            target=final_id,
            after={
                "finalAssetId": final_id,
                "composedAssetId": composed_asset_id,
                "runId": key_run,
                "reviewStatus": review,
                "savedVia": saved_via,
                "actor": actor,
            },
            actor_provider="system",
        )
        doc["indexed"] = await self._index(ctx, doc, composed)
        if doc["indexed"]:
            doc["indexedAt"] = iso()
            try:
                current = await self.repo.get_final_asset(ctx, final_id)
                if current is not None:
                    await self.repo.put_final_asset(
                        ctx,
                        {**current[0], "indexed": True, "indexedAt": doc["indexedAt"]},
                        current[1],
                    )
            except Exception:  # noqa: BLE001 - the reconciler re-pushes `indexed: false`
                logger.info("final asset %s indexed flag not persisted", final_id)
        return SaveOutcome(doc=doc, created=True)

    async def _build(
        self,
        ctx: TenantContext,
        final_id: str,
        composed: dict[str, Any],
        run: dict[str, Any],
        idempotency_key: str,
        content_hash: str,
        review: str,
        scores: dict[str, Any],
        flags: list[str],
    ) -> dict[str, Any]:
        run_id = run["id"]
        brief = run.get("input") or {}
        campaign = run.get("campaign") or {}
        results = await self.repo.list_run_docs(ctx, run_id, "campaign_result")
        campaign_id = results[0]["id"] if results else ""
        snapshot: dict[str, Any] | None = None
        snapshot_id = campaign.get("brandSnapshotId")
        if snapshot_id:
            snapshot = await self.repo.get_run_doc(ctx, snapshot_id, "campaign_brand_snapshot")
        brand_id = str((snapshot or {}).get("brandId") or "")
        product = (snapshot or {}).get("product") or {}
        lineage = composed.get("lineage") or {}
        now = iso()
        return {
            "id": final_id,
            "tenantId": ctx.tenant_id,
            "type": "final_asset",
            "brandId": brand_id,
            "runId": run_id,
            "campaignId": campaign_id,
            "composedAssetId": composed["id"],
            "candidateId": composed.get("candidateId") or "",
            "channelId": composed.get("channelId") or "",
            "occasion": brief.get("occasion") or "",
            "goal": brief.get("goal") or "",
            "skuClusterId": brief.get("productSkuClusterId") or "",
            "productNameAtSave": sanitize_text(
                product.get("name") or product.get("productName") or "", 80
            ),
            "presetId": lineage.get("presetId") or brief.get("presetId") or "",
            "scores": scores,
            "flags": flags,
            "reviewStatus": review,
            "approvalState": "pending_approval",
            "styleRefs": list(campaign.get("styleRefs") or [])[:2],
            "idempotencyKey": idempotency_key,
            "version": 1,
            "contentHash": content_hash,
            "indexed": False,
            "createdAt": now,
            "updatedAt": now,
        }

    async def _index(
        self, ctx: TenantContext, doc: dict[str, Any], composed: dict[str, Any]
    ) -> bool:
        if self.search is None:
            return False
        try:
            await self.search.upsert(ctx, [index_document(doc)])
            return True
        except Exception:  # noqa: BLE001 - FR-047: repaired by the reconciler
            logger.info("final asset %s not indexed yet", doc["id"])
            return False

    async def apply_decision(
        self, ctx: TenantContext, composed_asset_id: str, run_id: str, state: str
    ) -> dict[str, Any] | None:
        """010 decision listener entry (FR-021): the only writer of `approvalState`."""
        if state not in APPROVAL_STATES:
            raise JrError("VALIDATION_ERROR", details={"fields": {"state": "unknown"}})
        final_id = final_asset_id(f"{run_id}:{composed_asset_id}")
        for _ in range(3):
            current = await self.repo.get_final_asset(ctx, final_id)
            if current is None:
                return None
            doc, etag = current
            updated = {**doc, "approvalState": state, "updatedAt": iso()}
            try:
                await self.repo.put_final_asset(ctx, updated, etag)
            except PreconditionFailed:
                continue
            if self.search is not None:
                try:
                    await self.search.upsert(ctx, [index_document(updated)])
                except Exception:  # noqa: BLE001 - reconciler repairs within 10 minutes
                    logger.info("final asset %s approval state not indexed", final_id)
            return updated
        return None


def index_document(doc: dict[str, Any]) -> dict[str, Any]:
    """Search entry of kind `final`: ids, enums, numbers and a data-built label only."""
    from app.campaign_library.labels import campaign_label

    return {
        "id": doc["id"],
        "tenantId": doc["tenantId"],
        "kind": "final",
        "status": "ready",
        "isPrimary": True,
        "runId": doc.get("runId") or None,
        "campaignId": doc.get("campaignId") or None,
        "composedAssetId": doc.get("composedAssetId") or None,
        "channelId": doc.get("channelId") or None,
        "occasion": doc.get("occasion") or None,
        "goal": doc.get("goal") or None,
        "brandId": doc.get("brandId") or None,
        "presetId": doc.get("presetId") or None,
        "skuClusterId": doc.get("skuClusterId") or None,
        "productName": doc.get("productNameAtSave") or None,
        "finalScore": float((doc.get("scores") or {}).get("brand") or 0),
        "approvalState": doc.get("approvalState") or "pending_approval",
        "campaignLabel": campaign_label(
            doc.get("productNameAtSave"), doc.get("occasion"), doc.get("goal")
        ),
        "createdAt": doc.get("createdAt"),
    }
