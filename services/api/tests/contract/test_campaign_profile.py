"""T003, T011 (006): the single campaign profile and brief catalog load, match the spec
Assumptions and the brief contract, and the rubric may only lower the loop cap."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from app.campaign.models import CampaignBrief
from app.campaign.profile import (
    CampaignProfile,
    load_brief_catalog,
    load_profile_config,
    resolve_profile,
)

REPO = Path(__file__).resolve().parents[4]
BRIEF_SCHEMA = json.loads(
    (REPO / "contracts" / "campaign" / "campaign-brief.v1.schema.json").read_text(encoding="utf-8")
)


def test_seeded_profile_matches_spec_assumptions():
    profile = resolve_profile(None)
    assert isinstance(profile, CampaignProfile)
    assert profile.loop_cap == 2
    assert profile.n_default == 4
    assert (profile.draft_quality, profile.final_quality) == ("low", "medium")
    assert profile.product_required is True
    assert profile.max_products == 1
    assert profile.languages == ("id", "en")
    assert profile.copy_limits == {"captionWords": 60, "exclamations": 1, "hashtagsMax": 5}
    assert (profile.pick_timeout_s, profile.active_deadline_s, profile.draft_deadline_s) == (
        600,
        600,
        180,
    )
    assert profile.profile_version >= 1


def test_brief_fields_match_contract():
    profile = resolve_profile(None)
    known = set(CampaignBrief.model_fields)
    assert set(profile.brief_fields_visible) <= known
    assert set(profile.brief_fields_required) <= set(profile.brief_fields_visible)
    schema_required = set(BRIEF_SCHEMA["required"]) - {"schemaVersion"}
    assert schema_required <= set(profile.brief_fields_required)


@pytest.mark.parametrize(
    ("rubric", "expected"),
    [
        (None, 2),
        ({}, 2),
        ({"refine": {"max_loops": 1}}, 1),
        ({"refine": {"max_loops": 2}}, 2),
        ({"refine": {"max_loops": 5}}, 2),
        ({"refine": {"max_loops": 0}}, 1),
        ({"refine": {"max_loops": "3"}}, 2),
    ],
)
def test_rubric_only_lowers_loop_cap(rubric, expected):
    assert resolve_profile(rubric).loop_cap == expected


def test_config_loop_cap_never_above_two():
    config = copy.deepcopy(load_profile_config())
    config["loopCap"] = 3
    with pytest.raises(ValueError):
        resolve_profile(None, config)
    config["loopCap"] = 1
    assert resolve_profile({"refine": {"max_loops": 2}}, config).loop_cap == 1


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("finalQuality", "high"),
        ("draftQuality", "high"),
        ("nDefault", 5),
        ("languages", ["fr"]),
        ("copyLimits", {"captionWords": 60}),
        ("briefFields", {"visible": ["goal", "vibe"], "required": ["goal"]}),
        ("briefFields", {"visible": ["goal"], "required": ["goal", "channels"]}),
    ],
)
def test_invalid_config_rejected(key, value):
    config = copy.deepcopy(load_profile_config())
    config[key] = value
    with pytest.raises(ValueError):
        resolve_profile(None, config)


def test_snapshot_is_camel_case():
    snap = resolve_profile({"refine": {"max_loops": 1}}).snapshot(n_chosen=3, n_reason="credits")
    assert snap["loopCap"] == 1
    assert snap["nChosen"] == 3 and snap["nReason"] == "credits"
    assert set(snap) == {
        "loopCap",
        "nDefault",
        "nChosen",
        "nReason",
        "draftQuality",
        "finalQuality",
        "productRequired",
        "maxProducts",
        "languages",
        "copyLimits",
        "pickTimeoutS",
        "activeDeadlineS",
        "draftDeadlineS",
        "profileVersion",
    }
    json.dumps(snap)


def test_brief_catalog_matches_contract_enums():
    catalog = load_brief_catalog()
    props = BRIEF_SCHEMA["properties"]
    assert [g["id"] for g in catalog["goals"]] == props["goal"]["enum"]
    assert [o["id"] for o in catalog["occasions"]] == props["occasion"]["enum"]
    assert [p["id"] for p in catalog["promoTypes"]] == props["promo"]["properties"]["type"]["enum"]
    for group, prefix in (
        ("goals", "studio.goals."),
        ("occasions", "studio.occasions."),
        ("promoTypes", "studio.promoTypes."),
    ):
        for item in catalog[group]:
            assert item["labelKey"] == prefix + item["id"]
    promo_fields = set(props["promo"]["properties"])
    for promo in catalog["promoTypes"]:
        assert set(promo["fields"]) <= promo_fields
    for occasion in catalog["occasions"]:
        window = occasion.get("window")
        if window is None:
            assert occasion["id"] == "none" or occasion.get("plannerOnly") is True
            continue
        assert window["kind"] in {"monthly", "annual", "dated"}
        if window["kind"] == "dated":
            for r in window["ranges"]:
                assert r["start"] <= r["end"]
    limits = catalog["fieldLimits"]
    assert limits["keyMessage"]["maxLength"] == props["keyMessage"]["maxLength"]
    assert limits["facts"]["maxItems"] == props["facts"]["maxItems"]
    assert limits["claims"]["maxItems"] == props["claims"]["maxItems"]
    assert limits["channels"]["maxItems"] == props["channels"]["maxItems"]
