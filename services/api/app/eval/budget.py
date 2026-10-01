"""Eval budget guard (feature 016 T026, FR-014, research R6).

Before each brief the runner checks that the image calls so far plus the planned maximum of the
next brief stay within `maxImageCalls`, that the ledger spend so far plus the next brief's maximum
estimate stays within `maxUsd`, and that the wall clock is below `maxDurationS`. On a cap no further
brief starts and the eval run ends `partial` with the remaining briefs `skipped_budget`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.eval.config import Budget, Estimate


@dataclass(frozen=True)
class BriefPlan:
    """Planned maximum cost of one brief on one engine."""

    image_calls: int
    usd: float


def planned_images(
    channels: list[str], generative: bool, n_default: int, loop_cap: int, finals_per_channel: int
) -> int:
    """nDefault drafts per round, 1 + loopCap rounds, plus one final per generative channel.
    Non-generative briefs (real photo only, cutout on white) and must-refuse briefs plan 0."""
    if not generative:
        return 0
    return n_default * (1 + loop_cap) + finals_per_channel * len(channels)


def brief_plan(images: int, engine_id: str, estimate: Estimate) -> BriefPlan:
    return BriefPlan(images, round(images * estimate.usd_per_image(engine_id), 6))


@dataclass
class BudgetGuard:
    budget: Budget
    image_calls: int = 0
    usd: float = 0.0
    elapsed_s: float = 0.0
    exceeded: str | None = None

    def allows(self, plan: BriefPlan, elapsed_s: float) -> bool:
        """True when the next brief may start; records the cap that stopped the run."""
        self.elapsed_s = elapsed_s
        if elapsed_s >= self.budget.max_duration_s:
            self.exceeded = "duration"
        elif self.image_calls + plan.image_calls > self.budget.max_image_calls:
            self.exceeded = "image_calls"
        elif self.usd + plan.usd > self.budget.max_usd:
            self.exceeded = "usd"
        else:
            return True
        return False

    def consume(self, image_calls: int, usd: float) -> None:
        self.image_calls += max(0, image_calls)
        self.usd = round(self.usd + max(0.0, usd), 6)

    def consumed(self) -> dict[str, Any]:
        return {
            "imageCalls": self.image_calls,
            "usd": round(self.usd, 4),
            "durationS": int(self.elapsed_s),
        }
