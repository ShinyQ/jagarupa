"""Audit record (FR-063): tenant creation, settings changes, demo refusals, G1 blocks.

Stored in `audit` (HPK `/tenantId,/id`) through the 010 chained `AuditService`. Writing never
breaks the caller: failures are logged.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from app.audit.repository import AuditRepository, CosmosAuditRepository
from app.audit.service import AuditService

if TYPE_CHECKING:
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)

AUDIT_ACTIONS = {
    "tenant.created",
    "settings.updated",
    "demo.refused",
    # Seeded password sign-in (001 FR-005a), `_platform` partition, success and failure.
    "auth.password_login",
    "g1.blocked",
    "library.asset_deleted",
    "library.consent_changed",
    "library.asset_quarantined",
    "library.safety_confirmed",
    "library.sku_merged",
    "library.sku_split",
    "library.duplicate_overridden",
    "brand.kit_confirmed",
    "brand.kit_rolled_back",
    "brand.draft_discarded",
    "brand.regulated_updated",
    "brand.autostart_triggered",
    "image.safety_flagged",
    "image.safety_discarded",
    "campaign.run_completed",
    "campaign.pick",
    "campaign.replay_pinned",
    "campaign.replay_unpinned",
    "guardian.evaluated",
    "safety.g3_dropped",
    # 011 campaign library and MCP
    "final_asset.saved",
    "campaign.style_refs_used",
    "mcp.tenant_key_rotated",
    # 009 composer and listing pack export
    "composer.asset_composed",
    "listing_pack.download",
    "listing_pack.download_zip",
    "listing_pack.share_started",
    "rules.major_confirmed",
    "plan.confirmed",
    "plan.edited",
    "plan.cancelled",
    "plan.item_cancelled",
    # 010 approval and audit
    "approval.created",
    "approval.withdrawn",
    "approval.approved_by_export",
    "approval.seller_revised",
    "approval.cleared",
    "asset.audit_sealed",
    "audit.exported",
    "audit.verified",
    "audit.ops_accessed",
    "audit.ops_refused",
    "chain.genesis",
    "chain.checkpoint",
    # 016 evaluation (platform partition `_platform`; no rater identities)
    "eval.run_started",
    "eval.run_cancelled",
    "eval.run_completed",
    "eval.schedule_paused",
    "eval.schedule_resumed",
    "eval.study_created",
    "eval.study_opened",
    "eval.study_closed",
    "eval.invite_issued",
    "eval.invite_revoked",
    "eval.calibration_exported",
    "eval.access_refused",
    "trace.viewed",
    # 013 brand health dashboard (contracts/health/audit-actions.v1.schema.json)
    "rules.precheck_refused",
    "health.exported",
    "health.ops_viewed",
    "health.ops_refused",
}


class AuditWriter:
    """001 writer, now a thin facade over the 010 `AuditService` so every feature's entries are
    chained without call-site changes. Writing never breaks the caller: failures are logged."""

    def __init__(self, repo: AuditRepository, service: AuditService | None = None) -> None:
        self._repo = repo
        self.service = service or AuditService(repo)

    async def record(
        self,
        ctx: TenantContext,
        action: str,
        target: str,
        before: dict[str, Any] | None = None,
        after: dict[str, Any] | None = None,
        actor_provider: str | None = None,
    ) -> None:
        if action not in AUDIT_ACTIONS:
            raise ValueError(f"Unknown audit action {action}")
        try:
            await self.service.append(
                ctx, action, target, before, after, actor_provider=actor_provider
            )
        except Exception:  # noqa: BLE001 - audit must not break the request
            logger.exception("Audit write failed (action=%s)", action)


__all__ = ["AUDIT_ACTIONS", "AuditRepository", "AuditWriter", "CosmosAuditRepository"]
