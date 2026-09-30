"""Frozen tool contracts (contracts/mcp/*.json) loaded at startup (research R6)."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

TOOL_NAMES = ("find_similar_assets", "list_campaigns", "save_asset", "validate_channel_spec")
HASH_KEYS = ("name", "description", "annotations", "inputSchema", "outputSchema")

_APP_ROOT = Path(__file__).resolve().parents[1]
# Image: /app/contracts/mcp. Repo: services/mcp -> repo root contracts/mcp.
_CANDIDATES = tuple(root / "contracts" / "mcp" for root in (_APP_ROOT, *_APP_ROOT.parents[1:2]))


@dataclass(frozen=True)
class ToolContract:
    name: str
    description: str
    annotations: dict[str, Any] | None
    input_schema: dict[str, Any]
    output_schema: dict[str, Any]

    @property
    def raw(self) -> dict[str, Any]:
        data: dict[str, Any] = {"name": self.name, "description": self.description}
        if self.annotations is not None:
            data["annotations"] = self.annotations
        data["inputSchema"] = self.input_schema
        data["outputSchema"] = self.output_schema
        return data


def contracts_dir(override: str = "") -> Path:
    if override:
        return Path(override)
    for candidate in _CANDIDATES:
        if candidate.is_dir():
            return candidate
    raise FileNotFoundError("contracts/mcp not found; set MCP_CONTRACTS_DIR")


def load_contracts(directory: Path) -> dict[str, ToolContract]:
    contracts: dict[str, ToolContract] = {}
    for name in TOOL_NAMES:
        data = json.loads((directory / f"{name}.json").read_text(encoding="utf-8"))
        if data.get("name") != name:
            raise ValueError(f"{name}.json declares name {data.get('name')!r}")
        contracts[name] = ToolContract(
            name=name,
            description=data["description"],
            annotations=data.get("annotations"),
            input_schema=data["inputSchema"],
            output_schema=data["outputSchema"],
        )
    return contracts


def normalize(tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The five hashed keys per tool, sorted by name; missing annotations become {}."""
    return sorted(
        (
            {
                "name": tool["name"],
                "description": tool.get("description") or "",
                "annotations": tool.get("annotations") or {},
                "inputSchema": tool["inputSchema"],
                "outputSchema": tool.get("outputSchema") or {},
            }
            for tool in tools
        ),
        key=lambda tool: tool["name"],
    )


def tools_hash(tools: list[dict[str, Any]]) -> str:
    text = json.dumps(normalize(tools), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
