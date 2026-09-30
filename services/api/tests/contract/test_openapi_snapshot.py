"""FR-055: the live OpenAPI description must equal the committed snapshot."""

from __future__ import annotations

import difflib

from scripts.export_openapi import SNAPSHOT, build_spec, render

REMOVED_TEMPLATE_WORDS = (
    "chat",
    "thread",
    "agent",
    "analytics",
    "models",
    "users",
    "logs",
    "items",
    "hello",
    "playground",
)


def test_openapi_matches_committed_snapshot():
    assert SNAPSHOT.exists(), (
        "run `uv run python -m scripts.export_openapi` and commit the snapshot"
    )
    live = render(build_spec())
    committed = SNAPSHOT.read_text(encoding="utf-8")
    if live != committed:
        diff = "".join(
            difflib.unified_diff(
                committed.splitlines(keepends=True),
                live.splitlines(keepends=True),
                fromfile="contracts/openapi/api.snapshot.json (committed)",
                tofile="live FastAPI openapi()",
                n=2,
            )
        )
        raise AssertionError(
            "OpenAPI drifted from the snapshot. If intended, run "
            "`uv run python -m scripts.export_openapi` and commit.\n" + diff
        )


def test_no_removed_template_operations():
    paths = build_spec()["paths"]
    for path in paths:
        # 014 plan items (`/planner/plans/{planId}/items/...`) are nested sub-resources, not the
        # removed template `items` surface.
        checked = path.replace("/items/{itemId}/", "/")
        assert not any(word in checked for word in REMOVED_TEMPLATE_WORDS), path
