"""Pack selection (`rules_packs/selection.yaml`, data-model section 2, T013).

`{version, global: [packId], categories: {<category>: [packId]}, channels: {<channel>: [packId]}}`.
Categories mirror the 004 `category_packs.yaml` mapping (contract test); channel packs are passed
through to 009 unresolved. There is no tier or sector key.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from app.rules.normalize import RULES_PACKS_DIR

SELECTION_FILE = RULES_PACKS_DIR / "selection.yaml"
ALLOWED_KEYS = frozenset({"version", "global", "categories", "channels"})


@dataclass(frozen=True)
class Selection:
    version: int
    global_packs: tuple[str, ...]
    categories: dict[str, tuple[str, ...]] = field(default_factory=dict)
    channels: dict[str, tuple[str, ...]] = field(default_factory=dict)

    def for_brand(self, category: str | None, channels: list[str] | None) -> list[str]:
        """Platform pack ids (global then category) plus channel refs, in resolution order."""
        out = list(self.global_packs)
        out.extend(self.categories.get(category or "", ()))
        for channel in channels or []:
            out.extend(self.channels.get(channel, ()))
        return list(dict.fromkeys(out))

    def category_packs(self, category: str | None) -> tuple[str, ...]:
        return self.categories.get(category or "", ())


def parse_selection(data: dict[str, Any]) -> Selection:
    unknown = set(data) - ALLOWED_KEYS
    if unknown:
        raise ValueError(f"selection.yaml: unknown keys {sorted(unknown)}")

    def packs(value: Any) -> tuple[str, ...]:
        items = value or []
        if not isinstance(items, list):
            raise ValueError("selection.yaml: pack lists must be arrays")
        return tuple(str(p["packId"] if isinstance(p, dict) else p) for p in items)

    return Selection(
        version=int(data.get("version") or 1),
        global_packs=packs(data.get("global")),
        categories={str(k): packs(v) for k, v in (data.get("categories") or {}).items()},
        channels={str(k): packs(v) for k, v in (data.get("channels") or {}).items()},
    )


@lru_cache
def load_selection(path: str = str(SELECTION_FILE)) -> Selection:
    return parse_selection(yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {})
