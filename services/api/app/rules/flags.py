"""Derived brief flags (data-model section 7, research R5): computed per evaluation from typed
brief fields and, when known, the shot spec; never stored in the brief."""

from __future__ import annotations

from typing import Any


def _channel_modes() -> dict[str, str]:
    try:
        from app.campaign.config import channel_packs

        return {cid: getattr(p, "generation_mode", "") for cid, p in channel_packs().items()}
    except Exception:  # noqa: BLE001 - unknown catalog: every channel counts as generative
        return {}


def ai_generated_pixels(channels: list[str] | None) -> bool:
    modes = _channel_modes()
    return any(modes.get(c, "generate") != "real_photo_only" for c in channels or [])


def brief_flags(brief: Any, shot_spec: dict[str, Any] | None = None) -> set[str]:
    flags: set[str] = set()
    if getattr(brief, "showHalalMark", False):
        flags.add("show_halal_mark")
    if (getattr(brief, "showRegistration", "none") or "none") != "none":
        flags.add("show_registration")
    if ai_generated_pixels(list(getattr(brief, "channels", None) or [])):
        flags.add("ai_generated_pixels")
    people = (shot_spec or {}).get("people")
    if people and (people.get("count") if isinstance(people, dict) else people):
        flags.add("has_people")
    return flags
