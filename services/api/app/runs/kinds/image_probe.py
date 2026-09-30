"""Run kind `image_probe` (feature 005, FR-057, FR-058): one draft-quality image from a fixed,
text-free and people-free scene through the full path (admission, credits, fair queue, pacer,
safety, storage, usage, events). Base price 0 plus the image credits of a one-draft plan.
Terminal result `{generationId, costIdr, safetyAction}`."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from pydantic import BaseModel

from app.credits.pricing import PlatformConfig
from app.images.capabilities import ImageOp, RenderPlan, RenderTarget
from app.images.scenes import RATIO_TARGETS
from app.runs.kinds.base import ExecutionContext, KindResult
from app.runs.models import ImageProbeInput

if TYPE_CHECKING:
    from app.images.service import ImageService
    from app.tenancy.context import TenantContext


def probe_target(ratio: str) -> RenderTarget:
    width, height = RATIO_TARGETS[ratio]
    return RenderTarget(ratio=ratio, width=width, height=height)


class ImageProbeKind:
    name = "image_probe"
    produces_images = True

    def __init__(self, images: ImageService, platform: PlatformConfig) -> None:
        self.images = images
        self.platform = platform

    def validate_input(self, raw: BaseModel | dict[str, Any]) -> ImageProbeInput:
        if isinstance(raw, ImageProbeInput):
            data = raw
        else:
            if isinstance(raw, BaseModel):
                raw = raw.model_dump(by_alias=True, exclude_none=True)
            data = ImageProbeInput.model_validate(raw)
        self.images.scenes.get(data.sceneId, data.ratio)  # PROBE_SCENE_UNKNOWN
        return data

    def estimate_credits(self, data: BaseModel, pricing: PlatformConfig) -> int:  # noqa: ARG002
        return pricing.price(self.name)

    def gate_text(self, data: BaseModel) -> dict[str, str]:  # noqa: ARG002
        return {}  # no free text: scenes are a fixed catalog

    def image_request(self, data: BaseModel) -> tuple[str | None, bool | None, RenderPlan]:
        assert isinstance(data, ImageProbeInput)
        plan = RenderPlan(
            targets=[probe_target(data.ratio)],
            drafts_per_target=1,
            finals_per_target=0,
            refine_cap=0,
            expected_refines=0,
        )
        return data.engineId, data.allowFallback, plan

    async def before_admit(self, ctx: TenantContext, data: BaseModel) -> None:  # noqa: ARG002
        return None

    async def execute(self, run: ExecutionContext, data: BaseModel) -> KindResult:
        from app.images.service import RenderRun

        assert isinstance(data, ImageProbeInput)
        assert run.image is not None
        scene = self.images.scenes.get(data.sceneId, data.ratio)
        base = self.platform.price(self.name)
        state = RenderRun(
            run_id=run.run_id,
            emit=run.emit,
            cancelled=run.cancelled,
            image=run.image,
            reserved_image_credits=max(0, run.reserved - base),
        )
        op = ImageOp(
            stage="probe",
            operation="generate",
            prompt=scene.prompt,
            target=probe_target(data.ratio),
        )
        try:
            result = await self.images.render(run.ctx, state, op)
        finally:
            run.image["actual"] = state.actual(self.images.pricing)
        actual = state.actual(self.images.pricing)
        return KindResult(
            actual_credits=base + actual["credits"],
            result={
                "generationId": result.generation_id,
                "costIdr": actual["idr"],
                "safetyAction": result.safety.action,
            },
        )
