"""T010 (constitution XIII): the 013 health contracts are valid 2020-12 schemas, the examples
validate, everything is flat (no anyOf, oneOf, allOf), tenant shapes carry no tenant id, the eval
summary has no run id or image URL fields, the vendored api copies equal `contracts/health/`, and
the response models use exactly the schema property names."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator, FormatChecker

from app.health import models
from app.health.config import SCHEMA_DIR, validator_for

REPO = Path(__file__).resolve().parents[4]
CONTRACTS = REPO / "contracts" / "health"
SCHEMAS = (
    "health-snapshot.v1.schema.json",
    "eval-summary.v1.schema.json",
    "health-config.v1.schema.json",
)
OPERATOR_DEFS = {"OperatorTenantRow", "OperatorTenantPage"}


def load(name: str) -> dict[str, Any]:
    return json.loads((CONTRACTS / name).read_text(encoding="utf-8"))


def walk(node: Any, path: str = ""):
    if isinstance(node, dict):
        yield path, node
        for key, value in node.items():
            yield from walk(value, f"{path}/{key}")
    elif isinstance(node, list):
        for i, value in enumerate(node):
            yield from walk(value, f"{path}/{i}")


@pytest.mark.parametrize("name", SCHEMAS)
def test_schema_valid_and_flat(name):
    schema = load(name)
    Draft202012Validator.check_schema(schema)
    assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    for path, node in walk(schema):
        for keyword in ("anyOf", "oneOf", "allOf"):
            assert keyword not in node, f"{name}{path} uses {keyword}"


@pytest.mark.parametrize("name", SCHEMAS)
def test_vendored_copy_matches_contract(name):
    assert (SCHEMA_DIR / name).read_text(encoding="utf-8") == (CONTRACTS / name).read_text(
        encoding="utf-8"
    )


@pytest.mark.parametrize(
    ("example", "definition"),
    [
        ("tenant-health.example.json", "TenantHealthSnapshot"),
        ("seller-health-card.example.json", "SellerHealthCard"),
    ],
)
def test_snapshot_examples_validate(example, definition):
    doc = json.loads((CONTRACTS / "examples" / example).read_text(encoding="utf-8"))
    validator = validator_for(SCHEMA_DIR / SCHEMAS[0], definition)
    errors = list(validator.iter_errors(doc))
    assert not errors, errors[0].message
    getattr(models, definition).model_validate(doc)


@pytest.mark.parametrize(
    "example", ["eval-summary.example.json", "eval-summary.v1.1.example.json"]
)
def test_eval_example_validates(example):
    """The 013 reader accepts the 1.0 example and the 016 minor 1.1 example."""
    doc = json.loads((CONTRACTS / "examples" / example).read_text())
    validator = Draft202012Validator(load(SCHEMAS[1]), format_checker=FormatChecker())
    assert not list(validator.iter_errors(doc))
    models.EvalSummary.model_validate(doc)


def test_tenant_shapes_have_no_tenant_id():
    defs = load(SCHEMAS[0])["$defs"]
    for name, schema in defs.items():
        if name in OPERATOR_DEFS:
            continue
        for path, node in walk(schema):
            assert "tenantId" not in (node.get("properties") or {}), f"{name}{path}"


def test_eval_summary_has_no_run_or_image_fields():
    names = {key for _, node in walk(load(SCHEMAS[1])) for key in (node.get("properties") or {})}
    for banned in ("runId", "imageUrl", "imageRef", "briefText", "prompt", "brief", "url"):
        assert banned not in names
    assert "reportUrl" in names


def test_models_match_schema_properties():
    defs = load(SCHEMAS[0])["$defs"]
    for name, schema in defs.items():
        model = getattr(models, name, None)
        if model is None:
            continue
        fields = {f.alias or key for key, f in model.model_fields.items()}
        assert fields == set(schema["properties"]), name
    nested = {
        "TenantHealthSnapshot": {
            "slopBands": models.SlopBands,
            "fidelity": models.Fidelity,
            "refusals": models.Refusals,
            "safety": models.Safety,
            "cost": models.Cost,
            "credits": models.Credits,
            "latency": models.Latency,
            "value": models.Value,
            "query": models.HealthQueryView,
        },
        "OperatorHealthSnapshot": {"query": models.OperatorQueryView},
    }
    for parent, children in nested.items():
        for prop, model in children.items():
            schema = defs[parent]["properties"][prop]
            if "$ref" in schema:
                schema = defs[schema["$ref"].split("/")[-1]]
            fields = {f.alias or key for key, f in model.model_fields.items()}
            assert fields == set(schema["properties"]), f"{parent}.{prop}"


def test_every_operation_is_get():
    from scripts.export_openapi import build_spec

    paths = build_spec()["paths"]
    health = {p: ops for p, ops in paths.items() if "brand-health" in p}
    assert len(health) == 12
    for path, ops in health.items():
        assert set(ops) == {"get"}, path
