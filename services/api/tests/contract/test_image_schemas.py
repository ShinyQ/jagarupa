"""T007: 005 schemas are valid 2020-12, flat, and their examples validate."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, FormatChecker

REPO = Path(__file__).resolve().parents[4]
IMAGES = REPO / "contracts" / "images"
SCHEMAS = sorted(IMAGES.glob("*.schema.json"))


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _validator(name: str) -> Draft202012Validator:
    schema = _load(IMAGES / name)
    return Draft202012Validator(schema, format_checker=FormatChecker())


@pytest.mark.parametrize("path", SCHEMAS, ids=lambda p: p.name)
def test_schema_valid_and_flat(path: Path):
    Draft202012Validator.check_schema(_load(path))
    text = path.read_text(encoding="utf-8")
    for word in ("anyOf", "oneOf", "allOf"):
        assert f'"{word}"' not in text


def test_examples_validate():
    caps = _validator("image-capabilities.v1.schema.json")
    for path in sorted((IMAGES / "examples").glob("capabilities.*.json")):
        assert not list(caps.iter_errors(_load(path))), path.name
    generation = _load(IMAGES / "examples" / "image-generation.flux.json")
    assert not list(_validator("image-generation.v1.schema.json").iter_errors(generation))
    provenance = _validator("image-provenance.v1.schema.json")
    assert not list(provenance.iter_errors(generation["provenance"]))
    parity = _load(IMAGES / "examples" / "engine-parity-report.json")
    assert not list(_validator("engine-parity-report.v1.schema.json").iter_errors(parity))
