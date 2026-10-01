"""016 T060 (FR-042, FR-047, FR-048): infra/monitoring/alert-rules.yaml validates against the
alert rules schema, its KQL reads only registry attributes (deprecated aliases only until their
removal date), never a tier, carries the eval exclusion where declared, and per-engine rules
expand per enabled engine."""

from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator

REPO = Path(__file__).resolve().parents[4]
RULES_PATH = REPO / "infra" / "monitoring" / "alert-rules.yaml"
SCHEMA_CANDIDATES = [
    REPO / "contracts" / "monitoring" / "alert-rules.v1.schema.json",
    REPO / "specs" / "016-eval-and-observability" / "contracts" / "alert-rules.v1.schema.json",
]
REGISTRY_CANDIDATES = [
    REPO / "contracts" / "telemetry" / "telemetry-attributes.v1.yaml",
    REPO / "specs" / "016-eval-and-observability" / "contracts" / "telemetry-attributes.v1.yaml",
]
EVAL_FILTER = 'isempty(tostring(customDimensions["jagarupa.eval_run"]))'
PLACEHOLDERS = {"minSample", "engine", "budgetAmount"}
# Custom event properties of jr.eval.gate and jr.eval.run (T046, T031); not span attributes.
EVENT_PROPERTIES = {"result", "state"}
DIMENSION_KEY = re.compile(r'customDimensions\[\s*"([^"]+)"\s*\]')
BARE_ATTRIBUTE = re.compile(
    r"(?<![\w.])((?:jagarupa|image|gen_ai)\.[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)*)"
)
PLACEHOLDER = re.compile(r"\{([A-Za-z]+)\}")


def _first(paths: list[Path]) -> Path:
    for path in paths:
        if path.exists():
            return path
    raise AssertionError(f"none of {paths} exists")


@pytest.fixture(scope="module")
def catalog() -> dict:
    return yaml.safe_load(RULES_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def registry() -> dict:
    return yaml.safe_load(_first(REGISTRY_CANDIDATES).read_text(encoding="utf-8"))


def _allowed_names(registry: dict, today: dt.date) -> tuple[set[str], set[str]]:
    canonical = {a["name"] for a in registry["attributes"]}
    aliases = {
        d["alias"]
        for d in registry.get("deprecated", [])
        if today < dt.date.fromisoformat(str(d["removeQueriesAfter"]))
    }
    return canonical, aliases


def _log_rules(catalog: dict) -> list[dict]:
    return [r for r in catalog["rules"] if r["kind"] == "log"]


def test_yaml_validates_against_schema(catalog: dict) -> None:
    schema = json.loads(_first(SCHEMA_CANDIDATES).read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)
    errors = [f"{list(e.path)}: {e.message}" for e in validator.iter_errors(catalog)]
    assert errors == []


def test_rule_ids_and_names_are_unique(catalog: dict) -> None:
    ids = [r["id"] for r in catalog["rules"]]
    names = [r["name"] for r in catalog["rules"]]
    assert len(ids) == len(set(ids))
    assert len(names) == len(set(names))


def test_catalog_covers_016_rules(catalog: dict) -> None:
    ids = {r["id"] for r in catalog["rules"]}
    assert {"A2", "A9", "A10", "A14", "A16", "A17", "A18", "A19", "A20", "A21", "A22", "A23"} <= ids


def test_every_rule_has_runbook_and_min_sample(catalog: dict) -> None:
    for rule in catalog["rules"]:
        assert rule["runbook"].strip(), rule["id"]
        assert isinstance(rule["minSample"], int) and rule["minSample"] >= 0, rule["id"]
        if rule["minSample"] > 0:
            message = f"{rule['id']} declares minSample but never uses it"
            assert "{minSample}" in (rule["query"] or ""), message


def test_log_rules_have_query_and_value_column(catalog: dict) -> None:
    for rule in _log_rules(catalog):
        assert rule["query"], rule["id"]
        assert rule["metric"] is None, rule["id"]
        query = rule["query"]
        assert re.search(r"\bvalue\s*=", query) or re.search(r"project value\b", query), rule["id"]


def test_queries_reference_only_registry_attributes(catalog: dict, registry: dict) -> None:
    canonical, aliases = _allowed_names(registry, dt.date.today())
    for rule in _log_rules(catalog):
        query = rule["query"]
        keys = set(DIMENSION_KEY.findall(query)) | set(BARE_ATTRIBUTE.findall(query))
        allowed = canonical | aliases | EVENT_PROPERTIES
        unknown = sorted(k for k in keys if k not in allowed)
        assert unknown == [], f"{rule['id']} uses attributes outside the registry: {unknown}"


def test_event_properties_only_on_eval_events(catalog: dict) -> None:
    for rule in _log_rules(catalog):
        used = set(DIMENSION_KEY.findall(rule["query"])) & EVENT_PROPERTIES
        if used:
            assert "customEvents" in rule["query"] and "jr.eval." in rule["query"], rule["id"]


def test_no_tier_and_no_forbidden_names(catalog: dict, registry: dict) -> None:
    forbidden = set(registry.get("forbidden", {}).get("names", []))
    for rule in catalog["rules"]:
        text = (rule["query"] or "") + rule["name"] + rule["runbook"]
        assert "tier" not in text.lower(), rule["id"]
        assert not any(name in text for name in forbidden), rule["id"]


def test_eval_exclusion_matches_flag(catalog: dict) -> None:
    for rule in _log_rules(catalog):
        has_filter = EVAL_FILTER in rule["query"]
        message = f"{rule['id']}: excludeEval={rule['excludeEval']} filter={has_filter}"
        assert has_filter == rule["excludeEval"], message


def test_placeholders_are_known(catalog: dict) -> None:
    for rule in _log_rules(catalog):
        assert set(PLACEHOLDER.findall(rule["query"])) <= PLACEHOLDERS, rule["id"]


def test_per_engine_rules_expand_for_each_enabled_engine(catalog: dict) -> None:
    engines = ["gpt-image-2", "gpt-image-2.5-flare", "FLUX.2-pro"]
    for rule in _log_rules(catalog):
        if rule["perEngine"]:
            assert "{engine}" in rule["query"], rule["id"]
            expanded = [rule["query"].replace("{engine}", e) for e in engines]
            assert len(set(expanded)) == len(engines)
            assert all(f'"{e}"' in q for e, q in zip(engines, expanded, strict=True))
        else:
            assert "{engine}" not in rule["query"], rule["id"]


def test_alerts_bicep_loads_the_yaml() -> None:
    bicep = (REPO / "infra" / "modules" / "ops" / "alerts.bicep").read_text(encoding="utf-8")
    assert "loadYamlContent('../../monitoring/alert-rules.yaml')" in bicep
    assert "enabledEngineIds" in bicep and "budgetAmount" in bicep
