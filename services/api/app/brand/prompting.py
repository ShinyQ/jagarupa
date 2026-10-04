"""Prompt assembly for the two kit model calls. The synthesizer prompt starts with a stable prefix
(instructions plus catalogs, register rules, context pack and category rules summary) so it can be
served from the prompt cache; run-specific inputs follow in the user message."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.brand.catalogs import BrandCatalogs

PROMPTS = Path(__file__).with_name("prompts")


@lru_cache
def _read(name: str) -> str:
    return (PROMPTS / name).read_text(encoding="utf-8")


def photo_analyst_system() -> str:
    return _read("photo_analyst.md")


def synthesizer_system(catalogs: BrandCatalogs) -> str:
    fonts = [
        {
            "family": f["family"],
            "weights": f["weights"],
            "class": f["classification"],
            "fit": f.get("fit", []),
        }
        for f in catalogs.fonts["families"]
    ]
    presets = [
        {"id": p["id"], "look": p["look"], "categories": p.get("categories", [])}
        for p in catalogs.presets["presets"]
    ]
    registers = [
        {
            "id": r["id"],
            "sapaan": r["sapaan"],
            "emojiMax": r["emojiMax"],
            "notes": r.get("notes", ""),
        }
        for r in catalogs.registers["registers"]
    ]
    context = {k: catalogs.context_pack[k] for k in ("settings", "props", "light", "negative")}
    categories = {
        name: {"gates": spec["gates"], "banned": list(spec["banned"])}
        for name, spec in catalogs.category_packs["categories"].items()
    }
    banned = {"id": catalogs.banned_phrases["id"], "en": catalogs.banned_phrases["en"]}
    blocks = {
        "font_whitelist": fonts,
        "preset_catalog": presets,
        "register_presets": registers,
        "context_pack": context,
        "category_rules": categories,
        "banned_phrases": banned,
    }
    return (
        _read("kit_synthesizer.md")
        + "\n\nCatalogs (JSON):\n"
        + json.dumps(blocks, ensure_ascii=False)
    )


def synthesizer_user_text(
    *,
    business_name: str,
    answers: dict[str, Any],
    analysis: dict[str, Any],
    candidates: list[dict[str, Any]],
    derived: dict[str, str],
    lettering: str,
    no_logo: bool,
) -> str:
    payload = {
        "businessName": business_name,
        "answers": {k: v for k, v in answers.items() if v},
        "photoAnalysis": analysis,
        "swatches": {
            "candidates": [
                {
                    "ref": f"c{c['index']}",
                    "hex": c["hex"],
                    "areaShare": c["areaShare"],
                    "from": c["from"],
                }
                for c in candidates
            ],
            "derived": [{"ref": ref, "hex": value} for ref, value in derived.items()],
        },
        "logoLettering": lettering,
        "noLogo": no_logo,
    }
    return (
        "Seller inputs (JSON). Images follow: the swatch strip (labels c0 to c7 and the derived "
        "keys), then the logo if any, then two product photos.\n"
        + json.dumps(payload, ensure_ascii=False)
    )


def analyst_user_text(photo_count: int, has_logo: bool) -> str:
    first = (
        "The first image is the logo; the product photos follow"
        if has_logo
        else "No logo is given; all images are product photos"
    )
    return (
        f"{first}. There are {photo_count} product photos numbered 0 to {max(0, photo_count - 1)}."
    )
