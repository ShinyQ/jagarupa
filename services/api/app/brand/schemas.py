"""Frozen brand JSON schemas (contracts/brand) and validators.

The api validates profiles, rubrics, Resolved Brand objects and model outputs against the same
schemas the contract tests use. The repo-level `contracts/brand` copy is preferred; the vendored
copy in `app/brand/contracts/` is used inside the container (a contract test keeps them equal).
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

from app.core.config import SERVICE_ROOT

CONTRACT_DIR = SERVICE_ROOT.parents[1] / "contracts" / "brand"
VENDORED_DIR = Path(__file__).with_name("contracts")

NAMES = (
    "brand-kit-version.v1",
    "rubric.v1",
    "resolved-brand.v1",
    "photo-analysis.v1",
    "kit-synthesis.v1",
)


class SchemaError(ValueError):
    def __init__(self, name: str, errors: list[str]) -> None:
        super().__init__(f"{name}: {'; '.join(errors[:5])}")
        self.name = name
        self.errors = errors


@lru_cache
def load(name: str) -> dict[str, Any]:
    file = f"{name}.schema.json"
    path = CONTRACT_DIR / file
    if not path.is_file():
        path = VENDORED_DIR / file
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache
def validator(name: str) -> Draft202012Validator:
    return Draft202012Validator(load(name), format_checker=FormatChecker())


@lru_cache
def profile_validator() -> Draft202012Validator:
    kit = load("brand-kit-version.v1")
    schema = {"$schema": kit["$schema"], "$defs": kit["$defs"], "$ref": "#/$defs/profile"}
    return Draft202012Validator(schema, format_checker=FormatChecker())


def errors(name: str, data: Any) -> list[str]:
    v = profile_validator() if name == "profile" else validator(name)
    return [
        f"{'/'.join(str(p) for p in e.absolute_path) or '<root>'}: {e.message}"
        for e in v.iter_errors(data)
    ]


def check(name: str, data: Any) -> None:
    found = errors(name, data)
    if found:
        raise SchemaError(name, found)


_STRICT_KEYWORDS = {"type", "properties", "required", "additionalProperties", "enum", "items"}


def _strict(node: Any) -> Any:
    if isinstance(node, dict):
        out: dict[str, Any] = {}
        for key, value in node.items():
            if key == "properties":
                out[key] = {n: _strict(sub) for n, sub in value.items()}
            elif key in _STRICT_KEYWORDS:
                out[key] = _strict(value)
        return out
    if isinstance(node, list):
        return [_strict(item) for item in node]
    return node


@lru_cache
def response_format(name: str) -> dict[str, Any]:
    """Structured-output subset of a model output schema (limits are enforced in code)."""
    return {
        "type": "json_schema",
        "json_schema": {
            "name": name.replace("-", "_").replace(".", "_"),
            "strict": True,
            "schema": _strict(load(name)),
        },
    }
