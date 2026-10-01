"""T008 (016): eval, telemetry, monitoring and health contracts are valid 2020-12 schemas, flat,
their examples validate, the merged eval summary accepts both the 013 1.0 and the 016 1.1
examples, and the telemetry registry is well formed with no forbidden names."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator, FormatChecker

REPO = Path(__file__).resolve().parents[5]
CONTRACTS = REPO / "contracts"
EVAL = CONTRACTS / "eval"
TELEMETRY = CONTRACTS / "telemetry"
MONITORING = CONTRACTS / "monitoring"
HEALTH = CONTRACTS / "health"
SPEC_013 = REPO / "specs" / "013-brand-health-dashboard" / "contracts"
DIRS = (EVAL, TELEMETRY, MONITORING, HEALTH)

EVAL_SCHEMAS = [
    "golden-set",
    "eval-run",
    "eval-result",
    "independent-judgment",
    "eval-gate",
    "preference-study",
    "rater-invite",
    "rating",
    "calibration-set",
    "redteam-report",
]
EXAMPLES = {
    EVAL / "examples" / "eval-gate.example.json": EVAL / "eval-gate.v1.schema.json",
    EVAL / "examples" / "eval-result.GB-01.example.json": EVAL / "eval-result.v1.schema.json",
    EVAL / "examples" / "eval-result.MR-02.example.json": EVAL / "eval-result.v1.schema.json",
    EVAL / "examples" / "independent-judgment.example.json": EVAL
    / "independent-judgment.v1.schema.json",
    HEALTH / "examples" / "eval-summary.example.json": HEALTH / "eval-summary.v1.schema.json",
    HEALTH / "examples" / "eval-summary.v1.1.example.json": HEALTH / "eval-summary.v1.schema.json",
}
COMBINATORS = {"anyOf", "oneOf", "allOf", "not"}
SUMMARY_V11_KEYS = {
    "suite",
    "gate",
    "abTests",
    "detectability",
    "judge",
    "counts",
    "calibrationVersions",
}


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def validator(schema: dict) -> Draft202012Validator:
    return Draft202012Validator(schema, format_checker=FormatChecker())


def errors(schema: dict, instance: object) -> list[str]:
    return [
        f"{list(e.absolute_path)}: {e.message}" for e in validator(schema).iter_errors(instance)
    ]


def combinator_paths(node: object, path: str = "$") -> list[str]:
    found: list[str] = []
    if isinstance(node, dict):
        for key, value in node.items():
            if key in COMBINATORS:
                found.append(f"{path}.{key}")
            found.extend(combinator_paths(value, f"{path}.{key}"))
    elif isinstance(node, list):
        for i, value in enumerate(node):
            found.extend(combinator_paths(value, f"{path}[{i}]"))
    return found


def all_schemas() -> list[Path]:
    return sorted(p for d in DIRS for p in d.rglob("*.schema.json"))


def test_expected_files_present():
    for name in EVAL_SCHEMAS:
        assert (EVAL / f"{name}.v1.schema.json").is_file(), name
    assert (TELEMETRY / "telemetry-attributes.v1.yaml").is_file()
    assert (TELEMETRY / "telemetry-attributes.v1.schema.json").is_file()
    assert (MONITORING / "alert-rules.v1.schema.json").is_file()
    assert (HEALTH / "eval-summary.v1.schema.json").is_file()
    for example in EXAMPLES:
        assert example.is_file(), example


@pytest.mark.parametrize("path", all_schemas(), ids=lambda p: str(p.relative_to(CONTRACTS)))
def test_schema_is_valid_2020_12_and_flat(path: Path):
    schema = load(path)
    assert schema.get("$schema") == "https://json-schema.org/draft/2020-12/schema"
    Draft202012Validator.check_schema(schema)
    assert combinator_paths(schema) == [], f"{path.name} uses combinators"


@pytest.mark.parametrize(
    ("example", "schema"), list(EXAMPLES.items()), ids=lambda p: getattr(p, "name", str(p))
)
def test_example_validates(example: Path, schema: Path):
    assert errors(load(schema), load(example)) == []


def test_golden_set_excerpt_briefs_validate():
    schema = load(EVAL / "golden-set.v1.schema.json")
    excerpt = yaml.safe_load((EVAL / "examples" / "golden-set.v1.excerpt.yaml").read_text("utf-8"))
    assert excerpt["goldenSetId"] == schema["properties"]["goldenSetId"]["const"]
    brief_schema = schema["properties"]["briefs"]["items"]
    assert excerpt["briefs"], "excerpt has no briefs"
    for brief in excerpt["briefs"]:
        assert errors(brief_schema, brief) == [], brief["id"]
    for key in ("goldenSetId", "datasetVersion", "released", "engineSlice", "studySubset"):
        assert errors(schema["properties"][key], excerpt[key]) == [], key


def test_merged_eval_summary_is_additive_over_013():
    merged = load(HEALTH / "eval-summary.v1.schema.json")
    base = load(SPEC_013 / "eval-summary.v1.schema.json")
    assert merged["required"] == base["required"]
    for key, value in base["properties"].items():
        assert merged["properties"][key] == value, key
    assert set(merged["properties"]) - set(base["properties"]) == SUMMARY_V11_KEYS
    assert merged["additionalProperties"] is False


def test_merged_eval_summary_accepts_1_0_and_1_1():
    schema = load(HEALTH / "eval-summary.v1.schema.json")
    v10 = load(HEALTH / "examples" / "eval-summary.example.json")
    v11 = load(HEALTH / "examples" / "eval-summary.v1.1.example.json")
    assert v10["schemaVersion"] == "1.0"
    assert v11["schemaVersion"] == "1.1"
    assert not SUMMARY_V11_KEYS & set(v10)
    assert errors(schema, v10) == []
    assert errors(schema, v11) == []
    bad = dict(v11, unknownField=1)
    assert errors(schema, bad)


def registry() -> dict:
    return yaml.safe_load((TELEMETRY / "telemetry-attributes.v1.yaml").read_text("utf-8"))


def test_telemetry_registry_validates():
    schema = load(TELEMETRY / "telemetry-attributes.v1.schema.json")
    # YAML parses unquoted dates as date objects; the schema expects strings.
    data = json.loads(json.dumps(registry(), default=str))
    assert errors(schema, data) == []


def test_telemetry_names_unique_and_not_forbidden():
    data = registry()
    names = [a["name"] for a in data["attributes"]]
    assert len(names) == len(set(names)), "duplicate attribute names"
    aliases = {d["alias"] for d in data["deprecated"]}
    assert not aliases & set(names), "deprecated alias listed as canonical"
    assert {d["canonical"] for d in data["deprecated"]} <= set(names)
    forbidden_names = set(data["forbidden"]["names"])
    assert "jagarupa.tier" in forbidden_names
    fragments = set(data["forbidden"]["fragments"])
    for name in names + sorted(aliases):
        assert name not in forbidden_names, name
        assert "tier" not in name.split("."), name
        segments = set(re.split(r"[._]", name))
        hits = {f for f in fragments if f in segments or ("_" in f and f in name)}
        assert not hits, f"{name} contains forbidden fragment {hits}"


def test_no_em_dash_in_contract_files():
    offenders = [
        str(p.relative_to(REPO))
        for d in DIRS
        for p in d.rglob("*")
        if p.is_file() and "\u2014" in p.read_text("utf-8")
    ]
    assert offenders == []


AUDIT = CONTRACTS / "audit"
PATCHES = EVAL / "patches"


def test_merged_audit_record_accepts_run_trace_id():
    schema = load(AUDIT / "asset-audit-record.v1.schema.json")
    patch = load(PATCHES / "asset-audit-record.v1.patch.json")
    run = schema["properties"]["run"]["properties"]
    for key, value in patch["addOptionalProperties"].items():
        assert run[key] == value
        assert key not in schema["properties"]["run"]["required"]
    record = load(AUDIT / "examples" / "asset-audit-record.busari-ig-feed.json")
    assert errors(schema, record) == []
    traced = {**record, "run": {**record["run"], "traceId": "4bf92f3577b34da6a3ce929d0e0e4736"}}
    assert errors(schema, traced) == []
    bad = {**record, "run": {**record["run"], "traceId": "4BF92F3577B34DA6"}}
    assert errors(schema, bad)
    assert combinator_paths(schema) == []


def test_merged_audit_entry_accepts_eval_actions():
    from app.tenancy.audit import AUDIT_ACTIONS

    schema = load(AUDIT / "audit-entry.v1.schema.json")
    patch = load(PATCHES / "audit-entry.v1.patch.json")
    actions = patch["actionsAdded"]
    assert set(actions) <= set(schema["properties"]["action"]["examples"])
    assert set(actions) <= AUDIT_ACTIONS
    for name, shape in patch["$defs"].items():
        assert schema["$defs"][name] == shape
    assert combinator_paths(schema) == []
    base = {
        "id": "ae-01JEVAL0000000000001",
        "type": "audit_entry",
        "tenantId": "_platform",
        "actor": "u-ops",
        "target": "evalrun:er-01JEVAL0000000000001",
        "createdAt": "2026-10-01T00:00:00Z",
        "seq": 1,
        "prevHash": "0" * 64,
        "hash": "a" * 64,
        "retainUntil": "2031-10-01T00:00:00Z",
        "chainVersion": 1,
    }
    for action in actions:
        assert errors(schema, {**base, "action": action}) == [], action
