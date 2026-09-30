"""Quota-aware N and render plan (T026, T048 plan part, T063, research R3, R4)."""

from __future__ import annotations

import pytest

from app.campaign.config import channel_packs
from app.campaign.plan import (
    build_render_plan,
    choose_n,
    generative_channels,
    masters_for,
    skips_generation,
)


def per_draft(cost: int = 2, final: int = 8):
    return lambda n: n * cost + final


@pytest.mark.parametrize(
    ("kwargs", "expected"),
    [
        ({}, (4, "default")),
        ({"rpm": 1}, (2, "rate_budget")),  # 3 requests in 3 min fit 2 drafts + 1 final
        ({"rpm": 0}, (4, "default")),  # unknown limit
        ({"credits_available": 13}, (2, "credits")),
        ({"credits_available": 9}, (1, "credits")),
        ({"credits_available": 5}, (1, "credits")),
        ({"engine_ok": False}, (1, "engine_capability")),
        ({"n_default": 2}, (2, "default")),
        ({"n_default": 1, "rpm": 1}, (1, "default")),
        ({"draft_deadline_s": 60, "rpm": 2}, (1, "rate_budget")),
    ],
)
def test_choose_n(kwargs: dict, expected: tuple[int, str]) -> None:
    args = {
        "n_default": 4,
        "rpm": 5,
        "draft_deadline_s": 180,
        "credits_available": 100,
        "credits_for_n": per_draft(),
        "engine_ok": True,
    }
    args.update(kwargs)
    assert choose_n(**args) == expected


def test_choose_n_rate_reason_wins_when_both_short() -> None:
    assert choose_n(4, 1, 180, 9, per_draft()) == (1, "rate_budget")


def test_channel_packs_seed() -> None:
    packs = channel_packs()
    for cid in ("shopeefood_menu", "gofood_menu", "grabfood_menu"):
        assert packs[cid].generation_mode == "real_photo_only" and packs[cid].gen_request is None
    for cid in ("shopee_main", "tokopedia_main", "tiktokshop_main"):
        assert packs[cid].generation_mode == "cutout_on_white"
    assert packs["ig_story_9x16"].gen_request == (1088, 1920)
    assert packs["ig_feed_4x5"].gen_request == (1024, 1280)
    assert packs["shopee_gallery"].gen_request == (1024, 1024)
    for pack in packs.values():
        if pack.gen_request:
            assert pack.gen_request[0] % 16 == 0 and pack.gen_request[1] % 16 == 0


@pytest.mark.parametrize(
    ("channels", "master"),
    [
        (["ig_feed_4x5", "wa_status_9x16", "shopee_gallery"], "wa_status_9x16"),
        (["shopee_gallery", "ig_feed_4x5"], "ig_feed_4x5"),
        (["shopee_main", "shopee_gallery"], "shopee_gallery"),
    ],
)
def test_masters(channels: list[str], master: str) -> None:
    assert [m.channel_id for m in masters_for(channels)] == [master]


def test_render_plan_generative() -> None:
    plan = build_render_plan(["ig_feed_4x5", "ig_story_9x16", "gofood_menu"], 4, {"loopCap": 2}, 3)
    assert len(plan.targets) == 1
    target = plan.targets[0]
    assert (target.ratio, target.gen_width, target.gen_height) == ("9:16", 1088, 1920)
    assert (target.width, target.height) == (1080, 1920)
    assert plan.drafts_per_target == 4 and plan.finals_per_target == 1
    assert plan.refine_cap == 2 and plan.reference_images == 3
    assert generative_channels(["gofood_menu", "ig_feed_4x5"]) == ["ig_feed_4x5"]
    assert not skips_generation(["gofood_menu", "ig_feed_4x5"])


def test_render_plan_skips_generation() -> None:
    channels = ["shopee_main", "gofood_menu"]
    assert skips_generation(channels)
    assert masters_for(channels) == []
    plan = build_render_plan(channels, 4, {"loopCap": 2}, 3)
    assert plan.drafts_per_target == 0 and plan.finals_per_target == 0 and plan.refine_cap == 0


def test_unknown_channel_rejected() -> None:
    with pytest.raises(KeyError):
        masters_for(["myspace_banner"])
