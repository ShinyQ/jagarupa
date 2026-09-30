"""Default final gate (FR-056): `not_evaluated` until 007 registers the final-stage gate."""

from __future__ import annotations

from typing import TYPE_CHECKING

from app.campaign.hooks.guardian import not_evaluated

if TYPE_CHECKING:
    from app.campaign.hooks.base import BrandContext, ComposeResult
    from app.campaign.models import GuardianVerdict
    from app.tenancy.context import TenantContext


class DefaultFinalGate:
    async def evaluate(
        self, ctx: TenantContext, composed: ComposeResult, brand: BrandContext
    ) -> GuardianVerdict:
        del ctx, composed, brand
        return not_evaluated()
