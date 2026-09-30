"""Default Guardian gate (FR-043): returns `not_evaluated` with no findings until 007 registers
the real gate. `not_evaluated` is never a pass: the run ends with outcome `needs_review`."""

from __future__ import annotations

from typing import TYPE_CHECKING

from app.campaign.models import GuardianVerdict

if TYPE_CHECKING:
    from app.campaign.hooks.base import BrandContext, GuardianStage
    from app.campaign.models import Candidate, StructuredBrief
    from app.tenancy.context import TenantContext


def not_evaluated() -> GuardianVerdict:
    return GuardianVerdict(schemaVersion=1, verdict="not_evaluated", judge="none", findings=[])


class DefaultGuardian:
    async def evaluate(
        self,
        ctx: TenantContext,
        candidate: Candidate,
        structured_brief: StructuredBrief | None,
        brand: BrandContext,
        stage: GuardianStage,
        loop: int,
    ) -> GuardianVerdict:
        del ctx, candidate, structured_brief, brand, stage, loop
        return not_evaluated()
