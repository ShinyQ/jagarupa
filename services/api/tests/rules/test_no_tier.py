"""T021 (constitution v2.0.0): no tier field, enum value, selection key or code branch in
`app/rules/`, `rules_packs/` or the 008 JSON Schemas; no em dash in packs or playbook sources."""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path
from typing import Any

import pytest
import yaml

API = Path(__file__).resolve().parents[2]
REPO = API.parents[1]
RULES_CODE = API / "app" / "rules"
PACKS = API / "rules_packs"
SCHEMAS = REPO / "contracts" / "rules"
TIER = re.compile(r"(^|[_/.-])tier($|[_/.-])", re.IGNORECASE)
EM_DASH = "\u2014"


def _walk(node: Any, path: str = ""):
    if isinstance(node, dict):
        for key, value in node.items():
            yield f"{path}.{key}", key
            yield from _walk(value, f"{path}.{key}")
    elif isinstance(node, list):
        for i, value in enumerate(node):
            yield from _walk(value, f"{path}[{i}]")
    elif isinstance(node, str):
        yield path, node


def _tier_hits(data: Any, *, values: bool) -> list[str]:
    hits = []
    for path, token in _walk(data):
        is_key = path.endswith("." + str(token))
        if (is_key or values) and isinstance(token, str) and TIER.search(token.strip()):
            if is_key or " " not in token.strip():
                hits.append(path)
    return hits


@pytest.mark.parametrize("path", sorted(SCHEMAS.rglob("*.json")), ids=lambda p: p.name)
def test_rules_schemas_have_no_tier(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    assert not _tier_hits(data, values=True), path.name


@pytest.mark.parametrize("path", sorted(PACKS.rglob("*.yaml")), ids=lambda p: p.name)
def test_packs_and_selection_have_no_tier(path):
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert not _tier_hits(data, values=True), path.name


@pytest.mark.parametrize("path", sorted(RULES_CODE.rglob("*.py")), ids=lambda p: p.name)
def test_rules_code_has_no_tier_branch(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    hits = []
    for node in ast.walk(tree):
        name = getattr(node, "id", None) or getattr(node, "arg", None)
        if isinstance(node, ast.Name | ast.arg) and name and TIER.search(name):
            hits.append(node.lineno)
        elif isinstance(node, ast.Attribute) and TIER.search(node.attr):
            hits.append(node.lineno)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            text = node.value.strip()
            if " " not in text and TIER.search(text):
                hits.append(node.lineno)
    assert not hits, f"{path.name}: {hits}"


@pytest.mark.parametrize(
    "root", [PACKS, REPO / "infra" / "data" / "playbook"], ids=lambda p: p.name
)
def test_no_em_dash_in_packs_and_playbook(root):
    offenders = [
        str(p.relative_to(REPO))
        for p in sorted(root.rglob("*"))
        if p.is_file() and EM_DASH in p.read_text(encoding="utf-8", errors="ignore")
    ]
    assert not offenders
