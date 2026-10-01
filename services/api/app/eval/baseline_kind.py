"""Run kind `eval_baseline` (feature 016 T075, FR-051, FR-057, research R9).

The raw arm of a preference study: one `ImageService.render` generate call per brief on
`gpt-image-2`, quality `medium`, 1024x1024, with the naive prompt built from the study template,
no references and no post-processing. The input `{studyId, briefId, prompt}` is built only by the
study service with the eval tenant system context; browsers cannot start this kind (it is not in
the `POST /api/v1/runs` kind list and admission refuses any non-system or non-eval context).
The raw output is copied to `platform/eval/studies/<studyId>/raw/` and attached to the study as a
normalized stimulus; it is never saved to a tenant library.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from pydantic import BaseModel, ConfigDict, Field

from app.core.errors import JrError
from app.images.capabilities import ImageOp, RenderPlan, RenderTarget
from app.runs.kinds.base import ExecutionContext, KindResult, RunFailed

if TYPE_CHECKING:
    from app.credits.pricing import PlatformConfig
    from app.services import Services
    from app.tenancy.context import TenantContext

KIND = "eval_baseline"
ENGINE = "gpt-image-2"
QUALITY = "medium"
SIZE = 1024
_EXT = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}


class EvalBaselineInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    studyId: str = Field(pattern=r"^st-[0-9A-Za-z_-]{6,60}$")
    briefId: str = Field(pattern=r"^GB-[0-9]{2}$")
    prompt: str = Field(min_length=8, max_length=600)


def baseline_target() -> RenderTarget:
    return RenderTarget(ratio="1:1", width=SIZE, height=SIZE)


class EvalBaselineKind:
    name = KIND
    produces_images = True

    def __init__(self, services: Services) -> None:
        self.services = services

    def validate_input(self, raw: BaseModel | dict[str, Any]) -> EvalBaselineInput:
        if isinstance(raw, EvalBaselineInput):
            return raw
        if isinstance(raw, BaseModel):
            raw = raw.model_dump()
        return EvalBaselineInput.model_validate(raw)

    def estimate_credits(self, data: BaseModel, pricing: PlatformConfig) -> int:  # noqa: ARG002
        return int(pricing.run_kind_prices.get(self.name, 0))

    def gate_text(self, data: BaseModel) -> dict[str, str]:  # noqa: ARG002
        # Server-built prompt from golden brief facts; no user text reaches this kind.
        return {}

    def image_request(self, data: BaseModel) -> tuple[str, bool, RenderPlan]:  # noqa: ARG002
        plan = RenderPlan(
            targets=[baseline_target()],
            drafts_per_target=0,
            finals_per_target=1,
            refine_cap=0,
            expected_refines=0,
        )
        return ENGINE, False, plan

    async def before_admit(self, ctx: TenantContext, data: BaseModel) -> None:  # noqa: ARG002
        if not ctx.system or ctx.tenant_id != self.services.settings.eval_tenant_id:
            raise JrError("VALIDATION_ERROR", details={"fields": {"kind": "not allowed"}})

    async def execute(self, run: ExecutionContext, data: BaseModel) -> KindResult:
        from app.eval.studies import STUDY_PREFIX, get_studies
        from app.images.service import RenderRun

        assert isinstance(data, EvalBaselineInput)
        assert run.image is not None
        images = self.services.images
        storage = self.services.campaign_storage
        blobs = self.services.eval_blobs
        if images is None or storage is None or blobs is None:
            raise RunFailed("ENGINE_UNAVAILABLE", reason="baseline_not_configured")
        state = RenderRun(
            run_id=run.run_id,
            emit=run.emit,
            cancelled=run.cancelled,
            image=run.image,
            reserved_image_credits=run.reserved,
        )
        op = ImageOp(
            stage="final",
            operation="generate",
            prompt=data.prompt,
            target=baseline_target(),
            quality=QUALITY,
        )
        try:
            result = await images.render(run.ctx, state, op)
        finally:
            run.image["actual"] = state.actual(images.pricing)
        raw = await storage.read_generation(run.ctx, result.raw_ref)
        ext = _EXT.get(_mime(raw), "png")
        original = f"{STUDY_PREFIX}{data.studyId}/raw/{data.briefId}.{ext}"
        await blobs.put(original, raw, _mime(raw))
        await get_studies(self.services).attach_raw(data.studyId, data.briefId, raw, original)
        actual = state.actual(images.pricing)
        return KindResult(
            actual_credits=actual["credits"],
            result={"briefId": data.briefId, "engineId": result.engine_id},
            cost_usd=actual["usd"],
        )


def _mime(data: bytes) -> str:
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return "image/png"
