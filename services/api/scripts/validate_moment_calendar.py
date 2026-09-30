"""Validate the moment calendar (feature 014, T013, research R1).

Checks `config/moment_calendar.yaml` (or the given path) against moment-calendar.v1 plus the rule
checks (fixed month and day, monthly window days, unique configured years, regional provinces,
unique ids, occasion in the CampaignBrief enum). Runs without Azure.
Usage: `uv run python -m scripts.validate_moment_calendar [path]` (from services/api).
"""

from __future__ import annotations

import sys
from pathlib import Path

import yaml

from app.planner.calendar import CALENDAR_PATH, validate_calendar_data


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    path = Path(args[0]) if args else CALENDAR_PATH
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        print(f"error {path}: {exc}", file=sys.stderr)
        return 1
    errors = validate_calendar_data(data)
    if errors:
        for error in errors:
            print(f"error {error}", file=sys.stderr)
        return 1
    print(f"ok {data['version']} ({len(data['moments'])} moments)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
