"""T011: the channel pack catalog (`config/channel_packs.yaml`) validates against the frozen
`channel-pack-catalog.v1` schema and passes the cross-field lint (FR-001 to FR-008)."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator

REPO = Path(__file__).resolve().parents[4]
API = REPO / "services" / "api"
SCHEMA = REPO / "contracts" / "channels" / "channel-pack-catalog.v1.schema.json"
CATALOG = API / "config" / "channel_packs.yaml"
SEED = Path(__file__).parent / "fixtures" / "channel_packs_seed_006.yaml"
TABLE = REPO / "specs" / "009-composer-and-channel-export" / "contracts" / "channel-pack-catalog.md"
REFS = API / "config" / "brand" / "channel_packs_refs.yaml"
SEED_FIELDS = (
    "labelKey",
    "ratio",
    "export",
    "genRequest",
    "safeZone",
    "textZones",
    "generationMode",
    "version",
)
MODES = {"G": "generate", "A": "cutout_on_white", "R": "real_photo_only"}


@pytest.fixture(scope="module")
def catalog() -> dict:
    return yaml.safe_load(CATALOG.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def messages() -> dict[str, dict]:
    return {
        lang: json.loads((REPO / "messages" / f"{lang}.json").read_text(encoding="utf-8"))
        for lang in ("id", "en")
    }


def _has(messages: dict, key: str) -> bool:
    node = messages
    for part in key.split("."):
        if not isinstance(node, dict) or part not in node:
            return False
        node = node[part]
    return True


def test_schema_valid_and_flat(catalog):
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    for word in ("anyOf", "oneOf", "allOf"):
        assert f'"{word}"' not in SCHEMA.read_text(encoding="utf-8")
    errors = [
        f"{e.json_path}: {e.message}" for e in Draft202012Validator(schema).iter_errors(catalog)
    ]
    assert not errors, errors[:5]


def test_seed_values_unchanged(catalog):
    seed = yaml.safe_load(SEED.read_text(encoding="utf-8"))["channels"]
    packs = {p["channelId"]: p for p in catalog["packs"]}
    for channel_id, values in seed.items():
        assert channel_id in packs, channel_id
        for field in SEED_FIELDS:
            assert packs[channel_id][field] == values[field], (channel_id, field)


def test_cross_field_rules(catalog):
    ids = [p["channelId"] for p in catalog["packs"]]
    assert len(ids) == len(set(ids)) == 33
    grouped = [c for g in catalog["groups"] for c in g["channelIds"]]
    assert sorted(grouped) == sorted(ids)
    groups = {g["groupId"] for g in catalog["groups"]}
    for pack in catalog["packs"]:
        cid = pack["channelId"]
        assert re.match(r"^[a-z][a-z0-9_]{2,40}$", cid)
        assert pack["group"] in groups
        assert pack["export"] == [pack["width"], pack["height"]]
        gen = pack["genRequest"]
        if gen is not None:
            assert gen[0] % 16 == 0 and gen[1] % 16 == 0, cid
            assert 655_360 <= gen[0] * gen[1] <= 8_294_400, cid
        rule = pack["aiGenerationAllowed"]
        if rule == "none":
            assert pack["generationMode"] == "real_photo_only", cid
        if rule == "packshot_only":
            assert pack["generationMode"] == "cutout_on_white", cid
        if pack["generationMode"] == "generate":
            assert gen is not None, cid
        else:
            assert gen is None, cid
        if not pack["overlaysAllowed"]:
            assert pack["textMaxAreaPct"] == 0, cid
        zone = pack["safeZone"]
        assert zone["left"] + zone["right"] < pack["width"], cid
        assert zone["top"] + zone["bottom"] < pack["height"], cid
        for banned in ("tiers", "allowedExceptions", "tier"):
            assert banned not in pack
    checks = [c["ruleId"] for c in catalog["checks"]]
    assert checks == [f"CH-{n:03d}" for n in range(1, 28)]
    assert [i["id"] for i in catalog["openItems"]] == list(range(1, 13))


def test_brand_group_refs_resolve(catalog):
    groups = {g["groupId"]: g["version"] for g in catalog["groups"]}
    refs = yaml.safe_load(REFS.read_text(encoding="utf-8"))["channels"]
    for ref in refs.values():
        assert ref["packId"] in groups and ref["version"] <= groups[ref["packId"]]


def test_i18n_keys_present(catalog, messages):
    keys = []
    for pack in catalog["packs"]:
        keys += [pack["labelKey"], f"channels.label.{pack['channelId']}"]
        if pack.get("uploadGuideKey"):
            keys.append(pack["uploadGuideKey"])
    for check in catalog["checks"]:
        keys += [check["sellerKey"], check["consoleKey"], check["fixKey"]]
    for lang, tree in messages.items():
        missing = [k for k in keys if not _has(tree, k)]
        assert not missing, (lang, missing[:10])


def _table_rows() -> dict[str, list[str]]:
    rows = {}
    for line in TABLE.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 17 and re.match(r"^[a-z][a-z0-9_]+$", cells[0]):
            rows[cells[0]] = cells
    return rows


def test_rows_equal_authoring_table(catalog):
    rows = _table_rows()
    packs = {p["channelId"]: p for p in catalog["packs"]}
    assert set(rows) == set(packs)
    for cid, cells in rows.items():
        pack = packs[cid]
        assert cells[2] == pack["specRef"], cid
        assert cells[3] == f"{pack['width']}x{pack['height']}", cid
        assert cells[4] == pack["ratio"], cid
        gen = pack["genRequest"]
        assert cells[5] == ("null" if gen is None else f"{gen[0]}x{gen[1]}"), cid
        assert MODES[cells[6]] == pack["generationMode"], cid
        assert (cells[8] == "yes") == pack["overlaysAllowed"], cid
        assert float(cells[9]) == pack["textMaxAreaPct"], cid
        zone = pack["safeZone"]
        assert cells[10] == f"{zone['top']},{zone['bottom']},{zone['left']},{zone['right']}", cid
        assert cells[11] == ("null" if pack["maxFileKb"] is None else str(pack["maxFileKb"])), cid
        assert cells[14] == pack["backgroundRule"], cid
        assert cells[15] == pack["confidence"], cid
        assert (cells[16] == "yes") == pack["verified"], cid
