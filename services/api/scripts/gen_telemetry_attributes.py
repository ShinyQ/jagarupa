"""Generate telemetry attribute constants from the registry (016 T010, FR-035).

Reads `contracts/telemetry/telemetry-attributes.v1.yaml` and writes
`services/api/app/telemetry/attributes_gen.py` and `services/mcp/app/telemetry_attributes_gen.py`.

    uv run python -m scripts.gen_telemetry_attributes          # write
    uv run python -m scripts.gen_telemetry_attributes --check  # exit 1 on drift (CI)
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Any

import yaml

REPO = Path(__file__).resolve().parents[3]
REGISTRY = REPO / "contracts" / "telemetry" / "telemetry-attributes.v1.yaml"
TARGETS = (
    REPO / "services" / "api" / "app" / "telemetry" / "attributes_gen.py",
    REPO / "services" / "mcp" / "app" / "telemetry_attributes_gen.py",
)


def load_registry(path: Path = REGISTRY) -> dict[str, Any]:
    return yaml.safe_load(path.read_text("utf-8"))


def constant_name(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", name).upper()


def render(registry: dict[str, Any]) -> str:
    attrs = registry["attributes"]
    constants = {constant_name(a["name"]): a["name"] for a in attrs}
    if len(constants) != len(attrs):
        raise SystemExit("telemetry registry: constant name collision")
    lines = [
        '"""Generated from contracts/telemetry/telemetry-attributes.v1.yaml by',
        "services/api/scripts/gen_telemetry_attributes.py. Do not edit by hand.",
        '"""',
        "",
        "from __future__ import annotations",
        "",
        "from typing import Final",
        "",
        f'REGISTRY_VERSION: Final = "{registry["version"]}"',
        "",
    ]
    lines += [f'{const}: Final = "{name}"' for const, name in constants.items()]
    lines += ["", "# name: (type, sensitivity)"]
    lines += ["ATTRIBUTES: Final[dict[str, tuple[str, str]]] = {"]
    lines += [f'    "{a["name"]}": ("{a["type"]}", "{a["sensitivity"]}"),' for a in attrs]
    lines += ["}", "", "# deprecated alias: canonical name"]
    lines += ["DEPRECATED: Final[dict[str, str]] = {"]
    lines += [f'    "{d["alias"]}": "{d["canonical"]}",' for d in registry["deprecated"]]
    lines += ["}", "", "FORBIDDEN_NAMES: Final[frozenset[str]] = frozenset("]
    lines += ["    {"]
    lines += [f'        "{n}",' for n in registry["forbidden"]["names"]]
    lines += ["    }", ")", "", "FORBIDDEN_FRAGMENTS: Final[tuple[str, ...]] = ("]
    lines += [f'    "{f}",' for f in registry["forbidden"]["fragments"]]
    lines += [")", ""]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 when outputs drift")
    args = parser.parse_args(argv)
    content = render(load_registry())
    drift = []
    for target in TARGETS:
        current = target.read_text("utf-8") if target.exists() else None
        if current == content:
            continue
        if args.check:
            drift.append(str(target.relative_to(REPO)))
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, "utf-8")
        print(f"wrote {target.relative_to(REPO)}")
    if drift:
        print("telemetry constants drift from the registry; run gen_telemetry_attributes:")
        for path in drift:
            print(f"  {path}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
