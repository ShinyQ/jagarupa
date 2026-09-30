"""Run kind `campaign` (feature 006, FR-008, FR-012, FR-013).

Admission (inside the 001 `RunService.start`): `validate_input` (CampaignBrief v1) >
`before_admit` (campaign admission: brand kit, product readiness, engine, render plan and N) >
`image_request` (005 engine resolution and image credits for the render plan) > G1 over the free
text fields (`gate_text`) > reservation > queue. `execute` builds a new workflow per run
(`app.campaign.workflow.run_campaign`).
"""

from __future__ import annotations

import time
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel

from app.campaign import admission
from app.campaign.models import CampaignBrief
from app.campaign.profile import resolve_profile
from app.credits.pricing import PlatformConfig
from app.runs.kinds.base import ExecutionContext, KindResult

if TYPE_CHECKING:
    from app.campaign.admission import AdmissionPlan
    from app.campaign.deps import CampaignDeps
    from app.images.capabilities import RenderPlan
    from app.tenancy.context import TenantContext

PENDING_TTL_SECONDS = 120.0


class CampaignKind:
    name = "campaign"
    produces_images = True

    def __init__(self, deps: CampaignDeps) -> None:
        self.deps = deps
        # Admission plans between `before_admit` and `after_admit` (same brief object), then per
        # admitted run until `execute` takes them. Single api replica (001).
        self._pending: dict[int, tuple[AdmissionPlan, float]] = {}
        self._admitted: dict[str, AdmissionPlan] = {}

    # Admission --------------------------------------------------------------------------------

    def validate_input(self, raw: BaseModel | dict[str, Any]) -> CampaignBrief:
        if isinstance(raw, CampaignBrief):
            return raw
        if isinstance(raw, BaseModel):
            raw = raw.model_dump(by_alias=True, exclude_none=True)
        return CampaignBrief.model_validate(raw)

    def estimate_credits(self, data: BaseModel, pricing: PlatformConfig) -> int:  # noqa: ARG002
        return pricing.price(self.name)

    def gate_text(self, data: BaseModel) -> dict[str, str]:
        assert isinstance(data, CampaignBrief)
        text: dict[str, str] = {}
        for i, fact in enumerate(data.facts or []):
            text[f"facts.{i}"] = fact
        for i, claim in enumerate(data.claims or []):
            text[f"claims.{i}"] = claim
        if data.keyMessage:
            text["keyMessage"] = data.keyMessage
        if data.promo and data.promo.headline:
            text["promo.headline"] = data.promo.headline
        return text

    def _prune(self) -> None:
        now = time.monotonic()
        for key, (_, at) in list(self._pending.items()):
            if now - at > PENDING_TTL_SECONDS:
                self._pending.pop(key, None)

    async def before_admit(self, ctx: TenantContext, data: BaseModel) -> None:
        assert isinstance(data, CampaignBrief)
        self._prune()
        profile = resolve_profile(None)
        plan = await admission.check(self.deps, ctx, data, profile=profile)
        self._pending[id(data)] = (plan, time.monotonic())

    def admission_plan(self, data: BaseModel) -> AdmissionPlan:
        found = self._pending.get(id(data))
        if found is None:
            raise RuntimeError("campaign admission plan missing (before_admit not called)")
        return found[0]

    def image_request(self, data: BaseModel) -> tuple[str | None, bool | None, RenderPlan]:
        assert isinstance(data, CampaignBrief)
        plan = self.admission_plan(data)
        return data.imageEngine, data.allowFallback, plan.render_plan

    async def after_admit(self, ctx: TenantContext, data: BaseModel, run_id: str) -> None:  # noqa: ARG002
        found = self._pending.pop(id(data), None)
        if found is not None:
            self._admitted[run_id] = found[0]

    def take_admitted(self, run_id: str) -> AdmissionPlan | None:
        return self._admitted.pop(run_id, None)

    # Execution --------------------------------------------------------------------------------

    async def execute(self, run: ExecutionContext, data: BaseModel) -> KindResult:
        from app.campaign.workflow import run_campaign

        assert isinstance(data, CampaignBrief)
        return await run_campaign(self.deps, run, data, self.take_admitted(run.run_id))
