"""Per-run state and workflow messages of the campaign graph (data-model section 10).

One `CampaignState` per run, shared by the 13 executors of that run's workflow instance. Messages
carry the loop counter and cap (research R1) so the loop edge conditions only look at the message.
Nothing here holds a tenant id other than through the run's `TenantContext`.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from app.campaign.events import CampaignEmitter, ProgressEvent

if TYPE_CHECKING:
    from app.campaign.admission import AdmissionPlan
    from app.campaign.agents import AgentFailed, AgentResult
    from app.campaign.deps import CampaignDeps
    from app.campaign.hooks.base import BrandContext, ComposeResult
    from app.campaign.models import (
        CampaignBrief,
        Candidate,
        CopyPack,
        Finding,
        GuardianVerdict,
        ReferenceItem,
        StructuredBrief,
    )
    from app.campaign.profile import CampaignProfile
    from app.runs.kinds.base import ExecutionContext

logger = logging.getLogger(__name__)


# Messages ------------------------------------------------------------------------------------


@dataclass
class CampaignStart:
    run_id: str


@dataclass
class BriefDone:
    ok: bool = True


@dataclass
class BrandDone:
    ok: bool = True


@dataclass
class RefsDone:
    generative: bool


@dataclass
class SpecsReady:
    stage: str  # "draft" | "refine"
    loop: int
    cap: int


@dataclass
class ImagesDone:
    count: int


@dataclass
class CompositesDone:
    count: int


@dataclass
class Picked:
    candidate_id: str


@dataclass
class FinalReady:
    candidate_id: str | None
    loop: int
    cap: int
    skip: bool = False


@dataclass
class Verdict:
    """Guardian routing message: `regenerate` is true when the verdict is `refine` or `fail` with
    at least one `regenerate` finding; `loop` counts loops used so far, `cap` the profile cap."""

    candidate_id: str | None
    loop: int
    cap: int
    regenerate: bool


@dataclass
class CopyDone:
    copy_id: str | None


@dataclass
class Composed:
    composition: str


@dataclass
class FinalChecked:
    ok: bool = True


@dataclass
class Recompose:
    """007 final gate route `composer_recompose` (FR-046): one more Composer pass with the open
    post findings, then the final gate again; at most once per run."""

    attempt: int = 2


def is_recompose(msg: object) -> bool:
    return isinstance(msg, Recompose)


def is_final_checked(msg: object) -> bool:
    return isinstance(msg, FinalChecked)


@dataclass
class CampaignSummary:
    result_id: str | None


def needs_refine(msg: Verdict) -> bool:
    """Loop edge guardian > art_director (FR-014, FR-044)."""
    return bool(msg.regenerate) and msg.loop < msg.cap


def finished(msg: Verdict) -> bool:
    """Loop exit edge guardian > copywriter: the logical negation of `needs_refine`."""
    return not needs_refine(msg)


# State ---------------------------------------------------------------------------------------


class StepFailed(Exception):
    """Ends the run with a coded failure (FR-064)."""

    def __init__(self, code: str, reason: str = "kind_failed", state: str = "failed") -> None:
        super().__init__(code)
        self.code = code
        self.reason = reason
        self.state = state


@dataclass
class Generated:
    """One rendered image before composite-back."""

    candidate_id: str
    index: int
    loop: int
    stage: str
    spec: dict[str, Any]
    prompt_hash: str
    path: str
    references: list[ReferenceItem]
    generation_id: str | None
    working_ref: dict[str, str] | None
    safety: str
    data: bytes | None
    box_scale: tuple[str, float] = ("center", 0.45)


@dataclass
class CampaignState:
    deps: CampaignDeps
    run: ExecutionContext
    brief: CampaignBrief
    profile: CampaignProfile
    admission: AdmissionPlan | None = None
    emitter: CampaignEmitter | None = None
    structured_brief: StructuredBrief | None = None
    brand: BrandContext | None = None
    brand_snapshot_id: str | None = None
    # 008: rules pack negative constraints for the shot spec (no halal logo, no badges, ...).
    generation_constraints: list[str] = field(default_factory=list)
    # Product and reference snapshot (FR-022 to FR-024, edge case: deleted assets between loops)
    product: dict[str, Any] = field(default_factory=dict)
    cutout: bytes | None = None
    cutout_wh: tuple[int, int] = (1, 1)
    references: list[ReferenceItem] = field(default_factory=list)
    style_refs: dict[str, bytes] = field(default_factory=dict)
    reference_notes: list[dict[str, str]] = field(default_factory=list)
    # 011: final assets saved by the save step (`save_asset`).
    final_asset_ids: list[str] = field(default_factory=list)
    generative: bool = True
    # Candidates
    n: int = 0
    n_reason: str = "default"
    specs: list[dict[str, Any]] = field(default_factory=list)
    generated: list[Generated] = field(default_factory=list)
    candidates: dict[str, Candidate] = field(default_factory=dict)
    drafts: list[str] = field(default_factory=list)
    blocked: int = 0
    failed: int = 0
    image_failure_code: str | None = None
    picked_id: str | None = None
    auto_pick: bool | None = None
    current_id: str | None = None
    evaluated: list[tuple[str, int | None]] = field(default_factory=list)
    loops_used: int = 0
    chosen_id: str | None = None
    verdict: GuardianVerdict | None = None
    outcome_hint: str | None = None
    post_fixes: list[Finding] = field(default_factory=list)
    refine_findings: list[Finding] = field(default_factory=list)
    # Copy, compose, save
    copy: CopyPack | None = None
    compose: ComposeResult | None = None
    final_verdict: GuardianVerdict | None = None
    recompose_count: int = 0
    missing: list[str] = field(default_factory=list)
    result: dict[str, Any] | None = None
    result_id: str | None = None
    # Accounting
    used_credits: float = 0.0
    used_usd: float = 0.0
    operations: int = 0
    discarded: int = 0
    degraded: bool = False
    deployments: set[str] = field(default_factory=set)
    agent_calls: list[dict[str, Any]] = field(default_factory=list)
    copy_first_violations: dict[str, list[str]] = field(default_factory=dict)
    # Control
    failure: StepFailed | None = None
    stop: str | None = None  # "cancelled" | "deadline"
    started_at: float = 0.0
    paused_s: float = 0.0
    pause_since: float | None = None
    pauses: set[str] = field(default_factory=set)
    events: list[ProgressEvent] = field(default_factory=list)

    @property
    def ctx(self):
        return self.run.ctx

    @property
    def run_id(self) -> str:
        return self.run.run_id

    @property
    def loop_cap(self) -> int:
        return self.profile.loop_cap

    @property
    def campaign(self) -> dict[str, Any]:
        if self.run.campaign is None:
            self.run.campaign = {}
        return self.run.campaign

    def stopped(self) -> bool:
        if self.stop is None and self.run.cancelled():
            self.stop = "cancelled"
        return self.stop is not None or self.failure is not None

    def fail(self, code: str, reason: str = "kind_failed", state: str = "failed") -> None:
        if self.failure is None:
            self.failure = StepFailed(code, reason, state)

    def pause(self, key: str) -> None:
        """Stop the active clock while `key` waits (pick, engine quota); nested waits share one
        pause interval."""
        if not self.pauses:
            self.pause_since = self.deps.clock()
        self.pauses.add(key)

    def resume(self, key: str) -> None:
        if key not in self.pauses:
            return
        self.pauses.discard(key)
        if not self.pauses and self.pause_since is not None:
            self.paused_s += self.deps.clock() - self.pause_since
            self.pause_since = None

    def active_seconds(self) -> float:
        """Active processing time (FR-017): pick and engine quota waits are excluded."""
        now = self.deps.clock()
        paused = self.paused_s + (now - self.pause_since if self.pause_since is not None else 0.0)
        return max(0.0, now - self.started_at - paused)

    def composited(self) -> list[Candidate]:
        return [
            c
            for c in self.candidates.values()
            if c.composite is not None and c.status not in ("blocked", "discarded")
        ]

    def record_agent(self, role: str, result: AgentResult | AgentFailed) -> None:
        from app.campaign.agents import AgentResult

        if isinstance(result, AgentResult):
            self.deployments.add(f"{result.deployment}:{result.effort}")
            self.agent_calls.append(
                {
                    "role": role,
                    "deployment": result.deployment,
                    "effort": result.effort,
                    "degraded": result.degraded,
                    "durationMs": result.duration_ms,
                }
            )
            if result.degraded:
                self.degraded = True
        else:
            self.agent_calls.append({"role": role, "failed": True, "reason": result.reason})

    async def save_run(self) -> None:
        if self.run.save is not None:
            try:
                await self.run.save()
            except Exception:  # noqa: BLE001 - the terminal write persists the block anyway
                logger.warning("campaign block save failed for run %s", self.run_id)
