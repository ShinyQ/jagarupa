"""T009, FR-025/FR-026: library index field contract.

Checks the 003 field set (`contracts/library/assets-idx.library-fields.json`) against the code
that builds documents, forbids fields that could carry paths, links or personal data, and checks
the additive merge into the index definition. When 002's `infra/data/search/assets-idx.json`
exists, overlapping fields must agree on type and dimensions (no recreate needed).
"""

from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from app.library.models import LibraryAsset
from app.library.search.documents import INDEX_FIELDS, build_document

REPO = Path(__file__).resolve().parents[4]
FRAGMENT = REPO / "contracts" / "library" / "assets-idx.library-fields.json"
BASE_INDEX = REPO / "infra" / "data" / "search" / "assets-idx.json"
STEP = REPO / "infra" / "hooks" / "postprovision.d" / "31-library-index.py"
STEP_SCHEMA = REPO / "specs" / "002-infra-deploy" / "contracts" / "postprovision-step.schema.json"
EXAMPLE = REPO / "contracts" / "library" / "examples" / "library-asset.ready.json"
FORBIDDEN_NAME = re.compile(
    r"(path|url|uri|link|sas|blob|uploader|uploaded|email|phone|name$)", re.IGNORECASE
)
ALLOWED_NAMES = {"productName"}


def _fragment() -> dict:
    return json.loads(FRAGMENT.read_text(encoding="utf-8"))


def _step():
    spec = importlib.util.spec_from_file_location("library_index_step", STEP)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_fragment_fields_match_document_builder():
    names = {f.get("mapsTo") or f["name"] for f in _fragment()["fields"]}
    assert names == set(INDEX_FIELDS)
    asset = LibraryAsset.model_validate(json.loads(EXAMPLE.read_text(encoding="utf-8")))
    doc = build_document(asset, text_vector=[0.0] * 3072, image_vector=[0.0] * 1024)
    assert set(doc) <= names
    assert doc["tenantId"] == asset.tenantId and doc["kind"] == "library"


def test_no_forbidden_fields():
    for field in _fragment()["fields"]:
        name = field["name"]
        if name in ALLOWED_NAMES:
            continue
        assert not FORBIDDEN_NAME.search(name), f"index field {name} looks like personal data"
    asset = LibraryAsset.model_validate(json.loads(EXAMPLE.read_text(encoding="utf-8")))
    text = json.dumps(build_document(asset))
    assert "blob" not in text and "http" not in text and asset.lineage.uploadedBy not in text


def test_types_dims_and_semantic():
    fragment = _fragment()
    by_name = {f["name"]: f for f in fragment["fields"]}
    assert by_name["id"].get("key") is True
    assert by_name["tenantId"]["filterable"] is True
    assert by_name["tenantId"].get("retrievable") is False
    assert by_name["textVector"]["dimensions"] == 3072
    assert by_name["imageVector"]["dimensions"] == 1024
    sem = fragment["semantic"]
    assert sem["name"] == "sem"
    for field in [sem["titleField"], *sem["contentFields"], *sem["keywordsFields"]]:
        assert by_name[field].get("searchable") is True, field


def test_additive_merge_and_conflict_detection():
    step = _step()
    fragment = _fragment()
    base = {
        "name": "assets-idx",
        "fields": [
            {"name": "id", "type": "Edm.String", "key": True, "filterable": True},
            {"name": "tenantId", "type": "Edm.String", "filterable": True, "retrievable": False},
            {"name": "textVector", "type": "Collection(Edm.Single)", "dimensions": 3072},
            {"name": "imageVector", "type": "Collection(Edm.Single)", "dimensions": 1024},
        ],
    }
    merged, changes, conflicts = step.merge_index(base, fragment)
    assert not conflicts and changes > 0
    assert {f["name"] for f in merged["fields"]} >= set(INDEX_FIELDS)
    assert base["fields"][0] in merged["fields"]
    again, changes_again, _ = step.merge_index(merged, fragment)
    assert changes_again == 0 and again == merged

    bad = json.loads(json.dumps(base))
    bad["fields"][2]["dimensions"] = 1536
    _, _, conflicts = step.merge_index(bad, fragment)
    assert any("textVector.dimensions" in c for c in conflicts)


def test_step_result_shape_without_endpoint(monkeypatch):
    monkeypatch.delenv("AZURE_SEARCH_ENDPOINT", raising=False)
    result = _step().run({})
    assert result["status"] == "skip" and result["step"] == "31_library_index"
    if STEP_SCHEMA.exists():
        schema = json.loads(STEP_SCHEMA.read_text(encoding="utf-8"))
        assert not list(Draft202012Validator(schema).iter_errors(result))


@pytest.mark.skipif(not BASE_INDEX.exists(), reason="002 index definition not merged yet")
def test_base_index_is_compatible():
    step = _step()
    base = json.loads(BASE_INDEX.read_text(encoding="utf-8"))
    _, _, conflicts = step.merge_index(base, _fragment())
    assert not conflicts, conflicts
