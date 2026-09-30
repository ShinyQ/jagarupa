"""FR-053, T007: LibraryAsset v1 and verbalization v1 contracts.

Examples validate against the frozen schemas, the pydantic record round-trips the example, the
schemas are flat (no combinators) and the category and tip enums agree across both schemas,
`config/library.yaml` and the i18n message files.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, FormatChecker

from app.core.config import Settings
from app.library.config import LibraryConfig
from app.library.models import CATEGORIES, RETAKE_TIP_IDS, LibraryAsset

REPO = Path(__file__).resolve().parents[4]
LIB = REPO / "contracts" / "library"
ASSET_SCHEMA = LIB / "library-asset.v1.schema.json"
VERBAL_SCHEMA = LIB / "verbalization.v1.schema.json"
EXAMPLES = sorted((LIB / "examples").glob("library-asset.*.json"))


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def asset_validator() -> Draft202012Validator:
    schema = _load(ASSET_SCHEMA)
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, format_checker=FormatChecker())


@pytest.fixture(scope="module")
def config() -> LibraryConfig:
    return LibraryConfig.load(Settings(_env_file=None).library_config_path)


def test_schemas_are_flat():
    for path in (ASSET_SCHEMA, VERBAL_SCHEMA):
        text = path.read_text(encoding="utf-8")
        for word in ("anyOf", "oneOf", "allOf"):
            assert f'"{word}"' not in text, f"{path.name} uses {word}"
        Draft202012Validator.check_schema(json.loads(text))


def test_examples_validate_and_round_trip(asset_validator):
    assert EXAMPLES, "contracts/library/examples must hold at least one LibraryAsset example"
    for path in EXAMPLES:
        example = _load(path)
        errors = [e.message for e in asset_validator.iter_errors(example)]
        assert not errors, f"{path.name}: {errors}"
        record = LibraryAsset.model_validate(example)
        dumped = record.to_doc()
        assert not [e.message for e in asset_validator.iter_errors(dumped)]
        assert dumped == example


def test_view_drops_tenant_and_files():
    record = LibraryAsset.model_validate(_load(EXAMPLES[0]))
    view = record.to_view(etag="e1").model_dump()
    text = json.dumps(view)
    assert "tenantId" not in view and "files" not in view
    assert record.tenantId not in text
    assert "blob" not in json.dumps(view["cutout"])


def test_category_enums_agree(config):
    asset = _load(ASSET_SCHEMA)
    verbal = _load(VERBAL_SCHEMA)
    schema_categories = asset["$defs"]["category"]["enum"]
    assert schema_categories == verbal["properties"]["category"]["enum"]
    assert schema_categories == list(CATEGORIES) == config.categories
    for locale in ("id", "en"):
        messages = _load(REPO / "messages" / f"{locale}.json")
        labels = messages.get("library", {}).get("category", {})
        missing = [c for c in schema_categories if c not in labels]
        assert not missing, f"messages/{locale}.json missing library.category.{missing}"


def test_tip_catalog_agrees(config):
    verbal = _load(VERBAL_SCHEMA)
    schema_tips = verbal["properties"]["retakeTipIds"]["items"]["enum"]
    assert schema_tips == list(RETAKE_TIP_IDS) == config.retakeTips.ids
    for locale in ("id", "en"):
        tips = _load(REPO / "messages" / f"{locale}.json").get("library", {}).get("tip", {})
        for tip in schema_tips:
            assert {"title", "body"} <= set(tips.get(tip, {})), f"{locale}: library.tip.{tip}"


def test_verbalization_schema_is_strict_mode_compatible():
    schema = _load(VERBAL_SCHEMA)
    assert schema["additionalProperties"] is False
    assert sorted(schema["required"]) == sorted(schema["properties"])
