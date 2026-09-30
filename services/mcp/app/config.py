"""Data-driven limits and tool policy (services/mcp/config/*.yaml, data-model section 10)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

DEFAULT_CONFIG_DIR = Path(__file__).resolve().parents[1] / "config"


@dataclass(frozen=True)
class Limits:
    workflow_read_per_min: int
    workflow_save_per_min: int
    connection_per_min: int
    replica_per_min: int


@dataclass(frozen=True)
class ToolPolicy:
    allowed: dict[str, frozenset[str]]
    buckets: dict[str, str]
    timeout_seconds: float


def _load(path: Path) -> dict[str, Any]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must hold a mapping")
    return data


def load_limits(config_dir: Path = DEFAULT_CONFIG_DIR) -> Limits:
    data = _load(config_dir / "limits.yaml")
    return Limits(
        workflow_read_per_min=int(data["workflow"]["readPerMin"]),
        workflow_save_per_min=int(data["workflow"]["savePerMin"]),
        connection_per_min=int(data["connection"]["perMin"]),
        replica_per_min=int(data["replicaPerMin"]),
    )


def load_tool_policy(config_dir: Path = DEFAULT_CONFIG_DIR) -> ToolPolicy:
    data = _load(config_dir / "tools.yaml")
    return ToolPolicy(
        allowed={cls: frozenset(tools) for cls, tools in data["callerClasses"].items()},
        buckets=dict(data["buckets"]),
        timeout_seconds=float(data["timeoutSeconds"]),
    )
