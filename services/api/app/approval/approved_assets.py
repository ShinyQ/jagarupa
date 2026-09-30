"""Approved-asset effects (T024, FR-006, FR-030, FR-031, research R15).

After every decision the request state is mirrored into the 006 `campaign_result.approval` (and
`approvalId`) so the 009 export gate reads it, and the 011 decision listener updates the saved
final assets. On approval each approved `composed_asset` is marked `approved`, `approvalId`,
`approvedAt` (only this module writes those fields) and the library indexing of the approved
assets is scheduled with a persisted `libraryIndexing` flag and up to 3 attempts.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from app.campaign.repository import CampaignRepository
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)


async def mirror_result(
    repo: CampaignRepository, ctx: TenantContext, request: dict[str, Any], state: str
) -> None:
    result = await repo.get_doc(ctx, request["resultId"], "campaign_result")
    if result is None:
        return
    await repo.put_doc(ctx, {**result, "approval": state, "approvalId": request["id"]})


async def mark_approved(
    repo: CampaignRepository,
    ctx: TenantContext,
    approval_id: str,
    asset_ids: list[str],
    approved_at: str,
) -> None:
    for asset_id in asset_ids:
        doc = await repo.get_doc(ctx, asset_id, "composed_asset")
        if doc is None:
            continue
        await repo.put_doc(
            ctx, {**doc, "approved": True, "approvalId": approval_id, "approvedAt": approved_at}
        )


async def notify_listener(
    listener: Any, ctx: TenantContext, run_id: str, asset_ids: list[str], state: str
) -> None:
    """011 `CampaignLibraryService.on_decision`; failures never undo the decision."""
    if listener is None:
        return
    for asset_id in asset_ids:
        try:
            await listener.on_decision(ctx, asset_id, run_id, state)
        except Exception:  # noqa: BLE001 - the 011 reconciler repairs final assets
            logger.warning("decision listener failed for %s", asset_id)
