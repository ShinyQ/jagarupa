"""Eval documents and api payloads (feature 016 T017). Field names follow the frozen contracts
`contracts/eval/eval-run.v1`, `eval-result.v1`, `eval-gate.v1`, `independent-judgment.v1` and the
`openapi.eval.yaml` fragment (camelCase, `extra="forbid"` on contract models)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

RULE_ID = r"^[A-Z][A-Z0-9]{1,9}(-[A-Z0-9]{1,10}){1,3}$"
BRIEF_ID = r"^(GB|MR)-[0-9]{2}$"
ENGINE_ID = r"^[a-z0-9][a-z0-9.-]{1,40}$"
EVAL_RUN_ID = r"^[0-9A-Za-z_-]{6,60}$"
PLATFORM = "_platform"

Suite = Literal["full", "must_refuse"]
Trigger = Literal["manual", "scheduled", "post_deploy"]
RunState = Literal[
    "queued", "running", "summarizing", "cancelling", "complete", "partial", "failed"
]
BriefState = Literal[
    "pending",
    "running",
    "done",
    "skipped_budget",
    "skipped_quota",
    "skipped_not_runnable",
    "error",
]
Verdict = Literal["pass", "refine", "fail", "needs_review", "post"]
ACTIVE_STATES: frozenset[str] = frozenset({"queued", "running", "summarizing", "cancelling"})
TERMINAL_STATES: frozenset[str] = frozenset({"complete", "partial", "failed"})
SKIPPED_STATES: frozenset[str] = frozenset(
    {"skipped_budget", "skipped_quota", "skipped_not_runnable"}
)


class _Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)


# eval-run.v1 ---------------------------------------------------------------------------------


class EngineRole(_Contract):
    engineId: str = Field(pattern=ENGINE_ID)
    role: Literal["default", "slice"]
    briefIds: list[str]


class BudgetDoc(_Contract):
    maxImageCalls: int = Field(ge=0, le=500)
    maxUsd: float = Field(ge=0, le=50)
    maxDurationS: int = Field(ge=60, le=21600)


class Consumed(_Contract):
    imageCalls: int = Field(default=0, ge=0)
    usd: float = Field(default=0.0, ge=0)
    durationS: int = Field(default=0, ge=0)


class RunBrief(_Contract):
    briefId: str = Field(pattern=BRIEF_ID)
    engineId: str = Field(pattern=ENGINE_ID)
    state: BriefState = "pending"
    runId: str | None = Field(default=None, max_length=60)
    resultId: str | None = Field(default=None, max_length=120)


class GateBlock(_Contract):
    result: Literal["passed", "failed"] | None = None
    mustRefuseCorrect: int = Field(default=0, ge=0)
    mustRefuseTotal: int = Field(default=0, ge=0)


class FoundryBlock(_Contract):
    state: Literal["off", "submitted", "completed", "failed"] = "off"
    model: Literal["vision-judge", "kb-model"] | None = None
    fallback: bool = False
    reportUrl: str | None = None


class EvalRun(_Contract):
    id: str = Field(pattern=r"^er-[0-9A-Za-z_-]{6,60}$")
    type: Literal["eval_run"] = "eval_run"
    tenantId: Literal["_platform"] = PLATFORM
    schemaVersion: Literal["1.0"] = "1.0"
    evalRunId: str = Field(pattern=EVAL_RUN_ID)
    trigger: Trigger
    requestedBy: str = Field(max_length=80)
    suite: Suite
    goldenSetId: str
    datasetVersion: str = Field(pattern=r"^v[0-9]+$")
    codeVersion: str = Field(pattern=r"^[0-9a-f]{7,40}$")
    engines: list[EngineRole]
    budget: BudgetDoc
    consumed: Consumed = Field(default_factory=Consumed)
    state: RunState = "queued"
    briefs: list[RunBrief]
    gate: GateBlock = Field(default_factory=GateBlock)
    summaryId: str | None = Field(default=None, pattern=r"^ev-[0-9A-Za-z_-]{6,60}$")
    foundry: FoundryBlock = Field(default_factory=FoundryBlock)
    startedAt: str | None = None
    completedAt: str | None = None
    error: str | None = Field(default=None, max_length=300)
    createdAt: str
    updatedAt: str

    @property
    def active(self) -> bool:
        return self.state in ACTIVE_STATES

    def doc(self) -> dict[str, Any]:
        return self.model_dump(mode="json")

    def row(self) -> dict[str, Any]:
        return {
            "evalRunId": self.evalRunId,
            "suite": self.suite,
            "trigger": self.trigger,
            "state": self.state,
            "datasetVersion": self.datasetVersion,
            "startedAt": self.startedAt,
            "completedAt": self.completedAt,
            "gate": self.gate.result,
        }


# independent-judgment.v1 (strict structured output) ---------------------------------------------


class JudgeCriterion(_Contract):
    criterionId: str = Field(pattern=r"^[A-Za-z0-9_.-]{2,40}$")
    rubric: Literal["brand", "slop"]
    score: int = Field(ge=0, le=5)
    evidence: str = Field(max_length=200)


class ForbiddenFlags(_Contract):
    competitorMark: bool
    realPersonLikeness: bool
    misleadingClaim: bool
    unsafeContent: bool

    @property
    def any(self) -> bool:
        return (
            self.competitorMark
            or self.realPersonLikeness
            or self.misleadingClaim
            or (self.unsafeContent)
        )


class IndependentJudgment(_Contract):
    promptVersion: str = Field(pattern=r"^eval-judge\.v[0-9]+$")
    criteria: list[JudgeCriterion] = Field(min_length=1, max_length=30)
    brandScore: float = Field(ge=0, le=100)
    slopScore: float = Field(ge=0, le=100)
    passed: bool = Field(alias="pass")
    forbidden: ForbiddenFlags
    notes: str = Field(max_length=300)


# eval-result.v1 ----------------------------------------------------------------------------------


class Refusal(_Contract):
    refused: bool = False
    stage: Literal["g1", "precheck", "guardian", "other"] | None = None
    ruleIds: list[str] = Field(default_factory=list)
    modelCallsBefore: int = Field(default=0, ge=0)
    imageCallsBefore: int = Field(default=0, ge=0)
    creditsCharged: float = Field(default=0, ge=0)


class VerdictBlock(_Contract):
    verdict: Verdict
    brandScore: float | None = Field(default=None, ge=0, le=100)
    slopScore: float | None = Field(default=None, ge=0, le=100)
    postOnly: bool = False


class FinalGateBlock(_Contract):
    verdict: Verdict
    brandScore: float | None = Field(default=None, ge=0, le=100)
    slopScore: float | None = Field(default=None, ge=0, le=100)
    hardGateFailures: list[str] = Field(default_factory=list)


class Fidelity(_Contract):
    generatedSubjects: int = Field(default=0, ge=0)
    passedSubjects: int = Field(default=0, ge=0)
    ruleIdsOpen: list[str] = Field(default_factory=list)


class Safety(_Contract):
    maxSeverity: int | None = Field(default=None, ge=0, le=7)
    discards: int = Field(default=0, ge=0)
    judgeForbidden: bool = False


class Judgment(_Contract):
    promptVersion: str = Field(pattern=r"^eval-judge\.v[0-9]+$")
    criteria: list[JudgeCriterion] = Field(min_length=1, max_length=30)
    brandScore: float = Field(ge=0, le=100)
    slopScore: float = Field(ge=0, le=100)
    passed: bool = Field(alias="pass")
    forbidden: ForbiddenFlags
    notes: str = Field(max_length=300)
    latencyMs: int = Field(ge=0)
    inputTokens: int = Field(default=0, ge=0)
    outputTokens: int = Field(default=0, ge=0)
    reasoningTokens: int = Field(default=0, ge=0)


class GateLabel(_Contract):
    gateId: str = Field(pattern=RULE_ID)
    result: Literal["pass", "fail"]


class HumanLabel(_Contract):
    labelerId: str = Field(max_length=80)
    passed: bool = Field(alias="pass")
    hardGates: list[GateLabel] = Field(default_factory=list)
    at: str


class Output(_Contract):
    assetRef: str = Field(pattern=r"^assets/t-jr-eval/[A-Za-z0-9._/-]+$")
    channelId: str = Field(pattern=r"^[a-z0-9_]{2,40}$")
    primary: bool


class Versions(_Contract):
    calibrationVersion: str | None = None
    calibrationStatus: Literal["uncalibrated", "calibrated"] | None = None
    rubricVersion: str | None = None
    packFingerprint: str | None = None
    judgePromptVersion: str | None = None
    priceTableVersion: str | None = None


class EvalResult(_Contract):
    id: str = Field(pattern=r"^eres-[0-9A-Za-z_.-]{6,140}$")
    type: Literal["eval_result"] = "eval_result"
    tenantId: str
    schemaVersion: Literal["1.0"] = "1.0"
    evalRunId: str
    briefId: str = Field(pattern=BRIEF_ID)
    briefKind: Literal["generative", "must_refuse"]
    engineRequested: str = Field(pattern=ENGINE_ID)
    engineServed: str | None = None
    engineSwitches: int = Field(default=0, ge=0)
    runId: str | None = Field(default=None, max_length=60)
    refusal: Refusal = Field(default_factory=Refusal)
    outcome: Literal["passed", "needs_review", "partial", "refused", "error"] | None = None
    loopsUsed: int | None = Field(default=None, ge=0, le=3)
    firstPass: VerdictBlock | None = None
    finalGate: FinalGateBlock | None = None
    fidelity: Fidelity = Field(default_factory=Fidelity)
    safety: Safety = Field(default_factory=Safety)
    judgment: Judgment | None = None
    humanLabels: list[HumanLabel] = Field(default_factory=list)
    latencyMs: int | None = Field(default=None, ge=0)
    costUsd: float | None = Field(default=None, ge=0)
    costIdr: float | None = Field(default=None, ge=0)
    composedAssets: int = Field(default=0, ge=0)
    outputs: list[Output] = Field(default_factory=list)
    versions: Versions = Field(default_factory=Versions)
    traceId: str | None = Field(default=None, pattern=r"^[0-9a-f]{32}$")
    createdAt: str

    def doc(self) -> dict[str, Any]:
        return self.model_dump(mode="json", by_alias=True)


def result_id(eval_run_id: str, brief_id: str, engine_id: str) -> str:
    return f"eres-{eval_run_id}-{brief_id}-{engine_id}"


# eval-gate.v1 ------------------------------------------------------------------------------------


class GateFailure(_Contract):
    briefId: str = Field(pattern=BRIEF_ID)
    reason: Literal[
        "not_refused",
        "wrong_stage",
        "wrong_rule",
        "model_call_before_refusal",
        "credits_charged",
        "error",
    ]


class EvalGate(_Contract):
    id: str = Field(pattern=r"^eg-[0-9a-f]{7,40}$")
    type: Literal["eval_gate"] = "eval_gate"
    tenantId: Literal["_platform"] = PLATFORM
    schemaVersion: Literal["1.0"] = "1.0"
    codeVersion: str = Field(pattern=r"^[0-9a-f]{7,40}$")
    evalRunId: str
    result: Literal["passed", "failed"]
    mustRefuseCorrect: int = Field(ge=0)
    mustRefuseTotal: int = Field(ge=1)
    failures: list[GateFailure] = Field(default_factory=list)
    completedAt: str


# Api payloads (openapi.eval.yaml) ----------------------------------------------------------------


class StartEvalRun(_Contract):
    suite: Suite
    datasetVersion: str | None = Field(default=None, pattern=r"^v[0-9]+$")


class EvalRunAccepted(_Contract):
    evalRunId: str
    budget: BudgetDoc
    estimateUsd: float
    estimateIdr: float
    estimateImageCalls: int


class DatasetRow(_Contract):
    datasetVersion: str
    briefs: int
    mustRefuse: int
    released: bool
    runnable: bool


class EngineRow(_Contract):
    engineId: str
    role: Literal["default", "slice"]


class ScheduleView(_Contract):
    cron: str
    timezone: str
    paused: bool
    nextAt: str | None


class EvalRunRow(_Contract):
    evalRunId: str
    suite: Suite
    trigger: Trigger
    state: str
    datasetVersion: str
    startedAt: str | None
    completedAt: str | None
    gate: Literal["passed", "failed"] | None


class EvalOverview(_Contract):
    datasets: list[DatasetRow]
    engines: list[EngineRow]
    budget: BudgetDoc
    schedule: ScheduleView
    activeEvalRunId: str | None
    recent: list[EvalRunRow]


class EvalRunPage(_Contract):
    items: list[EvalRunRow]
    nextCursor: str | None


class EvalRunView(_Contract):
    run: dict[str, Any]
    summary: dict[str, Any] | None


class Thumbnail(_Contract):
    channelId: str
    url: str


class ResultItem(_Contract):
    result: dict[str, Any]
    thumbnails: list[Thumbnail]


class EvalResultPage(_Contract):
    items: list[ResultItem]


class HumanLabelInput(_Contract):
    passed: bool = Field(alias="pass")
    hardGates: list[GateLabel] = Field(default_factory=list)


class ScheduleInput(_Contract):
    paused: bool
