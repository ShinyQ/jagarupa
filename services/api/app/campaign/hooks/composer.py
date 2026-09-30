"""Default Composer hook (FR-056): no composed assets until 009 is installed; the result is
marked `composition: pending` (or `not_applicable` when there is nothing to compose)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from app.campaign.hooks.base import ComposeResult

if TYPE_CHECKING:
    from app.campaign.hooks.base import BrandContext, ComposeRun
    from app.campaign.models import Candidate, CopyPack, Finding
    from app.tenancy.context import TenantContext


class DefaultComposer:
    async def compose(
        self,
        ctx: TenantContext,
        candidate: Candidate | None,
        copy: CopyPack | None,
        brand: BrandContext,
        channels: list[str],
        post_fixes: list[Finding],
        *,
        run: ComposeRun | None = None,
    ) -> ComposeResult:
        del ctx, candidate, copy, brand, channels, post_fixes, run
        return ComposeResult(composition="pending")
