"""Blocklist files -> deterministic items, diff against the service, sync both planes (FR-018, R11)."""

from __future__ import annotations

import hashlib
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from jrhooks import DATA_DIR

BLOCKLISTS = ("jr-id-terms", "jr-brand-banned")
ARM_API = "2024-10-01"
CS_API = "2024-09-01"


@dataclass(frozen=True)
class Item:
    item_id: str
    pattern: str
    is_regex: bool


def normalize(term: str) -> str:
    return unicodedata.normalize("NFC", " ".join(term.split())).lower()


def item_id(pattern: str, is_regex: bool) -> str:
    key = ("re:" if is_regex else "") + normalize(pattern)
    return "i-" + hashlib.sha1(key.encode("utf-8")).hexdigest()[:12]


def parse(text: str) -> list[Item]:
    items: dict[str, Item] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        is_regex = line.startswith("re:")
        pattern = line[3:].strip() if is_regex else normalize(line)
        if not pattern:
            continue
        item = Item(item_id(pattern, is_regex), pattern, is_regex)
        items.setdefault(item.item_id, item)
    return list(items.values())


def load(name: str, data_dir: Path = DATA_DIR) -> list[Item]:
    return parse((data_dir / "blocklists" / f"{name}.txt").read_text(encoding="utf-8"))


def diff(desired: list[Item], current: dict[str, tuple[str, bool]]) -> tuple[list[Item], list[str]]:
    """Return (items to put, ids to delete). `current` maps item id -> (pattern, is_regex)."""
    wanted = {i.item_id: i for i in desired}
    to_put = [i for i in desired if current.get(i.item_id) != (i.pattern, i.is_regex)]
    to_delete = sorted(set(current) - set(wanted))
    return to_put, to_delete
