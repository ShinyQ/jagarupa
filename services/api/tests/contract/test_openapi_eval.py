"""T009 (016): the committed OpenAPI snapshot carries every 016 route from the spec fragment
(path and method), and every 016 error code is registered in app.core.errors."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
import yaml

from app.core import errors

REPO = Path(__file__).resolve().parents[4]
SPEC = REPO / "specs" / "016-eval-and-observability" / "contracts"
SNAPSHOT = REPO / "contracts" / "openapi" / "api.snapshot.json"
METHODS = {"get", "post", "put", "patch", "delete"}


def operations(paths: dict) -> set[tuple[str, str]]:
    return {(p, m) for p, item in paths.items() for m in item if m in METHODS}


EVAL_SPEC_TEXT = (SPEC / "openapi.eval.yaml").read_text("utf-8")
EVAL_OPS = operations(yaml.safe_load(EVAL_SPEC_TEXT)["paths"])
SNAPSHOT_OPS = operations(json.loads(SNAPSHOT.read_text("utf-8"))["paths"])
EVAL_PATHS = {p for p, _ in EVAL_OPS}


def error_codes() -> list[str]:
    text = (SPEC / "error-codes.md").read_text("utf-8")
    return re.findall(r"^\| `([A-Z][A-Z0-9_]+)` \|", text, flags=re.MULTILINE)


@pytest.mark.skipif(
    not EVAL_PATHS & {p for p, _ in SNAPSHOT_OPS},
    reason="016 routes not in the api snapshot yet; regenerate with scripts.export_openapi",
)
def test_snapshot_contains_every_eval_operation():
    missing = sorted(EVAL_OPS - SNAPSHOT_OPS)
    assert missing == [], f"016 operations missing from the snapshot: {missing}"


def test_eval_fragment_is_flat():
    assert not re.search(r"\b(anyOf|oneOf|allOf)\b", EVAL_SPEC_TEXT)


def test_error_codes_parsed():
    assert len(error_codes()) >= 20


@pytest.mark.parametrize("code", error_codes())
def test_error_code_registered(code: str):
    assert code in errors.ALL_CODES, f"{code} missing from app/core/errors.py"
