"""Owner confirmation of an open MAJOR finding (T032, FR-013, FR-026, FR-027, research R5).

The clearance calls the 008 `ConfirmationService` in process (owner, status `final`, idempotent
per finding fingerprint, BLOCKER, MINOR and INFO refused with `RULE_NOT_OVERRIDABLE`, pack reason
rules with `other` needing 10 to 300 characters). Approval-time confirmations are allowed for
demo sessions (FR-053 supersedes the 008 HTTP demo refusal only for this path). Guardian findings
that carry no pack are recorded under the pseudo pack `guardian/rubric`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol

from app.rules.confirmations import ConfirmationService

if TYPE_CHECKING:
    from app.campaign.repository import CampaignRepository
    from app.tenancy.audit import AuditWriter
    from app.tenancy.context import TenantContext

GUARDIAN_PACK = "guardian/rubric"


class ConfirmationPort(Protocol):
    async def confirm(
        self,
        ctx: TenantContext,
        run_id: str,
        finding: dict[str, Any],
        reason_id: str,
        reason_text: str | None,
        text_ids: frozenset[str] = frozenset(),
    ) -> dict[str, Any]:
        """Return the stored 008 `rule_confirmation` document."""


class RuleConfirmations:
    """Adapter from the approval clearance to the 008 confirmation service."""

    def __init__(self, repo: CampaignRepository, audit: AuditWriter | None) -> None:
        self.service = ConfirmationService(repo, audit)

    async def confirm(
        self,
        ctx: TenantContext,
        run_id: str,
        finding: dict[str, Any],
        reason_id: str,
        reason_text: str | None,
        text_ids: frozenset[str] = frozenset(),
    ) -> dict[str, Any]:
        body = {**finding, "packId": finding.get("packId") or GUARDIAN_PACK}
        doc, _ = await self.service.create(
            ctx,
            run_id,
            str(finding.get("stage") or "final"),
            body,
            reason_id,
            reason_text,
            text_ids,
        )
        return doc
