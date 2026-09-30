"""Style memory (feature 011, FR-042, FR-043): approved `base` images of the same brand, ranked by
similarity to the brief (product, occasion, channels, preset), after pinned references.

The search itself is `find_similar_assets` scope `approved` (through MCP in the workflow, in
process for the Studio preview); every hit, which is a `composed` entry, is mapped to its `base`
sibling so a composed image (with typeset text or a logo) never reaches an image engine.
"""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from app.campaign_library.labels import humanize_id, sanitize_text

if TYPE_CHECKING:
    from app.campaign_library.service import CampaignLibraryService
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)

# (ctx, tool args) -> find_similar_assets tool output
Finder = Callable[["TenantContext", dict[str, Any]], Awaitable[dict[str, Any]]]


@dataclass(frozen=True)
class StyleBrief:
    brand_id: str
    sku_id: str = ""
    occasion: str = ""
    channel_ids: tuple[str, ...] = ()
    preset_id: str = ""
    product_name: str = ""

    def query_text(self) -> str:
        parts = [
            self.product_name,
            humanize_id(self.occasion if self.occasion != "none" else ""),
            " ".join(humanize_id(c) for c in self.channel_ids),
            humanize_id(self.preset_id if self.preset_id != "auto" else ""),
        ]
        return sanitize_text(" ".join(p for p in parts if p), 1000) or "kampanye produk"


class StyleMemory:
    def __init__(self, service: CampaignLibraryService) -> None:
        self.service = service

    async def pick(
        self,
        ctx: TenantContext,
        brief: StyleBrief,
        n: int,
        *,
        exclude_ids: set[str] | None = None,
        finder: Finder | None = None,
    ) -> list[dict[str, Any]]:
        """Up to `n` refs `{assetId (base), campaignId, source: memory, rank, score}`."""
        if n <= 0:
            return []
        exclude = set(exclude_ids or ())
        find = finder or self._in_process(brief.brand_id)
        pool = self.service.config.style_memory.candidate_pool
        base_args = {
            "queryText": brief.query_text(),
            "assetId": "",
            "scope": "approved",
            "channelId": "",
            "occasion": "",
            "skuId": "",
            "excludeCampaignId": "",
            "topK": max(1, min(pool, 12)),
        }
        hits: list[dict[str, Any]] = []
        attempts = [{**base_args, "skuId": brief.sku_id}] if brief.sku_id else []
        attempts.append(base_args)
        for args in attempts:
            output = await find(ctx, args)
            if output.get("errorCode"):
                logger.info("style memory search returned %s", output["errorCode"])
                continue
            hits = list(output.get("results") or [])
            if hits:
                break
        if not hits:
            return []
        records = await self.service.records(ctx, [h["assetId"] for h in hits])
        picked: list[dict[str, Any]] = []
        seen: set[str] = set()
        ranked = sorted(
            hits,
            key=lambda h: (
                -round(float(h.get("score") or 0), 3),
                -int(str(h.get("approvedAt") or "0")[:10].replace("-", "") or 0),
            ),
        )
        for hit in ranked:
            record = records.get(hit["assetId"])
            if record is None or (brief.brand_id and record.get("brandId") != brief.brand_id):
                continue
            base = await self.service.base_for(ctx, record)
            if base is None or base.get("approvedRole") != "base":
                continue
            if base["id"] in exclude or base["id"] in seen:
                continue
            if not (base.get("files") or {}).get("working"):
                continue
            seen.add(base["id"])
            picked.append(
                {
                    "assetId": base["id"],
                    "campaignId": str(base.get("campaignId") or ""),
                    "source": "memory",
                    "score": float(hit.get("score") or 0),
                }
            )
            if len(picked) >= n:
                break
        return picked

    def _in_process(self, brand_id: str) -> Finder:
        async def find(ctx: TenantContext, args: dict[str, Any]) -> dict[str, Any]:
            from app.campaign_library.service import ToolError

            try:
                return await self.service.find_similar(ctx, args, brand_id=brand_id or None)
            except ToolError as exc:
                return {"results": [], "droppedForSafety": 0, "errorCode": exc.code}

        return find
