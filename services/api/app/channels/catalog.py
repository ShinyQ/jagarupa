"""Channel pack catalog loader (T013, FR-001 to FR-008).

Loaded once, immutable. `get(channelId)`, `group_of`, `resolve_group("channel/meta@1")` and a
per-run `snapshot()` of catalog and group versions (FR-006). The 006 `app.campaign.config` loader
reads the same file for its seed fields.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from app.channels.models import ChannelPack, CheckDef, OpenItem, PackGroup
from app.core.errors import JrError

CONFIG_DIR = Path(__file__).resolve().parents[2] / "config"
CATALOG_PATH = CONFIG_DIR / "channel_packs.yaml"


@dataclass(frozen=True)
class Catalog:
    version: int
    checked: str
    defaults: dict[str, Any]
    groups: dict[str, PackGroup]
    packs: dict[str, ChannelPack]
    checks: dict[str, CheckDef]
    open_items: tuple[OpenItem, ...] = field(default_factory=tuple)

    def get(self, channel_id: str) -> ChannelPack:
        pack = self.packs.get(channel_id)
        if pack is None:
            raise JrError("CHANNEL_UNKNOWN", details={"channelId": channel_id[:41]})
        return pack

    def has(self, channel_id: str) -> bool:
        return channel_id in self.packs

    def group_of(self, channel_id: str) -> PackGroup:
        return self.groups[self.get(channel_id).group]

    def resolve_group(self, ref: str) -> dict[str, Any]:
        """`channel/<name>[@version]` to `{groupId, version, resolved}` (008 pack resolution)."""
        group_id, _, wanted = ref.partition("@")
        group = self.groups.get(group_id)
        if group is None:
            return {
                "groupId": group_id,
                "version": int(wanted) if wanted.isdigit() else None,
                "resolved": False,
            }
        resolved = not wanted or (wanted.isdigit() and int(wanted) <= group.version)
        return {"groupId": group_id, "version": group.version, "resolved": resolved}

    def snapshot(self) -> dict[str, Any]:
        return {
            "catalogVersion": self.version,
            "groupVersions": {g.groupId: g.version for g in self.groups.values()},
        }

    def legal_min_px(self, pack: ChannelPack) -> int:
        if pack.legalMinPx:
            return pack.legalMinPx
        return max(10, round(self.defaults["legalMinPxAt1080"] * min(pack.width, 1440) / 1080))

    def headline_min_px(self, pack: ChannelPack) -> int:
        if pack.headlineMinPx:
            return pack.headlineMinPx
        return max(12, round(self.defaults["headlineMinPxAt1080"] * min(pack.width, 1440) / 1080))

    def cap_kb(self, pack: ChannelPack) -> int:
        target = int(self.defaults["exportTargetKb"])
        return min(pack.maxFileKb, target) if pack.maxFileKb else target


def parse_catalog(data: dict[str, Any]) -> Catalog:
    packs = {p["channelId"]: ChannelPack.model_validate(p) for p in data["packs"]}
    groups = {g["groupId"]: PackGroup.model_validate(g) for g in data["groups"]}
    checks = {c["ruleId"]: CheckDef.model_validate(c) for c in data["checks"]}
    for pack in packs.values():
        if pack.group not in groups or pack.channelId not in groups[pack.group].channelIds:
            raise ValueError(f"channel_packs.yaml: {pack.channelId} not in group {pack.group}")
    return Catalog(
        version=int(data["catalogVersion"]),
        checked=str(data["checked"]),
        defaults=dict(data["defaults"]),
        groups=groups,
        packs=packs,
        checks=checks,
        open_items=tuple(OpenItem.model_validate(i) for i in data.get("openItems") or []),
    )


@lru_cache
def catalog(path: str | None = None) -> Catalog:
    with Path(path or CATALOG_PATH).open(encoding="utf-8") as handle:
        return parse_catalog(yaml.safe_load(handle))
