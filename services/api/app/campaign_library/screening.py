"""Connection-class screening (feature 011, FR-028): for callers whose model runs in Foundry,
outside the api's G3 middleware, the tool service screens free-text fields with Prompt Shields
before returning them. Attacked items are dropped (only a count is reported); when screening is
unavailable the free text is withheld (fail closed) and ids, enums and numbers stay.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from app.guardrails.tool_output import MAX_CHARS_PER_CALL, MAX_DOCS_PER_CALL

if TYPE_CHECKING:
    from app.guardrails.tool_output import PromptShield
    from app.tenancy.audit import AuditWriter
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)

TEXT_FIELDS: dict[str, tuple[str, ...]] = {
    "find_similar_assets": ("captionId", "captionEn"),
    "list_campaigns": ("label", "productName"),
}
ITEMS_KEY = {"find_similar_assets": "results", "list_campaigns": "campaigns"}


def _item_text(item: dict[str, Any], fields: tuple[str, ...]) -> str:
    return "\n".join(str(item.get(f) or "") for f in fields).strip()[:MAX_CHARS_PER_CALL]


async def screen_output(
    tool: str,
    output: dict[str, Any],
    shield: PromptShield | None,
    audit: AuditWriter | None,
    ctx: TenantContext,
) -> dict[str, Any]:
    fields = TEXT_FIELDS.get(tool)
    key = ITEMS_KEY.get(tool)
    if not fields or not key:
        return output
    items: list[dict[str, Any]] = list(output.get(key) or [])
    texts = [(i, _item_text(item, fields)) for i, item in enumerate(items)]
    texts = [(i, t) for i, t in texts if t]
    if not texts:
        return output
    attacked: set[int] = set()
    unscreened: set[int] = set()
    if shield is None:
        unscreened = {i for i, _ in texts}
    else:
        for start in range(0, len(texts), MAX_DOCS_PER_CALL):
            batch = texts[start : start + MAX_DOCS_PER_CALL]
            try:
                flags = await shield.shield_documents([t for _, t in batch])
            except Exception as exc:  # noqa: BLE001 - fail closed for this batch
                logger.warning("connection screening failed: %s", type(exc).__name__)
                unscreened.update(i for i, _ in batch)
                continue
            attacked.update(i for (i, _), flag in zip(batch, flags, strict=False) if flag)
    kept: list[dict[str, Any]] = []
    for i, item in enumerate(items):
        if i in attacked:
            if audit is not None:
                await audit.record(
                    ctx,
                    "safety.g3_dropped",
                    target=f"tool:{tool}",
                    after={
                        "tool": tool,
                        "itemId": str(item.get("assetId") or item.get("campaignId") or "")[:43],
                        "callerClass": "connection",
                    },
                    actor_provider="system",
                )
            continue
        if i in unscreened:
            item = {**item, **{f: "" for f in fields}}
        kept.append(item)
    dropped = int(output.get("droppedForSafety") or 0) + len(attacked)
    return {**output, key: kept, "droppedForSafety": min(dropped, 50)}
