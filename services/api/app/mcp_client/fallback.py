"""MCP-backed services with in-process fallback (feature 011, FR-023).

The campaign workflow calls `save_asset` and `find_similar_assets` through the MCP server so the
trace shows the tool hop; when the server cannot answer (network error, 5xx, 10 s timeout, rate
limit, hash drift) the same call runs through the in-process services and the fallback is
recorded on the span (`jagarupa.mcp.fallback=true`). The run never fails for this reason.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any, Literal

from app.campaign_library.final_assets import SaveRefused, refused_output
from app.campaign_library.service import ToolError
from app.mcp_client.client import McpUnavailable, mcp_attrs, record_fallback, tool_span

if TYPE_CHECKING:
    from app.campaign_library.final_assets import FinalAssetService
    from app.campaign_library.service import CampaignLibraryService
    from app.mcp_client.client import McpClient
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)

Via = Literal["mcp", "in_process"]


class McpBackedServices:
    def __init__(
        self,
        client: McpClient | None,
        library: CampaignLibraryService,
        final_assets: FinalAssetService,
    ) -> None:
        self.client = client
        self.library = library
        self.final_assets = final_assets

    async def save_asset(
        self, ctx: TenantContext, composed_asset_id: str, run_id: str
    ) -> tuple[dict[str, Any], Via]:
        args = {
            "composedAssetId": composed_asset_id,
            "idempotencyKey": f"{run_id}:{composed_asset_id}",
        }
        with tool_span("client", "save_asset", ctx, run_id) as current:
            if self.client is not None:
                try:
                    output = await self.client.call_tool(ctx, "save_asset", args, run_id=run_id)
                    current.set_attributes(
                        mcp_attrs(
                            mcp__error_code=output.get("errorCode") or "", mcp__fallback=False
                        )
                    )
                    return output, "mcp"
                except McpUnavailable as exc:
                    record_fallback(current, "save_asset", exc.reason)
                except Exception as exc:  # noqa: BLE001 - FR-023: never fail for the MCP hop
                    record_fallback(current, "save_asset", type(exc).__name__)
            else:
                record_fallback(current, "save_asset", "not_configured")
            try:
                outcome = await self.final_assets.save(
                    ctx,
                    composed_asset_id,
                    args["idempotencyKey"],
                    run_id=run_id,
                    saved_via="in_process",
                    actor="system:in_process",
                )
                return outcome.tool_output(), "in_process"
            except SaveRefused as exc:
                return refused_output(exc.code, composed_asset_id), "in_process"

    async def find_similar(
        self,
        ctx: TenantContext,
        args: dict[str, Any],
        *,
        run_id: str | None,
        brand_id: str | None,
    ) -> tuple[dict[str, Any], Via]:
        with tool_span("client", "find_similar_assets", ctx, run_id) as current:
            if self.client is not None:
                try:
                    output = await self.client.call_tool(
                        ctx, "find_similar_assets", args, run_id=run_id
                    )
                    current.set_attributes(
                        mcp_attrs(
                            mcp__error_code=output.get("errorCode") or "",
                            mcp__result_count=len(output.get("results") or []),
                            mcp__fallback=False,
                        )
                    )
                    return output, "mcp"
                except McpUnavailable as exc:
                    record_fallback(current, "find_similar_assets", exc.reason)
                except Exception as exc:  # noqa: BLE001 - FR-023: never fail for the MCP hop
                    record_fallback(current, "find_similar_assets", type(exc).__name__)
            else:
                record_fallback(current, "find_similar_assets", "not_configured")
            try:
                output = await self.library.find_similar(ctx, args, brand_id=brand_id)
            except ToolError as exc:
                output = {"results": [], "droppedForSafety": 0, "errorCode": exc.code}
            current.set_attributes(mcp_attrs(mcp__result_count=len(output.get("results") or [])))
            return output, "in_process"
