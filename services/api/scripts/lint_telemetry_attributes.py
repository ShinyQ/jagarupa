"""Telemetry attribute lint (016 T012, FR-041).

Scans api, mcp and web sources for attribute keys in the `jagarupa.`, `image.` and `gen_ai.`
namespaces and fails on names missing from the registry, deprecated aliases, tier attributes and
names with forbidden fragments (`text`, `prompt`, `url`, ...).

Python sources are parsed: dict keys, `set_attribute("...")` first arguments, subscript keys and
`jagarupa__x` / `image__x` / `gen_ai__x` keyword arguments count as attribute keys. Tracer, meter
and span names, logger messages and event types are not attribute keys and are ignored. Web
sources (`.ts`, `.tsx`, `.js`, `.mjs`) are matched on object keys and `setAttribute("...")`.

    uv run python -m scripts.lint_telemetry_attributes            # default roots
    uv run python -m scripts.lint_telemetry_attributes path ...   # given roots or files
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

REPO = Path(__file__).resolve().parents[3]
REGISTRY = REPO / "contracts" / "telemetry" / "telemetry-attributes.v1.yaml"
# Run event types (`image.generated`, ...) share the `image.` namespace but are not attributes.
EVENT_SCHEMA = REPO / "contracts" / "events" / "run-event.v1.schema.json"
DEFAULT_ROOTS = (
    "services/api/app",
    "services/api/scripts",
    "services/api/evals",
    "services/mcp/app",
    "app",
    "lib",
    "components",
    "instrumentation.ts",
)
SKIP_DIRS = {
    "node_modules",
    ".next",
    ".venv",
    "__pycache__",
    "tests",
    "fixtures",
    "__fixtures__",
    "generated",
}
SKIP_FILES = {"attributes_gen.py", "telemetry_attributes_gen.py", "attributes.ts"}
PY_SUFFIXES = {".py"}
WEB_SUFFIXES = {".ts", ".tsx", ".js", ".mjs"}

NAME = re.compile(r"^(jagarupa|image|gen_ai)\.[a-z0-9_.]*[a-z0-9_]$")
KWARG = re.compile(r"^(jagarupa|image|gen_ai)__[a-z0-9_]+$")
_WEB_NAME = r"((?:jagarupa|image|gen_ai)\.[a-z0-9_.]*[a-z0-9_])"
WEB_KEY = re.compile(r"[\"']" + _WEB_NAME + r"[\"']\s*:")
WEB_SET = re.compile(r"setAttribute\(\s*[\"'`]" + _WEB_NAME + r"[\"'`]")


def event_types(path: Path = EVENT_SCHEMA) -> frozenset[str]:
    if not path.is_file():
        return frozenset()
    found: set[str] = set()

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)
        elif isinstance(node, str) and NAME.match(node):
            found.add(node)

    walk(json.loads(path.read_text("utf-8")))
    return frozenset(found)


@dataclass(frozen=True)
class Registry:
    names: frozenset[str]
    deprecated: dict[str, str]
    forbidden_names: frozenset[str]
    fragments: tuple[str, ...]
    ignored: frozenset[str] = frozenset()

    @classmethod
    def load(cls, path: Path = REGISTRY, events: Path = EVENT_SCHEMA) -> Registry:
        data: dict[str, Any] = yaml.safe_load(path.read_text("utf-8"))
        return cls(
            names=frozenset(a["name"] for a in data["attributes"]),
            deprecated={d["alias"]: d["canonical"] for d in data["deprecated"]},
            forbidden_names=frozenset(data["forbidden"]["names"]),
            fragments=tuple(data["forbidden"]["fragments"]),
            ignored=event_types(events),
        )

    def problem(self, name: str) -> str | None:
        if name in self.ignored:
            return None
        if name in self.forbidden_names or "tier" in name.split("."):
            return f"forbidden attribute '{name}'"
        if name in self.deprecated:
            return f"deprecated alias '{name}', use '{self.deprecated[name]}'"
        if name in self.names:
            return None
        segments = set(re.split(r"[._]", name))
        hits = sorted(f for f in self.fragments if f in segments or ("_" in f and f in name))
        if hits:
            return f"attribute '{name}' has forbidden fragment {', '.join(hits)}"
        return f"unknown attribute '{name}' (not in the telemetry registry)"


@dataclass(frozen=True)
class Finding:
    path: Path
    line: int
    message: str

    def __str__(self) -> str:
        try:
            shown = self.path.resolve().relative_to(REPO)
        except ValueError:
            shown = self.path
        return f"{shown}:{self.line}: {self.message}"


def _python_keys(tree: ast.AST) -> Iterator[tuple[int, str]]:
    def literal(node: ast.AST | None) -> str | None:
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return node.value if NAME.match(node.value) else None
        return None

    for node in ast.walk(tree):
        if isinstance(node, ast.Dict):
            for key in node.keys:
                name = literal(key)
                if name:
                    yield key.lineno, name  # type: ignore[union-attr]
        elif isinstance(node, ast.Subscript):
            name = literal(node.slice)
            if name:
                yield node.lineno, name
        elif isinstance(node, ast.Call):
            func = node.func
            called = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
            if called == "set_attribute" and node.args:
                name = literal(node.args[0])
                if name:
                    yield node.lineno, name
            for kw in node.keywords:
                if kw.arg and KWARG.match(kw.arg):
                    yield kw.value.lineno, kw.arg.replace("__", ".")


def _web_keys(source: str) -> Iterator[tuple[int, str]]:
    for number, line in enumerate(source.splitlines(), start=1):
        for pattern in (WEB_KEY, WEB_SET):
            for match in pattern.finditer(line):
                yield number, match.group(1)


def iter_files(roots: Iterable[Path]) -> Iterator[Path]:
    for root in roots:
        if root.is_file():
            yield root
            continue
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*")):
            if not path.is_file() or path.name in SKIP_FILES or path.name.endswith(".d.ts"):
                continue
            if any(part in SKIP_DIRS for part in path.relative_to(root).parts[:-1]):
                continue
            if path.suffix in PY_SUFFIXES or path.suffix in WEB_SUFFIXES:
                yield path


def lint_file(path: Path, registry: Registry) -> list[Finding]:
    source = path.read_text("utf-8", errors="replace")
    if path.suffix in PY_SUFFIXES:
        try:
            keys = list(_python_keys(ast.parse(source, filename=str(path))))
        except SyntaxError as exc:
            return [Finding(path, exc.lineno or 0, f"cannot parse: {exc.msg}")]
    else:
        keys = list(_web_keys(source))
    return [
        Finding(path, line, problem)
        for line, name in keys
        if (problem := registry.problem(name)) is not None
    ]


def lint(roots: Iterable[Path], registry: Registry | None = None) -> list[Finding]:
    registry = registry or Registry.load()
    findings: list[Finding] = []
    for path in iter_files(roots):
        findings.extend(lint_file(path, registry))
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roots", nargs="*", help="files or directories (default: api, mcp, web)")
    parser.add_argument("--registry", type=Path, default=REGISTRY)
    args = parser.parse_args(argv)
    roots = [Path(r) for r in args.roots] or [REPO / r for r in DEFAULT_ROOTS]
    findings = lint(roots, Registry.load(args.registry))
    for finding in findings:
        print(finding)
    if findings:
        print(f"telemetry lint: {len(findings)} problem(s)")
        return 1
    print("telemetry lint: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
