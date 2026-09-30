"""Workbook lint (feature 013, contracts/workbook.md): `infra/monitoring/wb-jr.workbook.json`.

JSON parses; only the parameters TimeRange, Tenant and Engine exist and are referenced; queries read
`customDimensions` keys only under `jagarupa.*`, `image.*` and `gen_ai.*`; no tile touches prompt,
brief or URL fields; no tier parameter or attribute; the rows of doc 08 section 5 are present.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[4]
WORKBOOK = REPO / "infra" / "monitoring" / "wb-jr.workbook.json"
MODULE = REPO / "infra" / "modules" / "ops" / "workbook.bicep"

PARAMETERS = {"TimeRange", "Tenant", "Engine"}
ALLOWED_PREFIXES = ("jagarupa.", "image.", "gen_ai.")
# 008 metric attributes of `jr_rules_findings_total` (ids and severities only, no text).
ALLOWED_METRIC_KEYS = {"ruleId", "severity"}
# Bicep replaces these before deployment (infra/modules/ops/workbook.bicep).
TOKENS = {
    "__APPI_ID__",
    "__CONTAINER_APP_IDS__",
    "__COSMOS_ID__",
    "__SEARCH_ID__",
    "__FOUNDRY_ID__",
}
FORBIDDEN_WORDS = {"prompt", "brief", "url", "uri", "data", "sas"}
FORBIDDEN_KEY_PARTS = ("prompt", "brief", "url", "uri", "sas", "caption", "text", "phone", "email")

PARAM_REF = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)(?::[A-Za-z0-9_-]+)?\}")
CD_BRACKET = re.compile(r"customDimensions\s*\[\s*[\"']([^\"']+)[\"']\s*\]")
CD_DOT = re.compile(r"customDimensions\s*\.")
STRING_LITERAL = re.compile(r"\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*'")


def _workbook() -> dict:
    return json.loads(WORKBOOK.read_text())


def _walk(node, out: list[dict]) -> list[dict]:
    if isinstance(node, dict):
        out.append(node)
        for value in node.values():
            _walk(value, out)
    elif isinstance(node, list):
        for value in node:
            _walk(value, out)
    return out


def _queries() -> list[tuple[str, str]]:
    found = []
    for node in _walk(_workbook(), []):
        if isinstance(node.get("query"), str):
            found.append((node.get("name") or node.get("title") or "?", node["query"]))
    return found


def _tiles() -> list[dict]:
    return [
        item
        for item in _walk(_workbook()["items"], [])
        if item.get("type") in (3, 10) and "content" in item
    ]


def test_json_parses_and_is_a_notebook():
    wb = _workbook()
    assert wb["version"] == "Notebook/1.0"
    assert wb["fallbackResourceIds"] == ["__APPI_ID__"]


def test_only_the_three_parameters_exist():
    names = [
        p["name"]
        for node in _walk(_workbook(), [])
        if node.get("type") == 9 and "content" in node
        for p in node["content"]["parameters"]
    ]
    assert sorted(names) == sorted(PARAMETERS)


def test_queries_reference_only_the_three_parameters():
    queries = _queries()
    assert len(queries) >= 15
    used: set[str] = set()
    for name, query in queries:
        refs = set(PARAM_REF.findall(query))
        assert refs <= PARAMETERS, f"{name}: unknown parameter {refs - PARAMETERS}"
        used |= refs
    assert used == PARAMETERS
    for node in _walk(_workbook(), []):
        ctx = node.get("timeContextFromParameter")
        assert ctx in (None, "TimeRange")


def test_every_log_tile_is_bound_to_the_time_range():
    for item in _tiles():
        content = item["content"]
        if item["type"] == 3:
            assert "{TimeRange}" in content["query"], item["name"]
            assert content["resourceType"] == "microsoft.insights/components", item["name"]
        assert content.get("timeContextFromParameter") == "TimeRange", item["name"]


@pytest.mark.parametrize("name,query", _queries())
def test_custom_dimensions_are_namespaced(name, query):
    assert not CD_DOT.search(query), f'{name}: use customDimensions["key"]'
    for key in CD_BRACKET.findall(query):
        assert key.startswith(ALLOWED_PREFIXES) or key in ALLOWED_METRIC_KEYS, (
            f"{name}: customDimensions key {key!r}"
        )
        assert not any(part in key.lower() for part in FORBIDDEN_KEY_PARTS), (
            f"{name}: content key {key!r}"
        )


@pytest.mark.parametrize("name,query", _queries())
def test_no_prompt_brief_or_url_fields(name, query):
    code = STRING_LITERAL.sub(" ", query)
    words = {w.lower() for w in re.findall(r"[A-Za-z_][A-Za-z0-9_]*", code)}
    assert not words & FORBIDDEN_WORDS, f"{name}: {sorted(words & FORBIDDEN_WORDS)}"


def test_no_tier_anywhere():
    assert "tier" not in WORKBOOK.read_text().lower()


def test_tenant_and_run_attributes_are_coalesced():
    text = "\n".join(q for _, q in _queries())
    for base in ("tenant", "run"):
        for variant in (f"jagarupa.{base}_id", f"jagarupa.{base}", f"jagarupa.{base}.id"):
            assert f'customDimensions["{variant}"]' in text, variant


def test_rows_one_to_five_are_present():
    names = {item.get("name") for item in _walk(_workbook()["items"], [])}
    for row in ("row1", "row2", "row3", "row4", "row5"):
        assert row in names
    metrics = [i for i in _tiles() if i["type"] == 10]
    namespaces = {m["namespace"] for i in metrics for m in i["content"]["metrics"]}
    assert namespaces == {
        "microsoft.app/containerapps",
        "microsoft.documentdb/databaseaccounts",
        "microsoft.search/searchservices",
        "microsoft.cognitiveservices/accounts",
    }
    top = next(i for i in _tiles() if i["name"] == "r5-top-runs")
    assert "operation_Id" in top["content"]["query"]


def test_placeholders_match_the_bicep_module():
    found = set(re.findall(r"__[A-Z_]+__", WORKBOOK.read_text()))
    assert found == TOKENS
    module = MODULE.read_text()
    for token in TOKENS:
        assert token in module, token
