"""Library ingest workflow (Agent Framework). Placeholder until the pipeline lands."""

from __future__ import annotations

from app.library.models import LibraryIngestInput
from app.library.ports import LibraryDeps
from app.runs.kinds.base import ExecutionContext, KindResult


async def run_ingest(
    deps: LibraryDeps, run: ExecutionContext, data: LibraryIngestInput
) -> KindResult:
    raise NotImplementedError("library ingest workflow not implemented yet")
