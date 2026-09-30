"""Default save and approval hook (FR-057): stores the `campaign_result` record with approval
`pending_approval`. Nothing is published or exported; 010 replaces it with the approval flow."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from app.campaign.hooks.base import SaveResult
from app.core.ids import iso

if TYPE_CHECKING:
    from app.campaign.repository import CampaignRepository
    from app.tenancy.context import TenantContext


class DefaultSaveApproval:
    def __init__(self, repo: CampaignRepository) -> None:
        self.repo = repo

    async def save(
        self, ctx: TenantContext, result: dict[str, Any], audit: dict[str, Any]
    ) -> SaveResult:
        del audit  # the run kind writes the audit record (FR-058)
        doc = {
            **result,
            "id": result["resultId"],
            "type": "campaign_result",
            "approval": "pending_approval",
            "createdAt": result.get("createdAt") or iso(),
        }
        await self.repo.put_doc(ctx, doc)
        return SaveResult(result_id=result["resultId"], approval="pending_approval")
