"""T009: catalog parity. Schema enums for fonts, presets, categories, channels and registers equal
the ids in `config/brand/*.yaml`; every hard gate id exists in `rule_ids.yaml`; template weights
sum to 100; regulated patterns compile."""

from __future__ import annotations

import re

from app.brand import schemas
from app.brand.catalogs import CATEGORIES, CHANNELS, catalogs


def _profile_props():
    return schemas.load("brand-kit-version.v1")["$defs"]["profile"]["properties"]


def test_fonts_match_schema_enums():
    families = set(catalogs().font_families)
    head = _profile_props()["typography"]["properties"]["headline"]["properties"]["family"]["enum"]
    synth = schemas.load("kit-synthesis.v1")["properties"]["fontPairings"]["items"]["properties"][
        "headline"
    ]["enum"]
    assert set(head) == families == set(synth)
    for family in catalogs().fonts["families"]:
        assert set(family["weights"]) <= {300, 400, 500, 600, 700, 800}


def test_presets_categories_channels_registers_match():
    props = _profile_props()
    presets = set(catalogs().preset_ids)
    assert set(props["stylePresets"]["items"]["properties"]["presetId"]["enum"]) == presets
    synth = schemas.load("kit-synthesis.v1")["properties"]
    assert set(synth["presets"]["items"]["properties"]["presetId"]["enum"]) == presets
    assert (
        set(props["category"]["enum"])
        == set(CATEGORIES)
        == set(catalogs().category_packs["categories"])
    )
    assert (
        set(props["channels"]["items"]["enum"])
        == set(CHANNELS)
        == set(catalogs().channel_packs["channels"])
    )
    assert set(props["tone"]["properties"]["register"]["enum"]) == set(catalogs().register_ids)
    assert set(synth["tone"]["properties"]["register"]["enum"]) == set(catalogs().register_ids)
    analysis = schemas.load("photo-analysis.v1")["properties"]["categoryGuess"]["enum"]
    assert set(analysis) == set(CATEGORIES)


def test_gates_are_registered_and_weights_sum_to_100():
    cat = catalogs()
    rules = set(cat.rule_ids["rules"])
    assert {g["id"] for g in cat.rubric_template["hard_gates"]} <= rules
    for spec in cat.category_packs["categories"].values():
        assert set(spec["gates"]) <= rules
        assert set(spec["banned"]) <= set(cat.rubric_template["banned_groups"])
    assert sum(c["weight"] for c in cat.rubric_template["criteria"]) == 100
    assert cat.rubric_template["scoring"]["pass_threshold"] == 75
    assert cat.rubric_template["refine"]["max_loops"] == 2


def test_every_catalog_has_a_version_and_no_tier():
    cat = catalogs()
    for name in vars(cat):
        data = getattr(cat, name)
        assert isinstance(data["version"], int)
        assert "tier" not in str(data).lower().split()


def test_regulated_patterns_compile_and_examples_match():
    from app.brand.regulated import normalize_registration

    rules = catalogs().regulated
    for spec in list(rules["registrations"].values()) + list(rules["halal"].values()):
        re.compile(spec["pattern"])
    assert normalize_registration("PIRT", "P-IRT No. 213320101234526", rules) == "213320101234526"
    assert normalize_registration("BPOM_MD", "BPOM RI MD 123456789012", rules) == "MD 123456789012"
    assert normalize_registration("BPOM_NA", "NA18191200123", rules) == "NA18191200123"
    assert normalize_registration("PIRT", "12345", rules) is None
