"""Revision reasons (T033, FR-014, FR-015, research R7): chip catalog from
`config/revision_reasons.yaml`, decision validation and the Studio prefill."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from app.core.errors import JrError

CONFIG = Path(__file__).resolve().parents[2] / "config" / "revision_reasons.yaml"
NOTE_MAX = 200


@dataclass(frozen=True)
class Chip:
    id: str
    label_key: str
    maps006: str | None
    requires_note: bool


@lru_cache
def chips() -> dict[str, Chip]:
    with CONFIG.open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    return {
        c["id"]: Chip(
            id=c["id"],
            label_key=c["labelKey"],
            maps006=c.get("maps006"),
            requires_note=bool(c.get("requiresNote", False)),
        )
        for c in data.get("chips") or []
    }


def validate(reason_chips: list[str] | None, note: str | None) -> tuple[list[str], str | None]:
    """At least one known chip; `requiresNote` chips need a note; note up to 200 characters."""
    catalog = chips()
    picked = list(dict.fromkeys(reason_chips or []))
    text = (note or "").strip() or None
    bad = (
        not picked
        or any(c not in catalog for c in picked)
        or (text is not None and len(text) > NOTE_MAX)
        or (any(catalog[c].requires_note for c in picked if c in catalog) and not text)
    )
    if bad:
        raise JrError(
            "APPROVAL_COMMENT_REQUIRED",
            details={"action": "seller_revise", "min": 1, "max": NOTE_MAX},
        )
    return picked, text


def mapped_006(reason_chips: list[str]) -> list[str]:
    catalog = chips()
    return [catalog[c].maps006 for c in reason_chips if c in catalog and catalog[c].maps006]


def prefill(run_input: dict[str, Any], approval_id: str, decision: dict[str, Any] | None) -> dict:
    brief = {k: v for k, v in (run_input or {}).items() if k != "kind"}
    brief["revisionOf"] = approval_id
    feedback: dict[str, Any] = {"chips": list((decision or {}).get("reasonChips") or [])[:10]}
    if (decision or {}).get("note"):
        feedback["note"] = decision["note"]
    return {"brief": brief, "feedback": feedback}
