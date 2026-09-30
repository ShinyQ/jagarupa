"""Run kind `brand_kit` (feature 004, research R1): 0 credits, 1 active and a rolling 24 h cap per
tenant, free-text answers through the G1 input gate, then the brand kit workflow. Terminal result
`{brandId, draftId}`; failure codes `BRANDKIT_INPUT_INELIGIBLE`, `BRANDKIT_SYNTHESIS_FAILED`,
`BRANDKIT_VALIDATION_FAILED` (and 001 `SYSTEM_RESTART`)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from pydantic import BaseModel

from app.brand.models import BrandKitRunData
from app.credits.pricing import PlatformConfig
from app.runs.kinds.base import ExecutionContext, KindResult

if TYPE_CHECKING:
    from app.brand.ports import BrandDeps
    from app.brand.service import BrandService
    from app.tenancy.context import TenantContext


class BrandKitKind:
    name = "brand_kit"

    def __init__(self, deps: BrandDeps, service: BrandService) -> None:
        self.deps = deps
        self.service = service

    def validate_input(self, raw: BaseModel | dict[str, Any]) -> BrandKitRunData:
        if isinstance(raw, BrandKitRunData):
            return raw
        if isinstance(raw, BaseModel):
            raw = raw.model_dump(by_alias=True, exclude_none=True)
        return BrandKitRunData.model_validate(raw)

    def estimate_credits(self, data: BaseModel, pricing: PlatformConfig) -> int:  # noqa: ARG002
        return pricing.price(self.name)

    def gate_text(self, data: BaseModel) -> dict[str, str]:
        assert isinstance(data, BrandKitRunData)
        answers = data.answers
        text: dict[str, str] = {}
        if answers and answers.targetBuyer:
            text["targetBuyer"] = answers.targetBuyer
        if answers and answers.toneWords:
            text["toneWords"] = ", ".join(answers.toneWords)
        if data.businessName:
            text["businessName"] = data.businessName
        return text

    async def before_admit(self, ctx: TenantContext, data: BaseModel) -> None:
        await self.service.check_admission(ctx, data)

    async def after_admit(self, ctx: TenantContext, data: BaseModel, run_id: str) -> None:  # noqa: ARG002
        await self.service.claim_run(ctx, run_id)

    async def execute(self, run: ExecutionContext, data: BaseModel) -> KindResult:
        from app.brand.pipeline.workflow import run_kit

        assert isinstance(data, BrandKitRunData)
        return await run_kit(self.deps, run, data)
