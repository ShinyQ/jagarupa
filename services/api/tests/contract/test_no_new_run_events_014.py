"""T012 (014): the planner adds no run event types (FR-030)."""

from __future__ import annotations

import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
EVENT_SCHEMA = REPO / "contracts" / "events" / "run-event.v1.schema.json"


def test_no_planner_event_types():
    schema = json.loads(EVENT_SCHEMA.read_text(encoding="utf-8"))
    types = schema["properties"]["type"]["enum"]
    assert types
    assert [t for t in types if t.startswith(("plan", "planner"))] == []
