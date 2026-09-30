"""Brand kit catalogs loaded from `config/brand/*.yaml` (constitution III: rules as data).

Loaded and checked once per process; every file carries `version: <int>`, recorded on each kit
version in `meta.catalogVersions`. `view()` serves `GET /api/v1/brand/catalog` with i18n keys only.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from app.core.config import SERVICE_ROOT

CONFIG_DIR = SERVICE_ROOT / "config" / "brand"

CATEGORIES: tuple[str, ...] = (
    "makanan_olahan",
    "minuman",
    "katering",
    "kosmetik",
    "fashion_batik",
    "kerajinan",
    "rumah_tangga",
    "lainnya",
)
CHANNELS: tuple[str, ...] = (
    "shopee",
    "tokopedia_tiktokshop",
    "instagram",
    "whatsapp",
    "facebook",
    "food_delivery",
)
HALAL_ANSWERS: tuple[str, ...] = ("sudah_halal", "sedang_proses", "belum", "tidak_perlu", "unknown")
REGISTRATION_ANSWERS: tuple[str, ...] = ("pirt", "bpom", "none", "unknown")
SECTIONS: tuple[str, ...] = (
    "logo",
    "palette",
    "typography",
    "tone",
    "photography",
    "presets",
    "do_dont",
    "rubric",
)
EDITABLE_SECTIONS: tuple[str, ...] = SECTIONS[:-1]


def _load(config_dir: Path, name: str) -> dict[str, Any]:
    path = config_dir / name
    with path.open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if not isinstance(data, dict) or not isinstance(data.get("version"), int):
        raise ValueError(f"{path} must be a mapping with an integer version")
    return data


@dataclass(frozen=True)
class BrandCatalogs:
    fonts: dict[str, Any]
    presets: dict[str, Any]
    registers: dict[str, Any]
    context_pack: dict[str, Any]
    category_packs: dict[str, Any]
    channel_packs: dict[str, Any]
    rubric_template: dict[str, Any]
    rule_ids: dict[str, Any]
    banned_phrases: dict[str, Any]
    regulated: dict[str, Any]
    tips: dict[str, Any]
    limits: dict[str, Any]
    warnings: dict[str, Any]

    # Lookups ---------------------------------------------------------------------------------

    @property
    def font_families(self) -> dict[str, dict[str, Any]]:
        return {f["family"]: f for f in self.fonts["families"]}

    @property
    def preset_ids(self) -> list[str]:
        return [p["id"] for p in self.presets["presets"]]

    def preset(self, preset_id: str) -> dict[str, Any]:
        for preset in self.presets["presets"]:
            if preset["id"] == preset_id:
                return preset
        raise KeyError(preset_id)

    @property
    def register_ids(self) -> list[str]:
        return [r["id"] for r in self.registers["registers"]]

    def register(self, register_id: str) -> dict[str, Any]:
        for reg in self.registers["registers"]:
            if reg["id"] == register_id:
                return reg
        raise KeyError(register_id)

    @property
    def warning_codes(self) -> list[str]:
        return list(self.warnings["warnings"])

    @property
    def tip_ids(self) -> list[str]:
        return [t["id"] for t in self.tips["tips"]]

    def limit(self, name: str) -> int:
        return int(self.limits[name])

    def versions(self) -> dict[str, int]:
        return {
            "fonts": self.fonts["version"],
            "presets": self.presets["version"],
            "registers": self.registers["version"],
            "contextPack": self.context_pack["version"],
            "categoryPacks": self.category_packs["version"],
            "ruleIds": self.rule_ids["version"],
        }

    # Api view --------------------------------------------------------------------------------

    def view(self) -> dict[str, Any]:
        return {
            "version": max(self.versions().values()),
            "categories": [{"id": c, "labelKey": f"brand.category.{c}"} for c in CATEGORIES],
            "channels": [{"id": c, "labelKey": f"brand.channel.{c}"} for c in CHANNELS],
            "fonts": [
                {
                    "family": f["family"],
                    "weights": list(f["weights"]),
                    "classification": f["classification"],
                }
                for f in self.fonts["families"]
            ],
            "presets": [
                {
                    "id": p["id"],
                    "labelKey": f"brand.preset.{p['id']}.label",
                    "descriptionKey": f"brand.preset.{p['id']}.description",
                    "categories": list(p.get("categories", [])),
                }
                for p in self.presets["presets"]
            ],
            "registers": [
                {
                    "id": r["id"],
                    "labelKey": f"brand.register.{r['id']}.label",
                    "sapaan": list(r["sapaan"]),
                    "emojiMax": r["emojiMax"],
                }
                for r in self.registers["registers"]
            ],
            "halalAnswers": [{"id": a, "labelKey": f"brand.halal.{a}"} for a in HALAL_ANSWERS],
            "registrationAnswers": [
                {"id": a, "labelKey": f"brand.registration.{a}"} for a in REGISTRATION_ANSWERS
            ],
        }


def _check(cat: BrandCatalogs) -> None:
    categories = set(cat.category_packs["categories"])
    if categories != set(CATEGORIES):
        raise ValueError("category_packs.yaml categories differ from the frozen enum")
    if set(cat.channel_packs["channels"]) != set(CHANNELS):
        raise ValueError("channel_packs_refs.yaml channels differ from the frozen enum")
    rule_ids = set(cat.rule_ids["rules"])
    for gate in cat.rubric_template["hard_gates"]:
        if gate["id"] not in rule_ids:
            raise ValueError(f"template gate {gate['id']} missing from rule_ids.yaml")
    for spec in cat.category_packs["categories"].values():
        for gate in spec["gates"]:
            if gate not in rule_ids or gate not in cat.category_packs["gates"]:
                raise ValueError(f"category gate {gate} missing from rule_ids.yaml or gates")
    if sum(c["weight"] for c in cat.rubric_template["criteria"]) != 100:
        raise ValueError("rubric template weights must sum to 100")
    if cat.presets["alwaysInclude"] not in cat.preset_ids:
        raise ValueError("style_presets.yaml alwaysInclude is not a preset")


def load_catalogs(config_dir: Path = CONFIG_DIR) -> BrandCatalogs:
    names = {
        "fonts": "fonts.yaml",
        "presets": "style_presets.yaml",
        "registers": "registers.yaml",
        "context_pack": "context_pack.id.yaml",
        "category_packs": "category_packs.yaml",
        "channel_packs": "channel_packs_refs.yaml",
        "rubric_template": "rubric_templates/umkm-default.v1.yaml",
        "rule_ids": "rule_ids.yaml",
        "banned_phrases": "banned_phrases.yaml",
        "regulated": "regulated.yaml",
        "tips": "tips.yaml",
        "limits": "limits.yaml",
        "warnings": "warnings.yaml",
    }
    cat = BrandCatalogs(**{key: _load(config_dir, name) for key, name in names.items()})
    _check(cat)
    return cat


@lru_cache
def catalogs() -> BrandCatalogs:
    return load_catalogs()
