"""T015 golden test: rubric instantiation reproduces the frozen UMKM example (pass 75, loop
cap 2, no tier field). The `slop` group carries the full doc 20 list, a superset of the
example's sample."""

from __future__ import annotations

import copy
import json
from pathlib import Path

from app.brand import schemas
from app.brand.catalogs import catalogs
from app.brand.rubric import instantiate_rubric, rules_packs

EXAMPLE = Path(__file__).resolve().parents[4] / "contracts" / "brand" / "examples"


def _example() -> dict:
    return json.loads((EXAMPLE / "brand-kit-version.umkm.json").read_text(encoding="utf-8"))


def _instantiate(profile: dict) -> dict:
    return instantiate_rubric(
        profile,
        catalogs(),
        brand_id="b-01JAGARUPABUSARI0001",
        version=1,
        effective_date="2026-09-30",
    )


def test_food_rubric_matches_example():
    kit = _example()
    rubric = _instantiate(kit["profile"])
    expected = kit["rubric"]
    got_slop = rubric["banned_terms"].pop("slop")
    want_slop = expected["banned_terms"].pop("slop")
    assert set(want_slop["id"]) <= set(got_slop["id"])
    assert set(want_slop["en"]) <= set(got_slop["en"])
    assert got_slop["severity"] == want_slop["severity"]
    assert rubric == expected
    assert rules_packs(kit["profile"], catalogs()) == kit["rulesPacks"]


def test_rubric_validates_and_has_fixed_policy():
    rubric = _instantiate(_example()["profile"])
    schemas.check("rubric.v1", rubric)
    assert "tier" not in rubric
    assert rubric["scoring"]["pass_threshold"] == 75
    assert rubric["refine"]["max_loops"] == 2
    assert sum(c["weight"] for c in rubric["criteria"]) == 100


def test_cosmetics_adds_bpom_cos_gate():
    profile = copy.deepcopy(_example()["profile"])
    profile["category"] = "kosmetik"
    rubric = _instantiate(profile)
    gates = {g["id"]: g for g in rubric["hard_gates"]}
    assert gates["BPOM-COS-01"]["source"] == "category"
    assert "BPOM-FOOD-01" not in gates
    assert "cosmetic_medical" in rubric["banned_terms"]
    schemas.check("rubric.v1", rubric)


def test_voice_samples_exempt_slop_phrases_only():
    profile = copy.deepcopy(_example()["profile"])
    profile["tone"]["voiceSamples"] = ["Rasanya memanjakan lidah, paling enak!"]
    rubric = _instantiate(profile)
    assert "memanjakan lidah" not in rubric["banned_terms"]["slop"]["id"]
    assert "paling" in rubric["banned_terms"]["superlatives"]["id"]
