"""T009 (014): planner contracts are valid 2020-12 schemas, flat, carry no tenant id, and their
examples validate (the plan example resolves the merged CampaignBrief by `$id`)."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

REPO = Path(__file__).resolve().parents[4]
PLANNER = REPO / "contracts" / "planner"
EXAMPLES = PLANNER / "examples"
BRIEF = REPO / "contracts" / "campaign" / "campaign-brief.v1.schema.json"
NOTIFICATION_BASE = REPO / "contracts" / "approval" / "notification.v1.schema.json"
NOTIFICATION_PATCH = PLANNER / "patches" / "notification.v1.patch.json"
# Additive brief patches of earlier features that may not be merged into contracts/campaign yet.
BRIEF_PATCHES = sorted((REPO / "specs").glob("0*/contracts/campaign-brief.v1.patch.json"))

SCHEMAS = sorted(PLANNER.glob("*.schema.json"))
SCHEMA_EXAMPLES = sorted(
    p for p in EXAMPLES.glob("*.json") if not p.name.startswith("notification.")
)
NOTIFICATION_EXAMPLES = sorted(EXAMPLES.glob("notification.*.json"))


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _merged_brief() -> dict:
    brief = copy.deepcopy(_load(BRIEF))
    for patch in map(_load, BRIEF_PATCHES):
        for name, prop in patch.get("properties", {}).items():
            brief["properties"].setdefault(name, prop)
    return brief


def _registry() -> Registry:
    schemas = [*map(_load, SCHEMAS), _merged_brief()]
    resources = [(s["$id"], Resource.from_contents(s)) for s in schemas]
    return Registry().with_resources(resources)


def _walk(node, path=""):
    if isinstance(node, dict):
        for key, value in node.items():
            yield path, key, value
            yield from _walk(value, f"{path}/{key}")
    elif isinstance(node, list):
        for i, value in enumerate(node):
            yield from _walk(value, f"{path}/{i}")


def test_planner_schemas_found():
    assert len(SCHEMAS) >= 7
    assert SCHEMA_EXAMPLES and NOTIFICATION_EXAMPLES


@pytest.mark.parametrize("path", SCHEMAS, ids=lambda p: p.name)
def test_schema_is_valid_2020_12(path):
    schema = _load(path)
    assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    Draft202012Validator.check_schema(schema)


@pytest.mark.parametrize("path", SCHEMA_EXAMPLES, ids=lambda p: p.name)
def test_example_validates(path):
    schema = _load(PLANNER / f"{path.name.split('.')[0]}.v1.schema.json")
    validator = Draft202012Validator(schema, registry=_registry(), format_checker=FormatChecker())
    errors = [e.message for e in validator.iter_errors(_load(path))]
    assert errors == [], errors


def test_notification_examples_against_merged_schema():
    if not NOTIFICATION_BASE.is_file():
        pytest.skip("010 notification schema not merged yet")
    patch = _load(NOTIFICATION_PATCH)
    schema = copy.deepcopy(_load(NOTIFICATION_BASE))
    for field, values in patch["enumAdditions"].items():
        schema["properties"][field]["enum"] = [*schema["properties"][field]["enum"], *values]
    schema["properties"].update(patch["properties"])
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    for path in NOTIFICATION_EXAMPLES:
        assert list(validator.iter_errors(_load(path))) == [], path.name


def test_notification_examples_match_patch_fields():
    patch = _load(NOTIFICATION_PATCH)
    kinds = set(patch["enumAdditions"]["kind"])
    for path in NOTIFICATION_EXAMPLES:
        example = _load(path)
        assert example["kind"] in kinds
        for name, prop in patch["properties"].items():
            if name in example:
                assert not list(Draft202012Validator(prop).iter_errors(example[name])), name


@pytest.mark.parametrize("path", [*SCHEMAS, *PLANNER.glob("patches/*.json")], ids=lambda p: p.name)
def test_flat_and_no_tenant_id(path):
    for where, key, value in _walk(_load(path)):
        assert key not in {"anyOf", "oneOf", "allOf"}, f"{path.name}{where}/{key}"
        if key == "properties" and isinstance(value, dict):
            assert "tenantId" not in value, f"{path.name}{where}"
        if key == "required" and isinstance(value, list):
            assert "tenantId" not in value, f"{path.name}{where}"
