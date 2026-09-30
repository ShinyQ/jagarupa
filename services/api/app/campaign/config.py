"""Cached loaders for the 006 campaign YAML catalogs (constitution III: rules as data)."""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

import yaml

CONFIG_DIR = Path(__file__).resolve().parents[2] / "config"

GenerationMode = Literal["generate", "cutout_on_white", "real_photo_only"]
GENERATION_MODES: tuple[str, ...] = ("generate", "cutout_on_white", "real_photo_only")


@dataclass(frozen=True)
class ChannelPack:
    """One channel output spec (research R16). `gen_request` is None for non-generative channels."""

    channel_id: str
    label_key: str
    ratio: str
    gen_request: tuple[int, int] | None
    safe_zone: dict[str, int]
    generation_mode: GenerationMode
    version: int
    export: tuple[int, int] = (1080, 1080)
    text_zones: tuple[str, ...] = field(default_factory=tuple)

    @property
    def generative(self) -> bool:
        return self.generation_mode == "generate"


def _load(name: str) -> dict[str, Any]:
    with (CONFIG_DIR / name).open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    if not isinstance(data, dict):
        raise ValueError(f"{name}: expected a mapping")
    return data


@lru_cache
def context_pack() -> dict[str, Any]:
    """Indonesian context pack: `settings`, `props`, `light`, `negative`, `categories`."""
    data = _load("context_pack_id.yaml")
    for key in ("settings", "props", "light", "negative"):
        if not isinstance(data.get(key), dict):
            raise ValueError(f"context_pack_id.yaml: missing {key}")
    return data


def vocab_for(category: str | None) -> dict[str, list[str]]:
    """Setting and prop ids allowed for one product category (all when category is None)."""
    pack = context_pack()

    def allowed(entries: dict[str, Any]) -> list[str]:
        out = []
        for key, entry in entries.items():
            cats = entry.get("categories", ["all"])
            if category is None or "all" in cats or category in cats:
                out.append(key)
        return out

    return {"settings": allowed(pack["settings"]), "props": allowed(pack["props"])}


def negative_terms(category: str | None = None) -> list[str]:
    """Global negative list plus the category extras (all categories when None)."""
    neg = context_pack()["negative"]
    terms = list(neg.get("all", []))
    if category is None:
        for key, extra in neg.items():
            if key != "all":
                terms.extend(extra or [])
    else:
        terms.extend(neg.get(category, []) or [])
    return list(dict.fromkeys(t.lower() for t in terms))


@lru_cache
def reason_chips() -> dict[str, Any]:
    """Reason chip catalog: `chips` list, `floor`, `defaultBoost`."""
    data = _load("reason_chips.yaml")
    chips = data.get("chips")
    if not isinstance(chips, list) or not chips:
        raise ValueError("reason_chips.yaml: missing chips")
    return data


def chip_effects() -> dict[str, float]:
    """chipId -> weight multiplier."""
    return {
        c["id"]: float(c.get("effect", {}).get("multiplier", 1.0)) for c in reason_chips()["chips"]
    }


@lru_cache
def banned_phrases_copy() -> dict[str, Any]:
    """Seed banned copy phrases per language (`en`, `id`)."""
    data = _load("banned_phrases_copy.yaml")
    for lang in ("en", "id"):
        if not isinstance(data.get(lang), list):
            raise ValueError(f"banned_phrases_copy.yaml: missing {lang}")
    return data


@lru_cache
def channel_packs() -> dict[str, ChannelPack]:
    """Channel packs keyed by channel id."""
    data = _load("channel_packs.yaml")
    out: dict[str, ChannelPack] = {}
    # 009 turned the 006 `channels` map into the `packs` list of the full catalog; seed fields keep
    # their names and values.
    for raw in data.get("packs") or []:
        cid = raw["channelId"]
        mode = raw["generationMode"]
        if mode not in GENERATION_MODES:
            raise ValueError(f"channel_packs.yaml: {cid} has unknown generationMode {mode}")
        gen = raw.get("genRequest")
        if gen is not None:
            gen = (int(gen[0]), int(gen[1]))
            if gen[0] % 16 or gen[1] % 16:
                raise ValueError(f"channel_packs.yaml: {cid} genRequest must be multiples of 16")
        if mode == "generate" and gen is None:
            raise ValueError(f"channel_packs.yaml: {cid} is generative without genRequest")
        export = raw.get("export") or gen or (1080, 1080)
        out[cid] = ChannelPack(
            channel_id=cid,
            label_key=raw["labelKey"],
            ratio=str(raw["ratio"]),
            gen_request=gen,
            safe_zone={k: int(v) for k, v in (raw.get("safeZone") or {}).items()},
            generation_mode=mode,
            version=int(raw.get("version", 1)),
            export=(int(export[0]), int(export[1])),
            text_zones=tuple(raw.get("textZones") or ()),
        )
    return out
