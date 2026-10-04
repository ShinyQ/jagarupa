"""Shot spec v1 validation and prompt rendering (FR-026 to FR-029, research R7).

Shot specs are plain dicts shaped like `contracts/campaign/shot-spec.v1.schema.json` (the schema
shape is checked by the pydantic model upstream). This module holds the semantic rules: context pack
membership, negative list, text requests, real person names, preset membership, safe zones,
distinct specs for N candidates and the refine rule (`changedFromPrevious`, FR-028). The engine
prompt is rendered by code only, in a fixed order, so no model-written free text reaches the engine
unchecked.

Violation codes are `code` or `code:detail` strings; an empty list means valid.
"""

from __future__ import annotations

import copy
import hashlib
import random
import re
from collections.abc import Iterable
from typing import Any

from app.campaign.config import context_pack, negative_terms

FIXED_CONSTRAINTS: tuple[str, ...] = (
    "no text, letters, logos or signage",
    "do not change the product shape, label or color",
    "no glamorization, no heavy retouching",
)
# A constraint item counts as present when it contains every keyword of its fixed item.
_FIXED_KEYS: tuple[tuple[str, ...], ...] = (
    ("no text", "logo"),
    ("not change", "product"),
    ("no glamori",),
)

PROMPT_SUFFIX = (
    "Photorealistic phone photo of an everyday Indonesian scene. "
    "The image contains no text, letters, numbers, logos or watermarks."
)
SANITIZED_SUFFIX = (
    "Adults only, family-friendly everyday scene, modest clothing, no risky elements, "
    "no people if unsure."
)

SPEC_FIELDS: tuple[str, ...] = (
    "presetId",
    "composition",
    "scene",
    "subject",
    "people",
    "props",
    "camera",
    "lighting",
    "grade",
    "negativeSpace",
    "imperfections",
)

_TEXT_REQUEST = re.compile(
    r"\b(signs?|signage|signboards?|label text|lettering|letters|captions?|typography|"
    r"headlines?|slogans?|logos?|watermarks?|written|writing|words|text|papan nama|tulisan)\b",
    re.IGNORECASE,
)
_LIKENESS = re.compile(
    r"\b(looks? like|lookalike|look-alike|resembl\w*|in the style of|mirip|seperti artis|"
    r"celebrity|celebrities|artis|selebgram|influencer)\b",
    re.IGNORECASE,
)
_TWO_CAPITALS = re.compile(r"\b[A-Z][a-z]{2,}\s+[A-Z][a-z]{2,}\b")
_NAME_TOKEN = re.compile(r"\b[A-Z][A-Za-z'.-]{2,}(?:\s+[A-Z][A-Za-z'.-]{2,})*")
_NAME_RISKS = {"real_person_name", "competitor"}
_NOTE_STOPWORDS = {"The", "Brief", "Mentions", "Name", "Named", "Nama", "Menyebut", "Competitor"}


def _word_re(term: str) -> re.Pattern[str]:
    return re.compile(r"(?<![\w])" + re.escape(term) + r"(?![\w])", re.IGNORECASE)


def _free_texts(spec: dict[str, Any]) -> list[tuple[str, str]]:
    """(field, text) pairs of every model-written free text field."""
    out: list[tuple[str, str]] = []
    scene = spec.get("scene") or {}
    for key in ("description", "city"):
        if scene.get(key):
            out.append((f"scene.{key}", str(scene[key])))
    for i, person in enumerate(spec.get("people") or []):
        for key in ("role", "attire"):
            if person.get(key):
                out.append((f"people.{i}.{key}", str(person[key])))
    for i, item in enumerate(spec.get("imperfections") or []):
        out.append((f"imperfections.{i}", str(item)))
    return out


def _risk_names(risks: Iterable[dict[str, Any]]) -> list[str]:
    names: list[str] = []
    for risk in risks or []:
        if risk.get("kind") not in _NAME_RISKS:
            continue
        note = str(risk.get("note") or "")
        for quoted in re.findall(r"[\"']([^\"']{3,60})[\"']", note):
            names.append(quoted.strip())
        for match in _NAME_TOKEN.findall(note):
            words = [w for w in match.split() if w not in _NOTE_STOPWORDS]
            if words:
                names.append(" ".join(words))
    return list(dict.fromkeys(n for n in names if len(n) >= 3))


def _has_fixed(constraints: list[str], keys: tuple[str, ...]) -> bool:
    return any(all(k in c.lower() for k in keys) for c in constraints)


# Cutout camera angle (FR-026): the pasted product keeps the angle it was photographed at, so the
# scene camera must match it. Values: `top_down`, `high`, `front`. Unknown angle: no check.
CUTOUT_ANGLES: tuple[str, ...] = ("top_down", "high", "front")
_ANGLE_HINTS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "top_down",
        (
            "top down",
            "top-down",
            "flat lay",
            "flatlay",
            "overhead",
            "bird's eye",
            "dari atas",
            "tampak atas",
        ),
    ),
    ("high", ("45 degree", "45-degree", "high angle", "three quarter", "dari serong")),
    (
        "front",
        (
            "front view",
            "eye level",
            "eye-level",
            "straight on",
            "tampak depan",
            "dari depan",
            "side view",
            "tampak samping",
        ),
    ),
)
COMPATIBLE_CAMERA: dict[str, frozenset[str]] = {
    "top_down": frozenset({"top_down", "high_45"}),
    "high": frozenset({"high_45", "eye_level", "handheld_tilt"}),
    "front": frozenset({"eye_level", "straight_on", "low_angle", "handheld_tilt", "high_45"}),
}
# Placements that put a front or high product on the "floor" of the frame read wrong from above.
_TOP_DOWN_ONLY_COMPOSITIONS = frozenset({"top_down_flatlay"})


def cutout_angle(texts: Iterable[str | None]) -> str | None:
    """Camera angle of the product photo from 003 record text (verbalization scene, tags,
    captions); None when no hint is present (the check is then skipped)."""
    joined = " ".join(t.lower() for t in texts if t)
    for angle, hints in _ANGLE_HINTS:
        if any(h in joined for h in hints):
            return angle
    return None


def _angle_violations(spec: dict[str, Any], angle: str) -> list[str]:
    allowed = COMPATIBLE_CAMERA.get(angle)
    if allowed is None:
        return []
    subject = spec.get("subject") or {}
    if subject.get("type") == "people":
        return []
    out: list[str] = []
    camera = (spec.get("camera") or {}).get("angle")
    if camera not in allowed:
        out.append(f"cutout_angle_mismatch:{angle}:{camera}")
    if angle != "top_down" and spec.get("composition") in _TOP_DOWN_ONLY_COMPOSITIONS:
        out.append(f"cutout_angle_mismatch:{angle}:{spec.get('composition')}")
    if angle == "top_down" and str(subject.get("placement") or "").startswith("lower_"):
        out.append(f"cutout_placement_mismatch:{angle}:{subject.get('placement')}")
    return out


def normalize_constraints(
    spec: dict[str, Any], extra: list[str] | tuple[str, ...] = ()
) -> dict[str, Any]:
    """Return a copy with the fixed constraint items present (code-owned, FR-026) followed by
    the rules pack generation constraints (008, `RulesHook.generation_constraints`), then the
    model's own items; at most 12 items of 120 characters."""
    out = copy.deepcopy(spec)
    items = [str(c) for c in (out.get("constraints") or [])]
    missing = [
        text
        for text, keys in zip(FIXED_CONSTRAINTS, _FIXED_KEYS, strict=True)
        if not _has_fixed(items, keys)
    ]
    lowered = {i.lower() for i in items}
    rules = [str(c)[:120] for c in extra if str(c).strip() and str(c).lower() not in lowered]
    out["constraints"] = list(dict.fromkeys(missing + rules + items))[:12]
    return out


def validate_shot_spec(
    spec: dict[str, Any],
    *,
    presets: list[str],
    risks: list[dict[str, Any]],
    safe_zone_ok: set[str] | None = None,
    previous: dict[str, Any] | None = None,
    targeted_fields: list[str] | None = None,
    cutout_angle: str | None = None,
) -> list[str]:
    """Semantic violations of one shot spec; empty means valid. Adds nothing to the spec.
    `cutout_angle` (see `cutout_angle()`) checks camera angle and placement against the product
    photo; None skips that check."""
    violations: list[str] = []
    pack = context_pack()

    if spec.get("schemaVersion") != 1:
        violations.append("schema_version")
    if spec.get("presetId") not in set(presets):
        violations.append(f"preset_not_in_brand:{spec.get('presetId')}")

    setting = (spec.get("scene") or {}).get("setting")
    if setting not in pack["settings"]:
        violations.append(f"setting_not_in_context_pack:{setting}")
    for prop in spec.get("props") or []:
        if prop not in pack["props"]:
            violations.append(f"prop_not_in_context_pack:{prop}")
    source = (spec.get("lighting") or {}).get("source")
    if source not in pack["light"]:
        violations.append(f"light_not_in_context_pack:{source}")

    zone = (spec.get("negativeSpace") or {}).get("zone")
    if safe_zone_ok is not None and zone not in safe_zone_ok:
        violations.append(f"negative_space_unsafe:{zone}")

    subject = spec.get("subject") or {}
    people = spec.get("people") or []
    if subject.get("type") in ("people", "people_with_product") and not people:
        violations.append("people_missing")
    if subject.get("type") in ("product", "people_with_product") and not subject.get("placement"):
        violations.append("placement_missing")
    for i, person in enumerate(people):
        if person.get("fictional") is not True:
            violations.append(f"person_not_fictional:{i}")

    texts = _free_texts(spec)
    free_all = texts + [("intendedUse", str(spec.get("intendedUse") or ""))]
    for term in negative_terms(None):
        pattern = _word_re(term)
        for field, text in free_all:
            if pattern.search(text):
                violations.append(f"negative_term:{field}:{term}")
    for field, text in texts:
        if _TEXT_REQUEST.search(text):
            violations.append(f"text_request:{field}")
        if _LIKENESS.search(text):
            violations.append(f"person_likeness:{field}")
    for i, person in enumerate(people):
        for key in ("role", "attire"):
            if _TWO_CAPITALS.search(str(person.get(key) or "")):
                violations.append(f"person_name:people.{i}.{key}")
    for name in _risk_names(risks):
        pattern = _word_re(name)
        for field, text in free_all:
            if pattern.search(text):
                violations.append(f"person_name:{field}")

    constraints = [str(c) for c in (spec.get("constraints") or [])]
    for keys in _FIXED_KEYS:
        if not _has_fixed(constraints, keys):
            violations.append(f"constraint_missing:{keys[0].replace(' ', '_')}")

    if cutout_angle is not None:
        violations.extend(_angle_violations(spec, cutout_angle))

    if previous is not None:
        violations.extend(_refine_violations(spec, previous, targeted_fields or []))

    return list(dict.fromkeys(violations))


def _refine_violations(
    spec: dict[str, Any], previous: dict[str, Any], targeted: list[str]
) -> list[str]:
    """FR-028 / T052: targeted fields must change and `changedFromPrevious` must be truthful."""
    out: list[str] = []
    changed = {f for f in SPEC_FIELDS if spec.get(f) != previous.get(f)}
    declared = set(spec.get("changedFromPrevious") or [])
    if not changed:
        out.append("spec_unchanged")
    for field in targeted:
        if field not in SPEC_FIELDS:
            continue
        if field not in changed:
            out.append(f"targeted_field_unchanged:{field}")
        elif field not in declared:
            out.append(f"changed_not_declared:{field}")
    for field in sorted(declared - changed):
        out.append(f"declared_not_changed:{field}")
    return out


def ensure_distinct(specs: list[dict[str, Any]]) -> list[str]:
    """Specs for N candidates must differ in preset or composition (FR-026)."""
    out: list[str] = []
    for j in range(len(specs)):
        for i in range(j):
            a, b = specs[i], specs[j]
            if a.get("presetId") == b.get("presetId") and a.get("composition") == b.get(
                "composition"
            ):
                out.append(f"not_distinct:{j}:{i}")
    return out


def rotate_presets(
    presets: list[str],
    default: str,
    weights: dict[str, float],
    n: int,
    rng: random.Random | None = None,
) -> list[str]:
    """Default preset first, then weighted sampling without replacement; repeat when n > presets."""
    if n <= 0 or not presets:
        return []
    rng = rng or random.Random(0)
    unique = list(dict.fromkeys(presets))
    order: list[str] = [default] if default in unique else []
    pool = [p for p in unique if p not in order]
    while pool:
        total = sum(max(0.0, float(weights.get(p, 0.0))) for p in pool)
        if total <= 0:
            order.extend(pool)
            break
        pick = rng.random() * total
        acc = 0.0
        chosen = pool[-1]
        for p in pool:
            acc += max(0.0, float(weights.get(p, 0.0)))
            if pick < acc:
                chosen = p
                break
        order.append(chosen)
        pool.remove(chosen)
    return [order[i % len(order)] for i in range(n)]


_PLACEMENT_TEXT = {
    "left_third": "on the left third",
    "right_third": "on the right third",
    "center": "in the center",
    "lower_center": "in the lower center",
    "lower_left": "in the lower left",
    "lower_right": "in the lower right",
}
_ZONE_TEXT = {
    "top_30": "the top 30% of the frame",
    "bottom_25": "the bottom 25% of the frame",
    "left_third": "the left third of the frame",
    "right_third": "the right third of the frame",
    "top_20_bottom_20": "the top 20% and bottom 20% of the frame",
}


def _words(value: str | None) -> str:
    return (value or "").replace("_", " ").strip()


# How the product reaches the frame (research R5, R6): `masked` edit canvas with the real product in
# the protected area, `reference` (engine draws it from the cutout reference, covered afterwards) or
# `empty` (generate-only: the engine never sees the product and leaves its spot free).
PRODUCT_MODES: tuple[str, ...] = ("reference", "masked", "empty")
_NO_SECOND_PRODUCT = (
    "do not draw the product anywhere else, no copy of it and no other jar, bottle, pouch, box "
    "or package"
)


def _subject_line(stype: str, where: str, size: str, mode: str) -> str:
    if stype == "people":
        return "Subject: everyday people, no product in hand"
    if mode == "masked":
        line = (
            f"Subject: the seller's real product already stands in Image 1 {where}{size}; that "
            "masked product area is reserved for the real product photo, so leave it untouched "
            f"and paint nothing into it, paint only the scene around it, and {_NO_SECOND_PRODUCT}"
        )
    elif mode == "empty":
        line = (
            f"Subject: leave an empty, well lit spot {where}{size} on the surface for the "
            f"seller's product photo, which is added afterwards; {_NO_SECOND_PRODUCT}"
        )
    else:
        line = (
            f"Subject: the seller's product exactly as in the first reference {where}{size}, "
            "shown exactly once"
        )
    if stype == "people_with_product":
        line += ", with people nearby"
    return line


def render_prompt(spec: dict[str, Any], product_mode: str = "reference") -> str:
    """Engine prompt in the fixed order (FR-027) plus the constant suffix. `product_mode` is one
    of `PRODUCT_MODES` (the image path decides it)."""
    pack = context_pack()
    scene = spec.get("scene") or {}
    subject = spec.get("subject") or {}
    camera = spec.get("camera") or {}
    lighting = spec.get("lighting") or {}
    grade = spec.get("grade") or {}
    space = spec.get("negativeSpace") or {}

    setting = (
        pack["settings"].get(scene.get("setting"), {}).get("text", _words(scene.get("setting")))
    )
    scene_line = f"Scene: {setting}"
    if scene.get("city"):
        scene_line += f" in {scene['city']}, Indonesia"
    if scene.get("description"):
        scene_line += f"; {scene['description']}"

    stype = subject.get("type", "product")
    where = _PLACEMENT_TEXT.get(subject.get("placement") or "", "")
    size = (
        f", about {round(float(subject['scale']) * 100)}% of the frame height"
        if subject.get("scale")
        else ""
    )
    subject_line = _subject_line(stype, where, size, product_mode)

    details: list[str] = []
    for person in spec.get("people") or []:
        bits = [f"fictional adult in their {person.get('ageBand')}", _words(person.get("role"))]
        if person.get("attire"):
            bits.append(f"wearing {person['attire']}")
        if person.get("hijab"):
            bits.append("wearing a hijab")
        details.append(" ".join(b for b in bits if b))
    for prop in spec.get("props") or []:
        details.append(pack["props"].get(prop, {}).get("text", _words(prop)))
    details.extend(str(i) for i in spec.get("imperfections") or [])
    grade_bits = [f"{grade.get('saturation', 'natural')} colors"]
    if grade.get("grain") and grade.get("grain") != "none":
        grade_bits.append(f"{grade['grain']} film grain")
    details.append(", ".join(grade_bits))
    details_line = "Details: " + "; ".join(d for d in details if d)

    comp = [f"{_words(spec.get('composition'))} composition"] if spec.get("composition") else []
    comp.append(
        f"{_words(camera.get('angle'))} angle, {_words(camera.get('lens'))} lens, "
        f"{_words(camera.get('framing'))} framing, {camera.get('dof', 'moderate')} depth of field"
    )
    if space.get("zone"):
        comp.append(
            f"keep {_ZONE_TEXT.get(space['zone'], _words(space['zone']))} calm and low detail"
        )
    comp_line = "Composition and camera: " + "; ".join(comp)

    light = (
        pack["light"].get(lighting.get("source"), {}).get("text", _words(lighting.get("source")))
    )
    light_line = f"Lighting: {light}, {lighting.get('quality', 'soft')} light"
    if lighting.get("time"):
        light_line += f", around {lighting['time']}"

    constraints = normalize_constraints(spec)["constraints"]
    constraints_line = "Constraints: " + "; ".join(constraints)
    use_line = f"Intended use: {spec.get('intendedUse', '')}".rstrip()

    lines = [
        scene_line,
        subject_line,
        details_line,
        comp_line,
        light_line,
        constraints_line,
        use_line,
    ]
    return "\n".join(line.rstrip(". ") + "." for line in lines) + "\n" + PROMPT_SUFFIX


def prompt_hash(prompt: str) -> str:
    return hashlib.sha256(prompt.encode("utf-8")).hexdigest()
