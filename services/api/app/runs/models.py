"""Run models (data-model.md, contracts/openapi.yaml)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from app.brand.models import BrandKitRunInput
from app.campaign.models import CampaignBrief, CampaignReplayInput

RunState = Literal["queued", "running", "succeeded", "failed", "blocked", "cancelled"]
TERMINAL_STATES: frozenset[str] = frozenset({"succeeded", "failed", "blocked", "cancelled"})

EVENT_TYPES: tuple[str, ...] = (
    "run.accepted",
    "run.started",
    "run.progress",
    "status.waiting_quota",
    "guardrail.blocked",
    "run.succeeded",
    "run.failed",
    "run.cancelled",
    "library.asset_processed",
    "brandkit.section_ready",
    "image.engine_switched",
    "image.partial",
    "image.generated",
    "agent.step",
    "candidate.ready",
    "pick.requested",
    "pick.received",
    "guardian.finding",
    "guardian.verdict",
    "loop.iteration",
    "copy.ready",
    "campaign.style_refs_selected",
    # 009 composer
    "composer.asset_ready",
    "composer.completed",
    "rules.resolved",
)
TERMINAL_EVENT_TYPES: frozenset[str] = frozenset({"run.succeeded", "run.failed", "run.cancelled"})
TERMINAL_EVENT_FOR_STATE = {
    "succeeded": "run.succeeded",
    "failed": "run.failed",
    "cancelled": "run.cancelled",
    "blocked": "run.failed",
}


class SelfTestInput(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    duration_seconds: int = Field(default=30, ge=5, le=900, alias="durationSeconds")
    interval_seconds: int = Field(default=5, ge=1, le=30, alias="intervalSeconds")
    note: str | None = Field(
        default=None, max_length=200, description="Free text passed to the G1 input gate"
    )


class ImageProbeInput(BaseModel):
    """Run kind `image_probe` (feature 005, FR-057): fixed scene catalog, no free prompt."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    engineId: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9.-]{2,40}$")
    sceneId: str = Field(pattern=r"^[a-z0-9-]{3,40}$")
    ratio: Literal["1:1", "4:5", "9:16"]
    allowFallback: bool | None = None


class CreateRunRequest(BaseModel):
    """Tenant never appears here (FR-016); unknown fields are rejected. The input model is chosen
    by `kind` (004 adds `brand_kit` with `BrandKitRunInput`, 006 adds `campaign` with
    `CampaignBrief` and `campaign_replay` with `CampaignReplayInput`)."""

    model_config = ConfigDict(extra="forbid")

    kind: Literal["self_test", "brand_kit", "image_probe", "campaign", "campaign_replay"] = Field(
        description="Later features extend the enum"
    )
    input: SelfTestInput | BrandKitRunInput | ImageProbeInput | CampaignBrief | CampaignReplayInput

    @model_validator(mode="before")
    @classmethod
    def _input_by_kind(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        models = {
            "self_test": SelfTestInput,
            "brand_kit": BrandKitRunInput,
            "image_probe": ImageProbeInput,
            "campaign": CampaignBrief,
            "campaign_replay": CampaignReplayInput,
        }
        model = models.get(data.get("kind"))
        raw = data.get("input", {} if data.get("kind") == "self_test" else None)
        if model is None or isinstance(raw, BaseModel):
            return data
        try:
            parsed = model.model_validate(raw)
        except ValidationError as exc:
            first = exc.errors()[0]
            where = ".".join(str(p) for p in first.get("loc", ())) or "input"
            raise ValueError(f"input.{where}: {first.get('msg', 'invalid')}") from None
        return {**data, "input": parsed}


class RunAccepted(BaseModel):
    runId: str
    state: Literal["queued"] = "queued"
    estimatedCredits: int = Field(ge=0)


class RunOutcome(BaseModel):
    reason: str | None = None
    code: str | None = None


class RunCredits(BaseModel):
    estimated: int = 0
    reserved: int = 0
    actual: int = 0


class RunView(BaseModel):
    runId: str
    kind: str
    state: RunState
    requestedBy: str
    createdAt: str
    startedAt: str | None = None
    endedAt: str | None = None
    lastSeq: int = Field(ge=0)
    outcome: RunOutcome | None = None
    credits: RunCredits | None = None
    # 017 seller summary (additive, optional; null when unknown or not computable).
    heroThumbUrl: str | None = Field(
        default=None,
        description="Short-lived signed read link (at most 15 minutes) of the run's hero image: "
        "the chosen campaign candidate, or the first processed asset thumbnail of a library "
        "ingest run",
    )
    title: str | None = Field(default=None, description="Product display name (campaign runs)")
    occasion: str | None = Field(default=None, description="Occasion id of the campaign brief")
    channels: list[str] | None = Field(default=None, description="Channel ids of the brief")
    verdictStatus: Literal["passed", "review", "blocked", "approved"] | None = Field(
        default=None,
        description="Seller verdict of the final outcome; approved once the seller approved it",
    )


class RunList(BaseModel):
    items: list[RunView]


class Run(BaseModel):
    """Stored run document (`runs`, HPK `/tenantId,/id`)."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    id: str
    tenantId: str
    type: Literal["run"] = "run"
    kind: str
    input: dict[str, Any]
    requestedBy: str
    state: RunState = "queued"
    gate: dict[str, Any] | None = None
    credits: RunCredits = Field(default_factory=RunCredits)
    reserveEntryId: str | None = None
    lastSeq: int = 0
    outcome: RunOutcome | None = None
    cancelRequested: bool = False
    image: dict[str, Any] | None = None
    # Feature 006 campaign block (data-model section 1); mutated by the run kind and persisted
    # with run updates and the terminal write, like `image`.
    campaign: dict[str, Any] | None = None
    # 016: W3C trace id of the admission span (32 lowercase hex); never accepted from requests.
    traceId: str | None = Field(default=None, pattern=r"^[0-9a-f]{32}$")
    createdAt: str
    startedAt: str | None = None
    endedAt: str | None = None

    @property
    def terminal(self) -> bool:
        return self.state in TERMINAL_STATES

    def view(self, last_seq: int | None = None) -> RunView:
        return RunView(
            runId=self.id,
            kind=self.kind,
            state=self.state,
            requestedBy=self.requestedBy,
            createdAt=self.createdAt,
            startedAt=self.startedAt,
            endedAt=self.endedAt,
            lastSeq=max(self.lastSeq, last_seq or 0),
            outcome=self.outcome,
            credits=self.credits,
        )
