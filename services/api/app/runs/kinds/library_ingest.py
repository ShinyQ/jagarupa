"""Run kind `library_ingest` (feature 003): 0 credits, runs the library ingest workflow."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from pydantic import BaseModel

from app.credits.pricing import PlatformConfig
from app.library.models import LibraryIngestInput
from app.library.ports import LibraryDeps
from app.runs.kinds.base import ExecutionContext, KindResult


class LibraryIngestKind:
    name = "library_ingest"

    def __init__(self, deps: LibraryDeps) -> None:
        self.deps = deps
        # 004 auto-start hook (research R17): returns the follow-up brand_kit run id, if any.
        self.after_success: Callable[[Any, str], Awaitable[str | None]] | None = None

    def validate_input(self, raw: BaseModel | dict[str, Any]) -> LibraryIngestInput:
        if isinstance(raw, LibraryIngestInput):
            return raw
        if isinstance(raw, BaseModel):
            raw = raw.model_dump(by_alias=True)
        return LibraryIngestInput.model_validate(raw)

    def estimate_credits(self, data: BaseModel, pricing: PlatformConfig) -> int:  # noqa: ARG002
        return pricing.price(self.name)

    def gate_text(self, data: BaseModel) -> dict[str, str]:  # noqa: ARG002
        return {}

    async def execute(self, run: ExecutionContext, data: BaseModel) -> KindResult:
        from app.library.pipeline.workflow import run_ingest

        assert isinstance(data, LibraryIngestInput)
        result = await run_ingest(self.deps, run, data)
        if self.after_success is not None and result.result.get("processed"):
            follow_up = await self.after_success(run.ctx, run.run_id)
            if follow_up:
                result.result["followUpRunId"] = follow_up
        return result
