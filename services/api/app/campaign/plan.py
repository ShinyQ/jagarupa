"""Render plan, masters and quota-aware N (FR-030, FR-037, FR-038, research R3, R4).

The plan is the 005 `RenderPlan` that `ImageService.estimate` prices and the image executor follows.
One generation master per run: 9:16 when any story channel is selected, else 4:5, else 1:1; the
Composer (009) derives the other ratios by crop. Non-generative channels (`real_photo_only`,
`cutout_on_white`) never reach the image engine.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import Any

from app.campaign.config import ChannelPack, channel_packs
from app.images.capabilities import PlanNeeds, RenderPlan, RenderTarget

MASTER_RATIO_ORDER: tuple[str, ...] = ("9:16", "4:5", "1:1")
N_STEPS: tuple[int, ...] = (4, 2, 1)
NReason = str  # default | rate_budget | credits | engine_capability


def _packs(channels: list[str]) -> list[ChannelPack]:
    packs = channel_packs()
    unknown = [c for c in channels if c not in packs]
    if unknown:
        raise KeyError(f"unknown channel ids: {', '.join(unknown)}")
    return [packs[c] for c in dict.fromkeys(channels)]


def generative_channels(channels: list[str]) -> list[str]:
    """Selected channel ids whose pack mode is `generate`, in selection order."""
    return [p.channel_id for p in _packs(channels) if p.generative]


def skips_generation(channels: list[str]) -> bool:
    """True when no selected channel needs an image model (0 image credits, FR-037)."""
    return not generative_channels(channels)


def masters_for(channels: list[str]) -> list[ChannelPack]:
    """The generation master(s) for the selected channels (research R4): at most one."""
    gen = [p for p in _packs(channels) if p.generative]
    if not gen:
        return []
    for ratio in MASTER_RATIO_ORDER:
        for pack in gen:
            if pack.ratio == ratio:
                return [pack]
    return [gen[0]]


def _get(profile_like: Any, *names: str, default: Any = None) -> Any:
    for name in names:
        if isinstance(profile_like, dict) and name in profile_like:
            return profile_like[name]
        if hasattr(profile_like, name):
            return getattr(profile_like, name)
    return default


def _target(pack: ChannelPack) -> RenderTarget:
    gen = pack.gen_request
    return RenderTarget(
        ratio=pack.ratio,
        width=pack.export[0],
        height=pack.export[1],
        gen_width=gen[0] if gen else None,
        gen_height=gen[1] if gen else None,
    )


def build_render_plan(channels: list[str], n: int, profile_like: Any, max_refs: int) -> RenderPlan:
    """Drafts N at draft quality, one final and refines up to the loop cap on one master.

    When every channel is non-generative the plan keeps one target (the 005 schema needs one)
    with zero drafts, finals and refines, so it prices at 0 image credits.
    """
    masters = masters_for(channels)
    loop_cap = int(_get(profile_like, "loop_cap", "loopCap", default=2) or 0)
    refs = max(0, min(16, int(max_refs)))
    if not masters:
        first = _packs(channels)[0]
        return RenderPlan(
            targets=[_target(first)],
            drafts_per_target=0,
            finals_per_target=0,
            reference_images=0,
            refine_cap=0,
            needs=PlanNeeds(),
        )
    drafts = max(0, min(4, int(n)))
    return RenderPlan(
        targets=[_target(m) for m in masters],
        drafts_per_target=drafts,
        finals_per_target=1,
        reference_images=refs,
        refine_cap=max(0, min(4, loop_cap)),
        needs=PlanNeeds(max_refs=refs),
    )


def choose_n(
    n_default: int,
    rpm: int,
    draft_deadline_s: int,
    credits_available: int,
    credits_for_n: Callable[[int], int],
    engine_ok: bool = True,
) -> tuple[int, NReason]:
    """Largest N in {4, 2, 1} (not above `n_default`) that fits the rate and credit budgets (R3).

    Rate: the engine pacer must serve N drafts plus one final inside the draft deadline
    (`rpm * minutes >= N + 1`); `rpm <= 0` means no known limit. Credits: the reservation for N
    must fit the available credits. `engine_ok=False` (engine cannot run several candidates)
    forces N = 1. The reason names the first budget that reduced N from the default.
    """
    start = max(1, int(n_default))
    steps = [s for s in N_STEPS if s <= start] or [1]
    if start not in steps:
        steps.insert(0, start)
    if not engine_ok:
        return 1, ("engine_capability" if start > 1 else "default")
    minutes = max(0.0, draft_deadline_s / 60.0)
    reason: NReason | None = None
    for n in steps:
        rate_ok = rpm <= 0 or math.floor(rpm * minutes) >= n + 1 or n == 1
        credits_ok = credits_for_n(n) <= credits_available
        if rate_ok and credits_ok:
            return n, (reason or "default")
        if reason is None:
            reason = "rate_budget" if not rate_ok else "credits"
    return 1, reason or "default"
