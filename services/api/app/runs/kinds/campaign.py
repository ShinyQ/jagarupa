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

from app.campaign import admission, plan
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

    def needs_images(self, data: BaseModel) -> bool:
        """False when every channel is non-generative (FR-037): no engine resolution and 0
        image credits."""
        assert isinstance(data, CampaignBrief)
        try:
            return not plan.skips_generation(list(data.channels))
        except KeyError:
            return True

    def max_active_runs(self, data: BaseModel) -> int:
        """Per-tenant active campaign runs from the campaign profile (FR-012); the run service
        takes the lower of this and the tenant plan."""
        found = self._pending.get(id(data))
        profile = found[0].profile if found is not None else None
        return (profile or resolve_profile(None)).max_active_runs

    def run_block(self, data: BaseModel) -> dict[str, Any]:
        """Initial `campaign` block of the run document (data-model section 1)."""
        found = self._pending.get(id(data))
        admitted = found[0] if found is not None else None
        profile = (admitted.profile if admitted else None) or resolve_profile(
            admitted.brand_resolved.rubric if admitted else None
        )
        n = admitted.n if admitted else profile.n_default
        reason = admitted.n_reason if admitted else "default"
        block: dict[str, Any] = {
            "profile": profile.snapshot(n_chosen=n, n_reason=reason),
            "claimConfirmations": list(admitted.claim_confirmations) if admitted else [],
            "pick": {"state": "none"},
            "loopsUsed": 0,
            "outcome": None,
            "degraded": False,
        }
        if admitted is not None and admitted.voice:
            block["voice"] = dict(admitted.voice)
        if admitted is not None and admitted.rules_fingerprint:
            # 008: pack versions and fingerprint the pre-check ran with (admission record).
            block["rules"] = {
                "packVersions": list(admitted.pack_versions),
                "rulesFingerprint": admitted.rules_fingerprint,
                # Full rule-finding.v1 items: the run rules view reads them (stage `precheck`).
                "precheck": [
                    f.model_dump(exclude_none=True)
                    for f in admitted.precheck
                    if getattr(f, "fingerprint", None)
                ][:60],
            }
        return block

    def image_request(self, data: BaseModel) -> tuple[str | None, bool | None, RenderPlan]:
        assert isinstance(data, CampaignBrief)
        plan = self.admission_plan(data)
        return data.imageEngine, data.allowFallback, plan.render_plan

    async def after_admit(self, ctx: TenantContext, data: BaseModel, run_id: str) -> None:
        found = self._pending.pop(id(data), None)
        if found is not None:
            self._admitted[run_id] = found[0]
            voice_brief_id = getattr(data, "voiceBriefId", None)
            if found[0].voice and voice_brief_id and self.deps.voice is not None:
                await self.deps.voice.mark_used(ctx, voice_brief_id, run_id, self.deps.runs)
            # 008 (FR-048, FR-051): store the pre-check confirmations the run was admitted with.
            from app.rules.confirmations import ConfirmationService

            await ConfirmationService(self.deps.repo, self.deps.audit).record_precheck(
                ctx, run_id, data, found[0].precheck
            )

    def take_admitted(self, run_id: str) -> AdmissionPlan | None:
        return self._admitted.pop(run_id, None)

    # Execution --------------------------------------------------------------------------------

    async def execute(self, run: ExecutionContext, data: BaseModel) -> KindResult:
        from app.campaign.workflow import run_campaign

        assert isinstance(data, CampaignBrief)
        return await run_campaign(self.deps, run, data, self.take_admitted(run.run_id))
