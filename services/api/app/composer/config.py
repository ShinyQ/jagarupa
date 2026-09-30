"""Composer configuration loaders: `composer.yaml`, `composer_layouts.yaml`, `post_fix_ops.yaml`."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

CONFIG_DIR = Path(__file__).resolve().parents[2] / "config"


def _load(name: str) -> dict[str, Any]:
    with (CONFIG_DIR / name).open(encoding="utf-8") as handle:
        return yaml.safe_load(handle) or {}


@lru_cache
def composer_config() -> dict[str, Any]:
    return _load("composer.yaml")


@dataclass(frozen=True)
class Layouts:
    version: int
    templates: dict[tuple[str, str], dict[str, Any]]

    def template(self, layout_class: str, variant: str = "standard") -> dict[str, Any]:
        return (
            self.templates.get((layout_class, variant))
            or self.templates[(layout_class, "standard")]
        )


@lru_cache
def layouts() -> Layouts:
    data = _load("composer_layouts.yaml")
    return Layouts(
        version=int(data["version"]),
        templates={(t["layoutClass"], t["variant"]): t for t in data["templates"]},
    )


@dataclass(frozen=True)
class PostFixCatalog:
    version: int
    by_rule: dict[str, dict[str, Any]]

    def op_for(self, rule_id: str) -> dict[str, Any] | None:
        return self.by_rule.get(rule_id)


@lru_cache
def post_fix_ops() -> PostFixCatalog:
    data = _load("post_fix_ops.yaml")
    by_rule: dict[str, dict[str, Any]] = {}
    for op in data["ops"]:
        for rule_id in op["ruleIds"]:
            by_rule[rule_id] = op
    return PostFixCatalog(version=int(data["version"]), by_rule=by_rule)


def versions() -> dict[str, int]:
    return {
        "layoutsVersion": layouts().version,
        "postFixVersion": post_fix_ops().version,
        "composerConfigVersion": int(composer_config()["version"]),
    }
