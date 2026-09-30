"""Kit card sections and the profile keys they own (diff markers and "Pakai yang lama")."""

from __future__ import annotations

import copy
from typing import Any

SECTION_KEYS: dict[str, tuple[str, ...]] = {
    "logo": ("logo",),
    "palette": ("palette",),
    "typography": ("typography",),
    "tone": ("tone", "tagline"),
    "photography": ("photography",),
    "presets": ("stylePresets",),
    "do_dont": ("do", "dont"),
}


def _comparable(section: str, profile: dict[str, Any]) -> Any:
    if section == "palette":
        colors = profile.get("palette", {}).get("colors", [])
        return sorted((c["role"], c["hex"]) for c in colors)
    if section == "logo":
        logo = profile.get("logo", {})
        return (logo.get("source"), logo.get("assetId"))
    return [profile.get(key) for key in SECTION_KEYS[section]]


def changed_sections(draft: dict[str, Any], active: dict[str, Any]) -> list[str]:
    return [s for s in SECTION_KEYS if _comparable(s, draft) != _comparable(s, active)]


def copy_sections(draft: dict[str, Any], active: dict[str, Any], sections: list[str]) -> None:
    for section in sections:
        for key in SECTION_KEYS[section]:
            if key in active:
                draft[key] = copy.deepcopy(active[key])
