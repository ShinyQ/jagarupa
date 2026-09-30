"""T023 (constitution v2.0.0, III): no `tier` identifier anywhere in the Guardian slice or its
configuration; escalation is fixed to borderline."""

from __future__ import annotations

import re
from pathlib import Path

API = Path(__file__).resolve().parents[2]
PATTERN = re.compile(r"\btier\b|_tier\b|\btier_", re.IGNORECASE)


def test_no_tier_identifier_in_guardian():
    files = [*(API / "app" / "guardian").rglob("*.py")]
    files += [
        API / "config" / name
        for name in (
            "slop_detector.yaml",
            "guardian_calibration.yaml",
            "guardian_gates.yaml",
            "guardian_messages.yaml",
            "guardian_criteria.yaml",
            "guardian_text.yaml",
        )
    ]
    offenders = [
        f"{p.name}:{i}"
        for p in files
        for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1)
        if PATTERN.search(line)
    ]
    assert not offenders, offenders
