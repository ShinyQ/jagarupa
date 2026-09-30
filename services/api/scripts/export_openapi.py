"""Write the OpenAPI snapshot `contracts/openapi/api.snapshot.json` (FR-055, research R15).

Runs without Azure: the app is imported without starting its lifespan.
Usage: `uv run python -m scripts.export_openapi` (from services/api).
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SNAPSHOT = REPO_ROOT / "contracts" / "openapi" / "api.snapshot.json"


def build_spec() -> dict:
    os.environ.setdefault("JR_EXPORT_OPENAPI", "1")
    from main import create_app

    return create_app().openapi()


def render(spec: dict) -> str:
    return json.dumps(spec, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def main() -> int:
    SNAPSHOT.parent.mkdir(parents=True, exist_ok=True)
    SNAPSHOT.write_text(render(build_spec()), encoding="utf-8")
    print(f"Wrote {SNAPSHOT.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
