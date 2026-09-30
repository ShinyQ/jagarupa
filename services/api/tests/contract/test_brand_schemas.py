"""T007 / T010: frozen brand schemas are valid JSON Schema 2020-12, examples validate, the UMKM
policy is fixed (no tier field, pass 75, loop cap 2), model output schemas are strict-mode
compatible, no schema combinators anywhere, and the pydantic document models round-trip."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from app.brand import schemas
from app.brand.models import BrandKitVersion

REPO = Path(__file__).resolve().parents[4]
BRAND = REPO / "contracts" / "brand"
VENDORED = REPO / "services" / "api" / "app" / "brand" / "contracts"
EXAMPLE = json.loads(
    (BRAND / "examples" / "brand-kit-version.umkm.json").read_text(encoding="utf-8")
)
RESOLVED = json.loads((BRAND / "examples" / "resolved-brand.umkm.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("name", schemas.NAMES)
def test_schema_is_valid_2020_12_and_flat(name):
    text = (BRAND / f"{name}.schema.json").read_text(encoding="utf-8")
    Draft202012Validator.check_schema(json.loads(text))
    for word in ("anyOf", "oneOf", "allOf"):
        assert f'"{word}"' not in text


@pytest.mark.parametrize("name", schemas.NAMES)
def test_vendored_copy_matches_contract(name):
    assert (VENDORED / f"{name}.schema.json").read_text() == (
        BRAND / f"{name}.schema.json"
    ).read_text()


def test_examples_validate():
    schemas.check("brand-kit-version.v1", EXAMPLE)
    schemas.check("rubric.v1", EXAMPLE["rubric"])
    schemas.check("resolved-brand.v1", RESOLVED)
    schemas.check("rubric.v1", RESOLVED["rubric"])
    schemas.check("profile", RESOLVED["profile"])
    assert sum(c["weight"] for c in EXAMPLE["rubric"]["criteria"]) == 100


@pytest.mark.parametrize(
    "mutate",
    [
        lambda r: r.update(tier="umkm"),
        lambda r: r["scoring"].update(pass_threshold=80),
        lambda r: r["refine"].update(max_loops=3),
    ],
    ids=["tier-field", "pass-mark", "loop-cap"],
)
def test_rubric_policy_is_fixed(mutate):
    rubric = copy.deepcopy(EXAMPLE["rubric"])
    mutate(rubric)
    assert schemas.errors("rubric.v1", rubric)


def test_resolved_brand_rejects_tier_and_tenant():
    for key, value in (("tier", "umkm"), ("tenantId", "t-umkm-busari")):
        resolved = copy.deepcopy(RESOLVED)
        resolved[key] = value
        assert schemas.errors("resolved-brand.v1", resolved)


def _strict(node, path="$"):
    if isinstance(node, dict):
        if node.get("type") == "object" or (
            isinstance(node.get("type"), list) and "object" in node["type"]
        ):
            props = node.get("properties", {})
            assert node.get("additionalProperties") is False, f"{path} additionalProperties"
            assert set(node.get("required", [])) == set(props), f"{path} required"
        for key, value in node.items():
            _strict(value, f"{path}.{key}")
    elif isinstance(node, list):
        for n, item in enumerate(node):
            _strict(item, f"{path}[{n}]")


@pytest.mark.parametrize("name", ["photo-analysis.v1", "kit-synthesis.v1"])
def test_model_output_schemas_are_strict_mode_compatible(name):
    _strict(schemas.load(name))


def test_version_model_round_trip():
    version = BrandKitVersion.model_validate(EXAMPLE)
    assert version.to_doc() == EXAMPLE | {"meta": version.to_doc()["meta"]}
    view = version.to_view()
    assert "tenantId" not in view and "files" not in view
    schemas.check("profile", view["profile"])
