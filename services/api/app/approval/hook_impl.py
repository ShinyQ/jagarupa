"""`SaveApprovalHookImpl` (T026, FR-001, FR-022, FR-033): the 010 implementation of the 006
save and approval hook, registered at api startup.

It stores the `campaign_result` exactly like the 006 default, then creates the approval request
(`pending_approval`, idempotent per result), writes `approvalId` on the result, supersedes the
revised request and notifies the owner. Replays and results without composed assets are
`not_applicable` and never get a request.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from app.campaign.hooks.base import SaveResult
from app.campaign.hooks.save_approval import DefaultSaveApproval

if TYPE_CHECKING:
    from app.approval.service import ApprovalService
    from app.campaign.repository import CampaignRepository
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)


class SaveApprovalHookImpl:
    def __init__(self, repo: CampaignRepository, service: ApprovalService) -> None:
        self.repo = repo
        self.service = service
        self._default = DefaultSaveApproval(repo)

    async def save(
        self, ctx: TenantContext, result: dict[str, Any], audit: dict[str, Any]
    ) -> SaveResult:
        saved = await self._default.save(ctx, result, audit)
        doc = await self.repo.get_doc(ctx, saved.result_id, "campaign_result") or {
            **result,
            "id": saved.result_id,
            "type": "campaign_result",
        }
        request = await self.service.create_for_result(ctx, result, audit or {})
        if request is None:
            await self.repo.put_doc(ctx, {**doc, "approval": "not_applicable"})
            return SaveResult(result_id=saved.result_id, approval="not_applicable")
        await self.repo.put_doc(
            ctx, {**doc, "approval": request["state"], "approvalId": request["id"]}
        )
        return SaveResult(result_id=saved.result_id, approval="pending_approval")
