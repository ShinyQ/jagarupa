"""Tool list drift check (feature 011, FR-025): the api uses the MCP server only when its published
`tools/list` hashes to the frozen `config/mcp/tools.sha256` (normalization shared with
`services/mcp/scripts/export_tools.py`)."""

from __future__ import annotations

from typing import Any

from app.campaign_library.config import frozen_tools_hash, tools_hash


def matches_contract(tools: list[dict[str, Any]], expected: str | None = None) -> bool:
    return tools_hash(tools) == (expected or frozen_tools_hash())
