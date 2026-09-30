"""Platform self-test run kind (FR-047): exercises the full lifecycle without any model call."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from app.credits.pricing import PlatformConfig
from app.runs.kinds.base import ExecutionContext, KindResult, RunCancelled, register
from app.runs.models import SelfTestInput

CANCEL_POLL_SECONDS = 0.25


class SelfTestKind:
    name = "self_test"

    def validate_input(self, raw: BaseModel | dict[str, Any]) -> SelfTestInput:
        if isinstance(raw, SelfTestInput):
            return raw
        if isinstance(raw, BaseModel):
            raw = raw.model_dump(by_alias=True)
        return SelfTestInput.model_validate(raw)

    def estimate_credits(self, data: BaseModel, pricing: PlatformConfig) -> int:  # noqa: ARG002
        return pricing.price(self.name)

    def gate_text(self, data: BaseModel) -> dict[str, str]:
        note = getattr(data, "note", None)
        return {"note": note} if note else {}

    async def execute(self, run: ExecutionContext, data: BaseModel) -> KindResult:
        assert isinstance(data, SelfTestInput)
        total = max(1, data.duration_seconds // data.interval_seconds)
        for n in range(1, total + 1):
            waited = 0.0
            while waited < data.interval_seconds:
                if run.cancelled():
                    raise RunCancelled(actual_credits=0)
                step = min(CANCEL_POLL_SECONDS, data.interval_seconds - waited)
                await run.sleep(step)
                waited += step
            await run.emit(
                "run.progress",
                {
                    "step": "self_test.tick",
                    "messageKey": "runs.selfTest.tick",
                    "params": {"n": n, "total": total},
                    "percent": int(n * 100 / total),
                },
            )
        return KindResult(actual_credits=run.reserved, result={"ticks": total})


SELF_TEST = register(SelfTestKind())
