"""Code validator (research R6, FR-016, FR-024): composes the kit profile from the synthesis output
and the code results, then enforces the kit rules. The model refers to colors by candidate index or
derived key and to fonts and presets by enum, so it cannot invent values; everything numeric
(hex, contrast, LUT bounds, weights) is decided here. Runs after synthesis and after every edit.
"""

from __future__ import annotations

import copy
import re
from dataclasses import dataclass, field
from typing import Any

from app.brand import schemas
from app.brand.catalogs import CHANNELS, BrandCatalogs
from app.brand.color import wcag_contrast
from app.brand.palette import PaletteResult
from app.brand.rubric import banned_groups

MIN_CONTRAST = 4.5
KEY_PATTERN = re.compile(r"^[a-z][a-z0-9_]{1,40}$")
ROLE_ORDER = {"primary": 0, "secondary": 1, "accent": 2, "neutral": 3}
WEIGHT_ENUM = (300, 400, 500, 600, 700, 800)


class ValidationFailed(Exception):
    def __init__(self, codes: list[str]) -> None:
        super().__init__(", ".join(codes))
        self.codes = codes


class EditInvalid(Exception):
    def __init__(self, field_name: str, reason: str) -> None:
        super().__init__(f"{field_name}: {reason}")
        self.field = field_name
        self.reason = reason


@dataclass
class Composed:
    profile: dict[str, Any]
    font_pairings: list[dict[str, Any]]
    selected_pairing: int
    warnings: list[dict[str, Any]] = field(default_factory=list)


def warn(warnings: list[dict[str, Any]], code: str, section: str, **params: Any) -> None:
    entry = {"code": code, "section": section, "params": params}
    if entry not in warnings:
        warnings.append(entry)


# Helpers -------------------------------------------------------------------------------------


def slug_key(text: str, taken: set[str], fallback: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    if not base or not base[0].isalpha():
        base = fallback
    base = base[:36]
    key, n = base, 2
    while key in taken or not KEY_PATTERN.match(key):
        key = f"{base[:33]}_{n}"
        n += 1
    taken.add(key)
    return key


def approved_pairs(colors: list[dict[str, Any]]) -> list[dict[str, Any]]:
    pairs = []
    for text in colors:
        for background in colors:
            if text["key"] == background["key"]:
                continue
            ratio = wcag_contrast(text["hex"], background["hex"])
            if ratio >= MIN_CONTRAST:
                pairs.append(
                    {
                        "text": text["key"],
                        "background": background["key"],
                        "ratio": round(min(ratio, 21.0), 2),
                    }
                )
    pairs.sort(key=lambda p: -p["ratio"])
    return pairs[:64]


def _snap_weight(family: dict[str, Any], weight: int) -> int:
    weights = [w for w in family["weights"] if w in WEIGHT_ENUM]
    return min(weights, key=lambda w: (abs(w - weight), -w))


def normalize_pairing(raw: dict[str, Any], catalogs: BrandCatalogs) -> dict[str, Any] | None:
    families = catalogs.font_families
    head, body, legal = raw.get("headline"), raw.get("body"), raw.get("legal")
    if head not in families or body not in families or legal not in families:
        return None
    if families[body].get("headlineOnly"):
        return None
    head_w = _snap_weight(families[head], int(raw.get("headlineWeight", 700)))
    body_w = _snap_weight(families[body], max(400, int(raw.get("bodyWeight", 400))))
    default_legal = catalogs.fonts["legalDefault"]
    if legal != body or families[legal].get("headlineOnly"):
        legal_entry = {"family": default_legal["family"], "weight": default_legal["weight"]}
    else:
        legal_entry = {"family": legal, "weight": max(400, _snap_weight(families[legal], 400))}
    return {
        "headline": {"family": head, "weight": head_w},
        "body": {"family": body, "weight": body_w},
        "legal": legal_entry,
    }


def font_pairings(
    raw: list[dict[str, Any]], chosen: int, catalogs: BrandCatalogs
) -> tuple[list[dict[str, Any]], int]:
    pairings: list[dict[str, Any]] = []
    chosen_pairing: dict[str, Any] | None = None
    for n, item in enumerate(raw or []):
        pairing = normalize_pairing(item, catalogs)
        if pairing is not None and pairing not in pairings:
            pairings.append(pairing)
            if n == chosen:
                chosen_pairing = pairing
    for fallback in catalogs.fonts["fallbackPairings"]:
        if len(pairings) >= 3:
            break
        entry = copy.deepcopy(fallback)
        if entry not in pairings:
            pairings.append(entry)
    pairings = pairings[:3]
    selected = pairings.index(chosen_pairing) if chosen_pairing in pairings else 0
    return pairings, selected


def typography_from(pairings: list[dict[str, Any]], selected: int) -> dict[str, Any]:
    main = pairings[selected]
    return {
        "headline": dict(main["headline"]),
        "body": dict(main["body"]),
        "legal": dict(main["legal"]),
        "alternates": [copy.deepcopy(p) for n, p in enumerate(pairings) if n != selected][:2],
    }


def clamp_lut(recipe: dict[str, Any], catalogs: BrandCatalogs) -> dict[str, Any]:
    bounds = catalogs.presets["bounds"]
    out = dict(recipe)
    for name, (lo, hi) in bounds.items():
        if name in out:
            value = max(lo, min(hi, out[name]))
            out[name] = (
                int(round(value))
                if name in ("temperatureK", "tint", "sharpenPercent")
                else round(float(value), 4)
            )
    return out


def _paper_key(colors: list[dict[str, Any]]) -> str:
    for role in ("secondary", "neutral", "primary"):
        for color in colors:
            if color["role"] == role:
                return color["key"]
    return colors[0]["key"]


# Presets -------------------------------------------------------------------------------------


def normalize_presets(
    raw: list[dict[str, Any]],
    category: str,
    colors: list[dict[str, Any]],
    catalogs: BrandCatalogs,
    warnings: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    known = set(catalogs.preset_ids)
    always = catalogs.presets["alwaysInclude"]
    out: list[dict[str, Any]] = []
    for item in raw or []:
        preset_id = item.get("presetId")
        if preset_id not in known or any(p["presetId"] == preset_id for p in out):
            continue
        lut = dict(catalogs.preset(preset_id)["lut"])
        lut["temperatureK"] = lut["temperatureK"] + int(item.get("temperatureDelta", 0))
        lut["saturation"] = lut["saturation"] + float(item.get("saturationDelta", 0))
        lut["grainSigma"] = lut["grainSigma"] + float(item.get("grainDelta", 0))
        out.append(
            {
                "presetId": preset_id,
                "default": bool(item.get("default")),
                "lut": clamp_lut(lut, catalogs),
            }
        )
    fits = [p["id"] for p in catalogs.presets["presets"] if category in p.get("categories", [])]
    if not any(p["presetId"] == always for p in out):
        if len(out) >= 6:
            drop = next(p for p in reversed(out) if not p["default"])
            out.remove(drop)
        out.append(
            {
                "presetId": always,
                "default": False,
                "lut": clamp_lut(dict(catalogs.preset(always)["lut"]), catalogs),
            }
        )
        if raw:
            warn(warnings, "presets.hp_jujur_added", "presets")
    for preset_id in fits + catalogs.preset_ids:
        if len(out) >= 4:
            break
        if not any(p["presetId"] == preset_id for p in out):
            out.append(
                {
                    "presetId": preset_id,
                    "default": False,
                    "lut": clamp_lut(dict(catalogs.preset(preset_id)["lut"]), catalogs),
                }
            )
    out = out[:6]
    return set_default(out, None, category, catalogs)


def set_default(
    presets: list[dict[str, Any]], default_id: str | None, category: str, catalogs: BrandCatalogs
) -> list[dict[str, Any]]:
    ids = [p["presetId"] for p in presets]
    if default_id is None:
        defaults = [p["presetId"] for p in presets if p["default"]]
        if len(defaults) == 1:
            default_id = defaults[0]
        else:
            preferred = catalogs.presets["defaultByCategory"].get(category)
            default_id = preferred if preferred in ids else ids[0]
    for preset in presets:
        preset["default"] = preset["presetId"] == default_id
    return presets


def fix_paper(presets: list[dict[str, Any]], colors: list[dict[str, Any]]) -> None:
    keys = {c["key"] for c in colors}
    for preset in presets:
        lut = preset["lut"]
        if lut.get("base") == "brand_paper":
            if lut.get("paperColorKey") not in keys:
                lut["paperColorKey"] = _paper_key(colors)
        else:
            lut.pop("paperColorKey", None)


# Palette -------------------------------------------------------------------------------------


def compose_palette(
    raw_colors: list[dict[str, Any]],
    drop: set[str],
    palette: PaletteResult,
    catalogs: BrandCatalogs,
    warnings: list[dict[str, Any]],
) -> dict[str, Any]:
    names = catalogs.context_pack["defaults"]["neutralNames"]
    taken: set[str] = set()
    colors: list[dict[str, Any]] = []
    used_refs: set[str] = set()
    area = {f"c{c['index']}": c["areaShare"] for c in palette.candidates}

    def add(ref: str, role: str, name_id: str, name_en: str) -> None:
        hex_value = palette.hex_for(ref)
        if hex_value is None or ref in used_refs or ref in drop:
            return
        if any(c["hex"] == hex_value for c in colors):
            return
        used_refs.add(ref)
        provenance = "extracted" if ref.startswith("c") else "derived"
        colors.append(
            {
                "key": slug_key(name_id, taken, ref if ref[0].isalpha() else "warna"),
                "role": role,
                "hex": hex_value,
                "nameId": name_id[:40] or ref,
                "nameEn": name_en[:40] or ref,
                "provenance": provenance,
                "areaShare": float(area.get(ref, 0.0)),
            }
        )

    for item in raw_colors or []:
        add(
            item.get("ref", ""),
            item.get("role", "secondary"),
            item.get("nameId", ""),
            item.get("nameEn", ""),
        )

    # Neutrals: exactly the two derived ones (dark, light).
    colors = [c for c in colors if c["role"] != "neutral" or c["provenance"] == "derived"]
    for ref in ("neutral_dark", "neutral_light"):
        if ref not in used_refs:
            add(ref, "neutral", names[ref]["id"], names[ref]["en"])
        else:
            for c in colors:
                if c["hex"] == palette.derived[ref]:
                    c["role"] = "neutral"
    non_neutral = [c for c in colors if c["role"] != "neutral"]
    if not non_neutral:
        for cand in palette.candidates:
            ref = f"c{cand['index']}"
            if ref not in drop:
                add(ref, "primary", f"Warna {cand['index'] + 1}", f"Color {cand['index'] + 1}")
                break
    primaries = [c for c in colors if c["role"] == "primary"]
    if not primaries:
        first = next(c for c in colors if c["role"] != "neutral")
        first["role"] = "primary"
    for extra in [c for c in colors if c["role"] == "primary"][2:]:
        extra["role"] = "secondary"
    # Fill up to 5 colors from unused candidates, then derived tint and accent.
    for cand in palette.candidates:
        if len(colors) >= 5:
            break
        ref = f"c{cand['index']}"
        add(
            ref,
            "secondary" if not any(c["role"] == "secondary" for c in colors) else "accent",
            f"Warna {cand['index'] + 1}",
            f"Color {cand['index'] + 1}",
        )
    for ref, role in (("derived_tint", "secondary"), ("derived_accent", "accent")):
        if len(colors) >= 5:
            break
        before = len(colors)
        add(ref, role, names[ref]["id"], names[ref]["en"])
        if len(colors) > before:
            warn(warnings, "palette.derived", "palette")
    if palette.degenerate:
        warn(warnings, "palette.derived", "palette")
    if len(colors) > 8:
        keep_neutral = [c for c in colors if c["role"] == "neutral"]
        others = [c for c in colors if c["role"] != "neutral"][: 8 - len(keep_neutral)]
        colors = others + keep_neutral
    colors.sort(key=lambda c: ROLE_ORDER[c["role"]])
    return {
        "colors": colors,
        "candidates": [dict(c) for c in palette.candidates],
        "approvedPairs": approved_pairs(colors),
    }


# Banned phrases ------------------------------------------------------------------------------

_SENTENCE = re.compile(r"(?<=[.!?])\s+")


def _term_pattern(term: str) -> re.Pattern[str]:
    return re.compile(rf"(?<!\w){re.escape(term)}(?!\w)", re.IGNORECASE)


def _hits(text: str, groups: dict[str, Any], severities: set[str]) -> list[tuple[str, str]]:
    found = []
    for name, group in groups.items():
        if group.get("severity") not in severities:
            continue
        for term in list(group.get("id", [])) + list(group.get("en", [])):
            if _term_pattern(term).search(text):
                found.append((name, term))
    return found


def _scrub(text: str, groups: dict[str, Any], fallback: str) -> tuple[str, bool]:
    if not _hits(text, groups, {"BLOCKER", "MAJOR"}):
        return text, False
    kept = [s for s in _SENTENCE.split(text) if not _hits(s, groups, {"BLOCKER", "MAJOR"})]
    out = " ".join(kept).strip()
    if not out:
        out = text
        for _, term in _hits(text, groups, {"BLOCKER", "MAJOR"}):
            out = _term_pattern(term).sub("", out)
        out = re.sub(r"\s{2,}", " ", out).strip(" ,.;:")
    return (out or fallback), True


def _text_fields(profile: dict[str, Any]) -> list[tuple[str, list[Any], Any, str]]:
    """(section, container, key, lang) for every generated free-text field scanned for banned
    phrases. `dont` items are excluded: they legitimately name what must not be said."""
    fields: list[tuple[str, list[Any], Any, str]] = []

    def bi(section: str, obj: dict[str, Any] | None) -> None:
        if isinstance(obj, dict):
            fields.append((section, obj, "id", "id"))
            fields.append((section, obj, "en", "en"))

    bi("tone", profile.get("tagline"))
    tone = profile.get("tone", {})
    for item in tone.get("principles", []):
        bi("tone", item)
    for item in tone.get("samples", []):
        bi("tone", item)
    photo = profile.get("photography", {})
    for key in ("lighting", "angle", "grade"):
        bi("photography", photo.get(key))
    for key in ("backgrounds", "props", "sceneLibrary"):
        for item in photo.get(key, []):
            bi("photography", item)
    for item in profile.get("do", []):
        bi("do_dont", item)
    return fields


def scrub_generated(
    profile: dict[str, Any], catalogs: BrandCatalogs, warnings: list[dict[str, Any]]
) -> None:
    groups = banned_groups(profile, catalogs)
    rewrite = catalogs.context_pack["defaults"]["rewrite"]
    for section, container, key, lang in _text_fields(profile):
        value = container.get(key)
        if not isinstance(value, str):
            continue
        cleaned, changed = _scrub(value, groups, rewrite[lang])
        if changed:
            container[key] = cleaned
            warn(warnings, "text.banned_removed", section)


def seller_blockers(profile: dict[str, Any], rubric: dict[str, Any]) -> list[dict[str, str]]:
    """BLOCKER terms in text the seller can write (FR-035); confirm is refused while any remain."""
    groups = rubric.get("banned_terms", {}) if rubric else {}
    found: list[dict[str, str]] = []
    texts: list[tuple[str, str]] = []
    if profile.get("tagline"):
        texts.append(("tone", profile["tagline"].get("id", "")))
    tone = profile.get("tone", {})
    texts += [("tone", p.get("id", "")) for p in tone.get("principles", [])]
    texts += [("tone", v) for v in tone.get("voiceSamples", [])]
    texts += [("do_dont", d.get("id", "")) for d in profile.get("do", [])]
    texts.append(("name", profile.get("name", "")))
    for section, text in texts:
        for _, term in _hits(text or "", groups, {"BLOCKER"}):
            entry = {"code": "text.banned_seller", "section": section, "term": term}
            if entry not in found:
                found.append(entry)
    return found


# Compose -------------------------------------------------------------------------------------


def compose(
    *,
    synthesis: dict[str, Any],
    analysis: dict[str, Any],
    palette: PaletteResult,
    logo: dict[str, Any],
    answers: dict[str, Any],
    business_name: str,
    products: list[dict[str, Any]],
    catalogs: BrandCatalogs,
) -> Composed:
    warnings: list[dict[str, Any]] = []
    defaults = catalogs.context_pack["defaults"]

    category = answers.get("category") or analysis.get("categoryGuess") or "lainnya"
    guess = analysis.get("categoryGuess")
    if (
        answers.get("category")
        and guess
        and guess != category
        and analysis.get("categoryConfidence", 0) >= 0.6
    ):
        warn(warnings, "category.mismatch", "rubric", suggested=guess)

    drop = {d["ref"] for d in synthesis.get("dropCandidates", [])}
    palette_obj = compose_palette(synthesis.get("colors", []), drop, palette, catalogs, warnings)

    pairings, selected = font_pairings(
        synthesis.get("fontPairings", []), int(synthesis.get("chosenPairing", 0)), catalogs
    )

    raw_tone = synthesis.get("tone", {})
    register_id = (
        raw_tone.get("register")
        if raw_tone.get("register") in catalogs.register_ids
        else catalogs.registers["default"]
    )
    register = catalogs.register(register_id)
    sapaan = (
        raw_tone.get("sapaan")
        if raw_tone.get("sapaan") in register["sapaan"]
        else register["sapaan"][0]
    )
    common = catalogs.registers["common"]
    tone = {
        "principles": [dict(p) for p in raw_tone.get("principles", [])][:3],
        "register": register_id,
        "sapaan": sapaan,
        "emojiMax": min(int(raw_tone.get("emojiMax", register["emojiMax"])), register["emojiMax"]),
        "exclamationMax": common["exclamationMax"],
        "captionMaxWords": common["captionMaxWords"],
        "samples": [dict(s) for s in raw_tone.get("samples", [])][:3],
        "voiceSamples": [],
        "reviewFlag": bool(register.get("reviewFlag")),
    }
    if tone["reviewFlag"]:
        warn(warnings, "tone.review_flag", "tone")

    presets = normalize_presets(
        synthesis.get("presets", []), category, palette_obj["colors"], catalogs, warnings
    )
    fix_paper(presets, palette_obj["colors"])

    target = (answers.get("targetBuyer") or "").strip()
    principles_words = [p["id"] for p in tone["principles"]]
    channels = [
        c
        for c in (answers.get("channels") or catalogs.channel_packs["defaultChannels"])
        if c in CHANNELS
    ]
    profile = {
        "name": (business_name or "Toko Saya")[:80],
        "tagline": dict(synthesis.get("tagline", {"id": business_name, "en": business_name})),
        "category": category,
        "targetBuyer": {"id": target[:120], "en": target[:120]}
        if target
        else dict(defaults["targetBuyer"]),
        "toneWords": [w[:24] for w in (answers.get("toneWords") or principles_words)][:3],
        "channels": channels or list(catalogs.channel_packs["defaultChannels"]),
        "halalAnswer": answers.get("halal") or "unknown",
        "registrationAnswer": answers.get("registration") or "unknown",
        "logo": logo,
        "palette": palette_obj,
        "typography": typography_from(pairings, selected),
        "tone": tone,
        "photography": copy.deepcopy(synthesis.get("photography", {})),
        "stylePresets": presets,
        "do": [dict(d) for d in synthesis.get("do", [])][:5],
        "dont": [dict(d) for d in synthesis.get("dont", [])][:5],
        "products": products[:10],
        "bannedTerms": {"custom": []},
    }
    if logo.get("quality", {}).get("status") == "needs_retake":
        warn(warnings, "logo.needs_retake", "logo")
    if logo.get("source") == "wordmark":
        warn(warnings, "logo.wordmark", "logo")
    scrub_generated(profile, catalogs, warnings)
    check_profile(profile)
    return Composed(
        profile=profile, font_pairings=pairings, selected_pairing=selected, warnings=warnings
    )


def check_profile(profile: dict[str, Any]) -> None:
    found = schemas.errors("profile", profile)
    problems = []
    colors = profile.get("palette", {}).get("colors", [])
    if sum(1 for c in colors if c.get("role") == "primary") not in (1, 2):
        problems.append("palette.primary_count")
    presets = profile.get("stylePresets", [])
    if sum(1 for p in presets if p.get("default")) != 1:
        problems.append("presets.default_count")
    if not any(p.get("presetId") == "hp_jujur" for p in presets):
        problems.append("presets.hp_jujur_missing")
    if found or problems:
        raise ValidationFailed(problems + [f"schema:{e}" for e in found[:10]])


def refresh_derived(profile: dict[str, Any]) -> None:
    """Recompute everything derived from edited values (contrast pairs, paper key)."""
    colors = profile["palette"]["colors"]
    profile["palette"]["approvedPairs"] = approved_pairs(colors)
    fix_paper(profile["stylePresets"], colors)
