"""T030: every rule id listed in `contracts/pack-catalog.md` (UMKM rules) exists in exactly one
pack with the listed pack, severity, check type and evaluator."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from app.rules.store import local_pack_bodies

CATALOG = (
    Path(__file__).resolve().parents[4]
    / "specs"
    / "008-rules-packs-compliance"
    / "contracts"
    / "pack-catalog.md"
)
ROW = re.compile(r"^\| ([A-Z][A-Z0-9]{1,9}(?:-[A-Z0-9]{1,10}){1,3}) \|")


def catalog_rows() -> list[dict[str, str]]:
    text = CATALOG.read_text(encoding="utf-8")
    section = text.split("## UMKM rules", 1)[1].split("\n## ", 1)[0]
    rows = []
    for line in section.splitlines():
        if not ROW.match(line):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        rows.append(
            {
                "ruleId": cells[0],
                "packId": cells[1],
                "severity": cells[2],
                "checkType": cells[3],
                "evaluator": cells[4].split()[0].strip("`"),
                "mentioned": " ".join(re.findall(r"[a-z_]+", cells[4])),
            }
        )
    return rows


ROWS = catalog_rows()
def _latest(bodies):
    """Latest version per pack: older versions stay as published history (016 tighten-only)."""
    best = {}
    for body in bodies:
        current = best.get(body["packId"])
        if current is None or body["version"] > current["version"]:
            best[body["packId"]] = body
    return list(best.values())


BODIES = _latest(local_pack_bodies())


def test_catalog_lists_every_umkm_rule():
    assert len(ROWS) == 30


@pytest.mark.parametrize("row", ROWS, ids=lambda r: r["ruleId"])
def test_rule_matches_catalog(row):
    owners = [
        (body["packId"], rule)
        for body in BODIES
        for rule in body["rules"]
        if rule["id"] == row["ruleId"]
    ]
    assert len(owners) == 1, [p for p, _ in owners]
    pack_id, rule = owners[0]
    assert pack_id == row["packId"]
    assert rule["severity"] == row["severity"]
    assert rule["checkType"] == row["checkType"]
    # "vision (...) + lexicon `x` secondary" rows are encoded as a lexicon rule with a vision
    # secondary evaluator (the pack schema allows only llm_text and vision as secondaries).
    assert row["evaluator"] in (rule["evaluator"], rule.get("secondaryEvaluator"))
    assert rule["evaluator"] in row["mentioned"].split()
