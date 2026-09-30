"""find_similar_assets: 003 similarity search over the caller's tenant (read tool)."""

from __future__ import annotations

from typing import Any

from app.tools.base import ToolHandler


class FindSimilarAssets(ToolHandler):
    name = "find_similar_assets"
    count_field = "results"

    def check(self, arguments: dict[str, Any]) -> bool:
        # Exactly one of queryText or assetId must be non-empty.
        has_text = bool(str(arguments.get("queryText", "")).strip())
        has_asset = bool(arguments.get("assetId", ""))
        return has_text != has_asset

    def error_output(self, code: str, arguments: dict[str, Any]) -> dict[str, Any]:
        return {"results": [], "droppedForSafety": 0, "errorCode": code}
