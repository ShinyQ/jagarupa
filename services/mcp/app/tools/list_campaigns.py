"""list_campaigns: approved past campaigns of the caller's tenant (read tool)."""

from __future__ import annotations

from typing import Any

from app.tools.base import ToolHandler


class ListCampaigns(ToolHandler):
    name = "list_campaigns"
    count_field = "campaigns"

    def error_output(self, code: str, arguments: dict[str, Any]) -> dict[str, Any]:
        return {"campaigns": [], "nextCursor": "", "droppedForSafety": 0, "errorCode": code}
