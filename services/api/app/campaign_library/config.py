"""Configuration and frozen tool schemas of the campaign library slice (feature 011).

`config/campaign_library.yaml` holds limits, reason codes and label keys (rules as data).
`config/mcp/*.json` are byte copies of `contracts/mcp/` (the api image is built from
`services/api` only); a contract test keeps them identical, and `tools.sha256` pins the hash the
MCP client compares with the server's `tools/list`.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from app.core.config import SERVICE_ROOT

MCP_DIR = SERVICE_ROOT / "config" / "mcp"
TOOL_NAMES: tuple[str, ...] = (
    "find_similar_assets",
    "list_campaigns",
    "save_asset",
    "validate_channel_spec",
)
READ_TOOLS: frozenset[str] = frozenset(
    {"find_similar_assets", "list_campaigns", "validate_channel_spec"}
)
HASH_KEYS = ("name", "description", "annotations", "inputSchema", "outputSchema")


@dataclass(frozen=True)
class StyleMemoryConfig:
    default_on: bool = True
    max_refs: int = 2
    candidate_pool: int = 12


@dataclass(frozen=True)
class CampaignLibraryConfig:
    similar_top_k_max: int = 12
    similar_top_k_default: int = 5
    list_limit_max: int = 50
    list_limit_default: int = 10
    count_cap: int = 1000
    reason_codes: tuple[str, ...] = ()
    reason_score_min: float = 0.55
    goals: tuple[str, ...] = ("promo", "new_product", "occasion", "awareness")
    style_memory: StyleMemoryConfig = field(default_factory=StyleMemoryConfig)
    protocol_version: str = "2025-11-25"
    token_lifetime_seconds: int = 300
    token_refresh_before_seconds: int = 60
    art_director_budget: int = 2
    art_director_tools: tuple[str, ...] = ("find_similar_assets", "list_campaigns")


def load_config(path: Path | str) -> CampaignLibraryConfig:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    memory = raw.get("styleMemory") or {}
    mcp = raw.get("mcp") or {}
    return CampaignLibraryConfig(
        similar_top_k_max=int(raw.get("similarTopKMax", 12)),
        similar_top_k_default=int(raw.get("similarTopKDefault", 5)),
        list_limit_max=int(raw.get("listLimitMax", 50)),
        list_limit_default=int(raw.get("listLimitDefault", 10)),
        count_cap=int(raw.get("countCap", 1000)),
        reason_codes=tuple(raw.get("reasonCodes") or ()),
        reason_score_min=float(raw.get("reasonScoreMin", 0.55)),
        goals=tuple(raw.get("goals") or ("promo", "new_product", "occasion", "awareness")),
        style_memory=StyleMemoryConfig(
            default_on=bool(memory.get("defaultOn", True)),
            max_refs=int(memory.get("maxRefs", 2)),
            candidate_pool=int(memory.get("candidatePool", 12)),
        ),
        protocol_version=str(mcp.get("protocolVersion", "2025-11-25")),
        token_lifetime_seconds=int(mcp.get("tokenLifetimeSeconds", 300)),
        token_refresh_before_seconds=int(mcp.get("tokenRefreshBeforeSeconds", 60)),
        art_director_budget=int(mcp.get("artDirectorToolBudgetPerCandidate", 2)),
        art_director_tools=tuple(
            mcp.get("artDirectorAllowedTools") or ("find_similar_assets", "list_campaigns")
        ),
    )


@lru_cache
def tool_contract(name: str) -> dict[str, Any]:
    if name not in TOOL_NAMES:
        raise KeyError(name)
    return json.loads((MCP_DIR / f"{name}.json").read_text(encoding="utf-8"))


def tools_hash(tools: list[dict[str, Any]]) -> str:
    """Hash of a normalized tool list (normalization shared with
    `services/mcp/scripts/export_tools.py`): sorted by name, only name, description,
    annotations, inputSchema and outputSchema."""
    normalized = sorted(
        (
            {
                key: (tool.get(key) if tool.get(key) is not None else {})
                if key in ("annotations", "inputSchema", "outputSchema")
                else tool.get(key, "")
                for key in HASH_KEYS
            }
            for tool in tools
        ),
        key=lambda t: t["name"],
    )
    text = json.dumps(normalized, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@lru_cache
def frozen_tools_hash() -> str:
    return (MCP_DIR / "tools.sha256").read_text(encoding="utf-8").strip()


def contract_tools_hash() -> str:
    return tools_hash([tool_contract(n) for n in TOOL_NAMES])
