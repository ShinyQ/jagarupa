"""Contract tests for the infra contracts (constitution XIII): no Azure access."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from jrhooks import CONTRACTS_DIR, REPO_ROOT, context

SPEC_CONTRACTS = REPO_ROOT / "specs" / "002-infra-deploy" / "contracts"
BASE = {
    "AZURE_ENV_NAME": "dev",
    "AZURE_SUBSCRIPTION_ID": "c0f8e8db-df85-4636-89a4-6f7f749a9791",
    "AZURE_RESOURCE_GROUP": "RG-RnD-JagaRupa",
    "JR_OWNER": "owner@example.com",
}


def test_runtime_copies_match_spec_contracts():
    for name in (
        "environment.schema.json",
        "resource-inventory.yaml",
        "image-engines.json",
        "postprovision-step.schema.json",
    ):
        assert (CONTRACTS_DIR / name).read_text() == (SPEC_CONTRACTS / name).read_text(), name


def test_environment_defaults_are_valid():
    assert context.validate(BASE) == []


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("JUDGE_REASONING_EFFORT", "xhigh"),
        ("CHAT_REASONING_EFFORT", "high"),
        ("JR_IMAGE_MODEL_DEFAULT", "gpt-image-2.5-sunburst"),
        ("AZURE_SUBSCRIPTION_ID", "00000000-0000-0000-0000-000000000000"),
    ],
)
def test_environment_rejects(key, value):
    assert context.validate({**BASE, key: value})


def test_engine_ids_match_001_catalog():
    catalog_001 = REPO_ROOT / "services" / "api" / "config" / "image_engines.yaml"
    if not catalog_001.exists():
        pytest.skip("001 image engine catalog not present")
    # The api catalog (005) uses lowercase engine ids and accepts the model-name ids of this
    # contract as `aliases`, so every api engine must be known here by id or alias.
    api_engines = yaml.safe_load(catalog_001.read_text())["engines"]
    names_001 = {n for e in api_engines for n in [e["id"], *e.get("aliases", [])]}
    engines = json.loads((CONTRACTS_DIR / "image-engines.json").read_text())
    ids_002 = {e["engineId"] for e in engines["engines"]}
    missing = [e["id"] for e in api_engines if not ({e["id"], *e.get("aliases", [])} & ids_002)]
    assert not missing, f"002 catalog lacks {missing}"
    default_on = {e["engineId"] for e in engines["engines"] if e["flag"] == "always"}
    assert default_on <= names_001
    assert set(engines["allowedUmkm"]) <= names_001
    assert set(engines["fallbackOrder"]) <= names_001


def test_postprovision_schema_validates_samples():
    import jsonschema

    schema = json.loads((CONTRACTS_DIR / "postprovision-step.schema.json").read_text())
    ok = {
        "step": "30_knowledge",
        "status": "warn",
        "summary": "fallback",
        "durationMs": 10,
        "fallbackApplied": "ga-no-model-kb",
    }
    jsonschema.validate(ok, schema)
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate({**ok, "status": "maybe"}, schema)
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate({**ok, "extra": 1}, schema)


def _walk_keys(node):
    if isinstance(node, dict):
        for k, v in node.items():
            yield k
            yield from _walk_keys(v)
    elif isinstance(node, list):
        for v in node:
            yield from _walk_keys(v)


@pytest.mark.parametrize("name", ["environment.schema.json", "postprovision-step.schema.json"])
def test_schemas_are_flat(name):
    schema = json.loads((CONTRACTS_DIR / name).read_text())
    assert not {"anyOf", "oneOf", "allOf"} & set(_walk_keys(schema))


def test_no_sunburst_or_astra_in_contracts():
    for path in Path(CONTRACTS_DIR).glob("*.json"):
        text = path.read_text()
        assert "sunburst" not in text
        assert "gpt-6-astra" not in text
