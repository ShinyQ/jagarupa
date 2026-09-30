"""G3 screening of playbook passages (FR-075, research R21).

Reuses the 006 `ToolOutputGuard` (Prompt Shields document analysis, fail closed without a
shield): the passage text is the document. Flagged or unscreened passages are dropped before any
model or user sees them; callers report the dropped count (`droppedForSafety`, notice
`source_ignored_for_safety`).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from app.rules.playbook.models import Passage

if TYPE_CHECKING:
    from app.guardrails.tool_output import ToolOutputGuard

CATEGORY = "playbook"


async def screen_passages(
    guard: ToolOutputGuard, ctx: Any, passages: Sequence[Passage], *, run_id: str = ""
) -> tuple[list[Passage], int]:
    """Return (kept passages in input order, dropped count). Schema checks already ran in
    `citations` (file path, tags); this is the Prompt Shields step."""
    if not passages:
        return [], 0
    docs = [
        {"source": f"playbook:{p.source_file}#{i}", "text": p.text} for i, p in enumerate(passages)
    ]
    kept = await guard.screen_documents(ctx, run_id, docs, category=CATEGORY)
    kept_sources = {d["source"] for d in kept}
    out = [p for i, p in enumerate(passages) if f"playbook:{p.source_file}#{i}" in kept_sources]
    return out, len(passages) - len(out)
