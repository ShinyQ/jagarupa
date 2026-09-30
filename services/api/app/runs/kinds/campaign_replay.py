"""Run kind `campaign_replay` (T073, FR-068, research R13).

Plays a pinned replay back: the recorded event sequence is re-emitted with its relative timing
compressed to at most 90 s. It costs 0 credits and calls no hook, agent or image engine; the
terminal result is the source result with `replay: true`. Pick, chips, approval and export are
refused on replay runs by the campaign service (`REPLAY_ACTION_UNAVAILABLE`).
"""

from __future__ import annotations

import time
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel, ValidationError

from app.campaign import replay
from app.campaign.models import CampaignReplayInput, CampaignResult, new_id
from app.runs.kinds.base import ExecutionContext, KindResult, RunCancelled
from app.runs.models import EVENT_TYPES

if TYPE_CHECKING:
    from app.campaign.deps import CampaignDeps
    from app.credits.pricing import PlatformConfig
    from app.tenancy.context import TenantContext

PENDING_TTL_SECONDS = 120.0


def replay_result(source: dict[str, Any] | None) -> dict[str, Any]:
    """The source result marked `replay: true` (a minimal `none` result when it is missing)."""
    if source:
        try:
            return CampaignResult.model_validate({**source, "replay": True}).model_dump(
                exclude_none=True
            )
        except ValidationError:
            pass
    return CampaignResult(
        resultId=new_id("result"),
        outcome="none",
        loopsUsed=0,
        loopCap=1,
        composition="not_applicable",
        approval="not_applicable",
        replay=True,
    ).model_dump(exclude_none=True)


class CampaignReplayKind:
    name = "campaign_replay"
    produces_images = False

    def __init__(self, deps: CampaignDeps) -> None:
        self.deps = deps
        self._pending: dict[int, tuple[str, float]] = {}

    def validate_input(self, raw: BaseModel | dict[str, Any]) -> CampaignReplayInput:
        if isinstance(raw, CampaignReplayInput):
            return raw
        if isinstance(raw, BaseModel):
            raw = raw.model_dump(by_alias=True, exclude_none=True)
        return CampaignReplayInput.model_validate(raw)

    def estimate_credits(self, data: BaseModel, pricing: PlatformConfig) -> int:  # noqa: ARG002
        return 0

    def gate_text(self, data: BaseModel) -> dict[str, str]:  # noqa: ARG002 - no free text
        return {}

    async def before_admit(self, ctx: TenantContext, data: BaseModel) -> None:
        assert isinstance(data, CampaignReplayInput)
        now = time.monotonic()
        for key, (_, at) in list(self._pending.items()):
            if now - at > PENDING_TTL_SECONDS:
                self._pending.pop(key, None)
        head = await replay.get_head(self.deps, ctx, data.replayId)
        self._pending[id(data)] = (head["sourceRunId"], now)

    def run_block(self, data: BaseModel) -> dict[str, Any]:
        assert isinstance(data, CampaignReplayInput)
        found = self._pending.get(id(data))
        return {"replay": {"replayId": data.replayId, "sourceRunId": found[0] if found else None}}

    async def after_admit(self, ctx: TenantContext, data: BaseModel, run_id: str) -> None:  # noqa: ARG002
        self._pending.pop(id(data), None)

    async def execute(self, run: ExecutionContext, data: BaseModel) -> KindResult:
        assert isinstance(data, CampaignReplayInput)
        head = await replay.get_head(self.deps, run.ctx, data.replayId)
        events = await replay.load_events(self.deps, run.ctx, head)
        total = max((int(e["offsetMs"]) for e in events), default=0)
        scale = replay.scale_for(total)
        elapsed = 0.0
        for event in events:
            if event["type"] not in EVENT_TYPES or event["type"] in replay.LIFECYCLE_EVENTS:
                continue
            at = int(event["offsetMs"]) * scale / 1000.0
            if at > elapsed:
                await run.sleep(at - elapsed)
                elapsed = at
            if run.cancelled():
                raise RunCancelled(0)
            await run.emit(event["type"], dict(event["data"]))
        return KindResult(actual_credits=0, result=replay_result(head.get("result")))
