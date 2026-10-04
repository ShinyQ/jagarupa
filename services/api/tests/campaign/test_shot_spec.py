"""Shot spec validator and renderer table test (T031, T052, FR-026 to FR-029)."""

from __future__ import annotations

import copy
import json
import random
from pathlib import Path
from typing import Any

import pytest

from app.campaign import shot_spec as ss

EXAMPLE = (
    Path(__file__).resolve().parents[4]
    / "specs/006-campaign-engine/contracts/examples/shot-spec.example.json"
)
PRESETS = ["pagi_di_warung", "meja_makan_hangat", "etalase_bersih"]


def base() -> dict[str, Any]:
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def mutate(path: str, value: Any) -> dict[str, Any]:
    spec = base()
    node = spec
    keys = path.split(".")
    for key in keys[:-1]:
        node = node[int(key)] if isinstance(node, list) else node[key]
    last = keys[-1]
    if isinstance(node, list):
        node[int(last)] = value
    else:
        node[last] = value
    return spec


def test_example_is_valid() -> None:
    assert ss.validate_shot_spec(base(), presets=PRESETS, risks=[]) == []


CASES: list[tuple[str, dict[str, Any], dict[str, Any], str]] = [
    ("preset", mutate("presetId", "gaya_asing"), {}, "preset_not_in_brand:gaya_asing"),
    (
        "setting",
        mutate("scene.setting", "paris_cafe"),
        {},
        "setting_not_in_context_pack:paris_cafe",
    ),
    ("prop", mutate("props", ["wine_bottle"]), {}, "prop_not_in_context_pack:wine_bottle"),
    (
        "light",
        mutate("lighting.source", "studio_strobe"),
        {},
        "light_not_in_context_pack:studio_strobe",
    ),
    (
        "negative snow",
        mutate("scene.description", "warung counter dusted with snow"),
        {},
        "negative_term:scene.description:snow",
    ),
    (
        "negative scandinavian",
        mutate("scene.description", "a Scandinavian style kitchen"),
        {},
        "negative_term:scene.description:scandinavian",
    ),
    (
        "text request",
        mutate("scene.description", "warung with a sign that says Keripik Enak"),
        {},
        "text_request:scene.description",
    ),
    (
        "lettering",
        mutate("imperfections", ["hand lettering on the jar"]),
        {},
        "text_request:imperfections.0",
    ),
    (
        "person name from risk",
        mutate("scene.description", "Raffi Ahmad tasting keripik at the warung"),
        {
            "risks": [
                {"kind": "real_person_name", "field": "keyMessage", "note": "Mentions Raffi Ahmad"}
            ]
        },
        "person_name:scene.description",
    ),
    (
        "person likeness",
        mutate(
            "people",
            [{"ageBand": "30s", "role": "seller who looks like a celebrity", "fictional": True}],
        ),
        {},
        "person_likeness:people.0.role",
    ),
    (
        "capitalized person name",
        mutate("people", [{"ageBand": "30s", "role": "Siti Nurhaliza serving", "fictional": True}]),
        {},
        "person_name:people.0.role",
    ),
    (
        "not fictional",
        mutate("people", [{"ageBand": "30s", "role": "seller"}]),
        {},
        "person_not_fictional:0",
    ),
    (
        "unsafe zone",
        base(),
        {"safe_zone_ok": {"bottom_25"}},
        "negative_space_unsafe:top_30",
    ),
    (
        "missing constraint",
        mutate("constraints", ["x", "y", "z"]),
        {},
        "constraint_missing:no_text",
    ),
    ("schema version", mutate("schemaVersion", 2), {}, "schema_version"),
    (
        "top-down cutout, eye-level camera",
        mutate("camera.angle", "eye_level"),
        {"cutout_angle": "top_down"},
        "cutout_angle_mismatch:top_down:eye_level",
    ),
    (
        "front cutout, top-down camera",
        mutate("camera.angle", "top_down"),
        {"cutout_angle": "front"},
        "cutout_angle_mismatch:front:top_down",
    ),
    (
        "front cutout, flatlay composition",
        mutate("composition", "top_down_flatlay"),
        {"cutout_angle": "front"},
        "cutout_angle_mismatch:front:top_down_flatlay",
    ),
    (
        "top-down cutout, lower placement",
        mutate("subject.placement", "lower_left"),
        {"cutout_angle": "top_down"},
        "cutout_placement_mismatch:top_down:lower_left",
    ),
]


@pytest.mark.parametrize(("name", "spec", "kwargs", "code"), CASES, ids=[c[0] for c in CASES])
def test_violation_table(
    name: str, spec: dict[str, Any], kwargs: dict[str, Any], code: str
) -> None:
    risks = kwargs.pop("risks", [])
    violations = ss.validate_shot_spec(spec, presets=PRESETS, risks=risks, **kwargs)
    assert code in violations, violations


def test_validate_does_not_mutate() -> None:
    spec = mutate("constraints", ["x", "y", "z"])
    before = copy.deepcopy(spec)
    ss.validate_shot_spec(spec, presets=PRESETS, risks=[])
    assert spec == before


def test_normalize_constraints_adds_fixed_items() -> None:
    spec = mutate("constraints", ["no Western kitchen elements", "keep it simple", "warm"])
    out = ss.normalize_constraints(spec)
    assert ss.validate_shot_spec(out, presets=PRESETS, risks=[]) == []
    assert out["constraints"][-3:] == spec["constraints"]
    assert spec["constraints"] == ["no Western kitchen elements", "keep it simple", "warm"]
    assert ss.normalize_constraints(out)["constraints"] == out["constraints"]


def test_refine_rule_changed_from_previous() -> None:
    prev = base()
    targeted = ["lighting", "props"]

    same = copy.deepcopy(prev)
    v = ss.validate_shot_spec(
        same, presets=PRESETS, risks=[], previous=prev, targeted_fields=targeted
    )
    assert "spec_unchanged" in v
    assert "targeted_field_unchanged:lighting" in v

    partial = copy.deepcopy(prev)
    partial["lighting"]["source"] = "overcast_daylight"
    partial["changedFromPrevious"] = ["lighting", "grade"]
    v = ss.validate_shot_spec(
        partial, presets=PRESETS, risks=[], previous=prev, targeted_fields=targeted
    )
    assert "targeted_field_unchanged:props" in v
    assert "declared_not_changed:grade" in v
    assert "targeted_field_unchanged:lighting" not in v

    good = copy.deepcopy(prev)
    good["lighting"]["source"] = "overcast_daylight"
    good["props"] = ["daun_pisang", "piring_enamel"]
    good["changedFromPrevious"] = ["lighting", "props"]
    assert (
        ss.validate_shot_spec(
            good, presets=PRESETS, risks=[], previous=prev, targeted_fields=targeted
        )
        == []
    )

    undeclared = copy.deepcopy(good)
    undeclared["changedFromPrevious"] = ["lighting"]
    v = ss.validate_shot_spec(
        undeclared, presets=PRESETS, risks=[], previous=prev, targeted_fields=targeted
    )
    assert v == ["changed_not_declared:props"]


def test_ensure_distinct() -> None:
    a = base()
    b = copy.deepcopy(a)
    assert ss.ensure_distinct([a, b]) == ["not_distinct:1:0"]
    b["composition"] = "thirds_left"
    c = copy.deepcopy(a)
    c["presetId"] = "etalase_bersih"
    assert ss.ensure_distinct([a, b, c]) == []


def test_render_prompt_fixed_order_and_hash() -> None:
    prompt = ss.render_prompt(base())
    labels = [
        "Scene:",
        "Subject:",
        "Details:",
        "Composition and camera:",
        "Lighting:",
        "Constraints:",
        "Intended use:",
    ]
    positions = [prompt.index(label) for label in labels]
    assert positions == sorted(positions)
    assert prompt.endswith(ss.PROMPT_SUFFIX)
    assert "cobek ulekan" in prompt and "soft window light from the left" in prompt
    assert "no text, letters, logos or signage" in prompt
    assert "\u2014" not in prompt
    assert ss.render_prompt(base()) == prompt
    assert ss.prompt_hash(prompt) == ss.prompt_hash(prompt)
    assert len(ss.prompt_hash(prompt)) == 64
    other = mutate("lighting.source", "hard_sun")
    assert ss.prompt_hash(ss.render_prompt(other)) != ss.prompt_hash(prompt)


def test_rotate_presets_default_first_and_repeat() -> None:
    weights = {"pagi_di_warung": 0.4, "meja_makan_hangat": 0.3, "etalase_bersih": 0.3}
    order = ss.rotate_presets(PRESETS, "pagi_di_warung", weights, 4, random.Random(7))
    assert order[0] == "pagi_di_warung"
    assert set(order[:3]) == set(PRESETS)
    assert order[3] == order[0]
    assert ss.rotate_presets(PRESETS, "etalase_bersih", weights, 1) == ["etalase_bersih"]
    assert ss.rotate_presets(PRESETS, "pagi_di_warung", weights, 2) == ss.rotate_presets(
        PRESETS, "pagi_di_warung", weights, 2
    )


def test_rotate_presets_follows_weights() -> None:
    weights = {"pagi_di_warung": 0.1, "meja_makan_hangat": 0.8, "etalase_bersih": 0.1}
    rng = random.Random(1)
    seconds = [ss.rotate_presets(PRESETS, "pagi_di_warung", weights, 2, rng)[1] for _ in range(400)]
    assert seconds.count("meja_makan_hangat") > 250


@pytest.mark.parametrize("angle", ["high", "front", None])
def test_compatible_or_unknown_cutout_angle_passes(angle: str | None) -> None:
    assert ss.validate_shot_spec(base(), presets=PRESETS, risks=[], cutout_angle=angle) == []


@pytest.mark.parametrize(
    ("texts", "angle"),
    [
        (["Flat lay of chili jars", "sambal"], "top_down"),
        (["Foto produk tampak depan di meja"], "front"),
        (["Jar shot at a 45 degree angle"], "high"),
        (["A jar of chili sauce.", None], None),
    ],
)
def test_cutout_angle_from_record_text(texts: list[str | None], angle: str | None) -> None:
    assert ss.cutout_angle(texts) == angle


def test_render_prompt_product_modes() -> None:
    """Masked edits keep the protected product area untouched and forbid a second product;
    generate-only scenes leave the spot empty; the default still renders from the reference."""
    masked = ss.render_prompt(base(), "masked")
    assert "masked product area is reserved for the real product photo" in masked
    assert "leave it untouched and paint nothing into it" in masked
    assert "do not draw the product anywhere else" in masked
    empty = ss.render_prompt(base(), "empty")
    assert "leave an empty, well lit spot" in empty and "first reference" not in empty
    assert "do not draw the product anywhere else" in empty
    reference = ss.render_prompt(base())
    assert "exactly as in the first reference" in reference and "exactly once" in reference
    for prompt in (masked, empty, reference):
        positions = [prompt.index(label) for label in ("Scene:", "Subject:", "Details:")]
        assert positions == sorted(positions) and "\u2014" not in prompt
    assert len({ss.prompt_hash(p) for p in (masked, empty, reference)}) == 3
