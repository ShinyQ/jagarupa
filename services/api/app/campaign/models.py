"""Campaign engine models (feature 006).

Contract models mirror `contracts/campaign/*.schema.json` with the exact camelCase field names and
`extra="forbid"`. Internal models (not frozen contracts) describe stored documents from
`specs/006-campaign-engine/data-model.md`.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr, model_validator

from app.core.ids import ulid

RULE_ID_PATTERN = r"^[A-Z][A-Z0-9]{1,9}(-[A-Z0-9]{1,10}){1,3}$"
MESSAGE_KEY_PATTERN = r"^[a-z][a-zA-Z0-9_.-]{2,127}$"
SLUG_PATTERN = r"^[a-z][a-z0-9_]{2,40}$"
ENGINE_PATTERN = r"^[a-z0-9][a-z0-9.-]{2,40}$"
RUN_ID_PATTERN = r"^r-[0-9A-Za-z]{10,40}$"
CANDIDATE_ID_PATTERN = r"^cand-[0-9A-Za-z]{10,40}$"
COPY_ID_PATTERN = r"^cc-[0-9A-Za-z]{10,40}$"
RESULT_ID_PATTERN = r"^cr-[0-9A-Za-z]{10,40}$"
REPLAY_ID_PATTERN = r"^rp-[0-9A-Za-z]{10,40}$"

BRIEF_ID_PREFIX = {
    "candidate": "cand-",
    "copy": "cc-",
    "result": "cr-",
    "replay": "rp-",
    "brand_snapshot": "bs-",
}


def new_id(prefix: str) -> str:
    """`<prefix>` + ULID, for example `new_id("cand-")`; keys of BRIEF_ID_PREFIX also work."""
    prefix = BRIEF_ID_PREFIX.get(prefix, prefix)
    if not prefix.endswith("-"):
        prefix += "-"
    return prefix + ulid()


class _Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True, serialize_by_alias=True)


class _Internal(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True, serialize_by_alias=True)


ParamValue = str | int | float | bool
Slug = Annotated[str, Field(pattern=SLUG_PATTERN)]
ShotSpecField = Literal[
    "presetId",
    "composition",
    "scene",
    "subject",
    "people",
    "props",
    "camera",
    "lighting",
    "grade",
    "negativeSpace",
    "imperfections",
]
Severity = Literal["BLOCKER", "MAJOR", "MINOR", "INFO"]
Language = Literal["id", "en"]
Occasion = Literal[
    "none",
    "payday",
    "harbolnas_11_11",
    "harbolnas_12_12",
    "ramadan",
    "lebaran",
    "hut_ri_17_agustus",
    "natal",
    "imlek",
    "tahun_baru",
    "twin_9_9",
    "twin_10_10",
    "local_event",
]
PromoType = Literal["none", "percent_discount", "price_cut", "free_shipping", "bundle"]
Goal = Literal["promo", "new_product", "occasion"]


def _unique(values: list[Any] | None, name: str) -> None:
    if values is not None and len(set(values)) != len(values):
        raise ValueError(f"{name} must be unique")


# campaign-brief.v1


class Promo(_Contract):
    type: PromoType
    percent: int | None = Field(default=None, ge=1, le=90)
    normalPriceIdr: int | None = Field(default=None, ge=0, le=1_000_000_000)
    promoPriceIdr: int | None = Field(default=None, ge=0, le=1_000_000_000)
    startDate: date | None = None
    endDate: date | None = None
    headline: str | None = Field(default=None, max_length=80)


class MajorConfirmation(_Contract):
    """008 additive brief field: owner confirmation of one open MAJOR pre-check finding."""

    ruleId: str = Field(pattern=RULE_ID_PATTERN)
    findingFingerprint: str = Field(pattern=r"^[a-f0-9]{16,64}$")
    reasonId: str = Field(pattern=SLUG_PATTERN)
    reasonText: str | None = Field(default=None, min_length=10, max_length=300)


class CampaignBrief(_Contract):
    """Structured brief submitted by the Studio (contracts/campaign/campaign-brief.v1)."""

    schemaVersion: Literal[1]
    productSkuClusterId: str = Field(pattern=r"^sku-[0-9A-Za-z]{10,40}$")
    productAssetId: str | None = Field(default=None, pattern=r"^la-[0-9A-Za-z]{10,40}$")
    goal: Goal
    occasion: Occasion | None = None
    occasionLabel: str | None = Field(default=None, min_length=1, max_length=40)
    promo: Promo | None = None
    priceIdr: int | None = Field(default=None, ge=0, le=1_000_000_000)
    channels: list[Slug] = Field(min_length=1, max_length=8)
    facts: list[Annotated[str, Field(min_length=1, max_length=80)]] | None = Field(
        default=None, max_length=5
    )
    claims: list[Annotated[str, Field(min_length=1, max_length=80)]] | None = Field(
        default=None, max_length=3
    )
    showHalalMark: bool = False
    showRegistration: Literal["none", "PIRT", "BPOM_MD", "BPOM_ML", "BPOM_NA"] = "none"
    useStorePhotos: bool = False
    presetId: str = Field(default="auto", pattern=r"^(auto|[a-z][a-z0-9_]{2,40})$")
    languages: list[Language] = Field(min_length=1, max_length=2)
    keyMessage: str | None = Field(default=None, max_length=120)
    imageEngine: str | None = Field(default=None, pattern=ENGINE_PATTERN)
    allowFallback: bool | None = None
    confirmedMajorRuleIds: list[Annotated[str, Field(pattern=RULE_ID_PATTERN)]] | None = Field(
        default=None, max_length=10
    )
    majorConfirmations: list[MajorConfirmation] | None = Field(default=None, max_length=10)
    fromRunId: str | None = Field(default=None, pattern=RUN_ID_PATTERN)
    # 011: pinned style references (approved campaign assets, mapped to base at admission).
    styleReferenceAssetIds: list[Annotated[str, Field(pattern=r"^la-[0-9A-Za-z]{10,40}$")]] = Field(
        default_factory=list, max_length=2
    )
    styleMemory: bool = True
    candidateCount: Literal[1, 2, 4] | None = None
    # 010 additive: approval request this brief revises (validated at admission).
    revisionOf: str | None = Field(default=None, pattern=r"^ap-[0-9A-Za-z]{10,40}$")

    @model_validator(mode="after")
    def _unique_items(self) -> CampaignBrief:
        _unique(self.channels, "channels")
        _unique(self.styleReferenceAssetIds, "styleReferenceAssetIds")
        _unique(self.languages, "languages")
        return self


# structured-brief.v1


class Risk(_Contract):
    kind: Literal["real_person_name", "claim", "competitor", "sensitive_topic", "minor_depiction"]
    field: str = Field(max_length=40)
    note: str | None = Field(default=None, max_length=120)


class StructuredBrief(_Contract):
    schemaVersion: Literal[1]
    objective: str = Field(max_length=200)
    audience: str = Field(max_length=200)
    keyMessage: str = Field(max_length=160)
    facts: list[Annotated[str, Field(max_length=80)]] = Field(max_length=8)
    occasionContext: str | None = Field(default=None, max_length=200)
    promoSummary: str | None = Field(default=None, max_length=160)
    channels: list[Slug] = Field(max_length=8)
    languages: list[Language] = Field(max_length=2)
    # `register` shadows BaseModel.register; the attribute is `register_`, JSON key `register`.
    register_: Literal["santai_umkm", "gaul_muda"] = Field(alias="register")
    sceneHints: list[Annotated[str, Field(max_length=80)]] | None = Field(
        default=None, max_length=5
    )
    constraints: list[Annotated[str, Field(max_length=120)]] | None = Field(
        default=None, max_length=10
    )
    risks: list[Risk] = Field(max_length=10)


# shot-spec.v1


class Scene(_Contract):
    setting: str = Field(pattern=SLUG_PATTERN)
    city: str | None = Field(default=None, max_length=40)
    description: str = Field(max_length=240)


class Subject(_Contract):
    type: Literal["product", "people_with_product", "people"]
    libraryAssetId: str | None = Field(default=None, pattern=r"^la-[0-9A-Za-z]{10,40}$")
    placement: (
        Literal["left_third", "right_third", "center", "lower_center", "lower_left", "lower_right"]
        | None
    ) = None
    scale: float | None = Field(default=None, ge=0.1, le=0.9)


class Person(_Contract):
    ageBand: Literal["20s", "30s", "40s", "50s", "60s"]
    role: str = Field(max_length=60)
    attire: str | None = Field(default=None, max_length=60)
    hijab: bool | None = None
    fictional: Literal[True] | None = None


class Camera(_Contract):
    angle: Literal["top_down", "high_45", "eye_level", "low_angle", "handheld_tilt", "straight_on"]
    lens: Literal["phone_wide", "24mm", "35mm", "50mm", "85mm"]
    framing: Literal["wide", "medium", "medium_close", "close", "tight_cropped"]
    dof: Literal["deep", "moderate", "shallow"]


class Lighting(_Contract):
    source: Literal[
        "window_left",
        "window_right",
        "overcast_daylight",
        "golden_hour_back",
        "hard_sun",
        "mixed_daylight",
        "warm_indoor",
    ]
    time: str = Field(pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")
    quality: Literal["soft", "crisp", "diffuse"]


class Grade(_Contract):
    lutId: str = Field(pattern=SLUG_PATTERN)
    saturation: Literal["muted", "natural", "rich"]
    grain: Literal["none", "light", "visible"]


class NegativeSpace(_Contract):
    zone: Literal["top_30", "bottom_25", "left_third", "right_third", "top_20_bottom_20"]
    rule: Literal["calm_low_detail"]


class ShotSpec(_Contract):
    """Art Director output (contracts/campaign/shot-spec.v1)."""

    schemaVersion: Literal[1]
    intendedUse: str = Field(max_length=120)
    presetId: str = Field(pattern=SLUG_PATTERN)
    composition: (
        Literal[
            "thirds_left",
            "thirds_right",
            "top_down_flatlay",
            "low_angle",
            "tight_crop",
            "over_shoulder",
            "centered_catalog",
        ]
        | None
    ) = None
    scene: Scene
    subject: Subject
    people: list[Person] | None = Field(default=None, max_length=3)
    props: list[Slug] | None = Field(default=None, max_length=6)
    camera: Camera
    lighting: Lighting
    grade: Grade
    negativeSpace: NegativeSpace
    imperfections: list[Annotated[str, Field(max_length=80)]] | None = Field(
        default=None, max_length=3
    )
    constraints: list[Annotated[str, Field(max_length=120)]] = Field(min_length=3, max_length=12)
    changedFromPrevious: list[ShotSpecField] | None = Field(default=None, max_length=12)


# guardian-verdict.v1


class PackVersion(_Contract):
    packId: str = Field(max_length=80)
    version: int = Field(ge=1)


class Finding(_Contract):
    ruleId: str = Field(pattern=RULE_ID_PATTERN)
    severity: Severity
    fix: Literal["post", "regenerate", "rewrite", "none"]
    targetAgent: Literal["art_director", "copywriter", "composer", "none"]
    messageKey: str = Field(max_length=128, pattern=MESSAGE_KEY_PATTERN)
    params: dict[str, ParamValue] | None = Field(default=None, max_length=8)
    region: list[Annotated[float, Field(ge=0, le=1)]] | None = Field(
        default=None, min_length=4, max_length=4, description="x, y, w, h normalized"
    )
    evidenceRef: str | None = Field(default=None, max_length=512)
    verified: bool | None = None
    fixHint: str | None = Field(default=None, max_length=300)
    evidence: str | None = Field(default=None, max_length=300)
    shotSpecFields: list[ShotSpecField] | None = Field(default=None, max_length=11)
    # 007 additive fields (contracts/campaign/guardian-verdict.v1 after the 007 patch)
    checkId: str | None = Field(default=None, pattern=RULE_ID_PATTERN)
    gate: Literal["brand", "slop", "safety", "channel"] | None = None
    method: Literal["code", "text", "vision"] | None = None
    criterionId: str | None = Field(default=None, pattern=SLUG_PATTERN)
    needsReview: bool | None = None
    status: Literal["open", "fixed_in_post", "resolved"] | None = None


GateOutcome = Literal["pass", "fail", "not_applicable", "not_evaluated", "delegated"]
FixRoute = Literal["post", "regenerate", "rewrite", "none"]
SafetySeverity = Literal[0, 2, 4, 6]
VERDICT_ID_PATTERN = r"^gv-[0-9A-Za-z_-]{10,160}$"


class CriterionScore(_Contract):
    criterionId: str = Field(pattern=SLUG_PATTERN)
    rubric: Literal["brand", "slop"]
    applicable: bool
    score: float | None = Field(default=None, ge=0, le=5)
    weight: int | None = Field(default=None, ge=0, le=100)
    weightedPoints: float | None = Field(default=None, ge=0, le=100)
    minMet: bool | None = None
    source: Literal["code", "first_pass", "final", "mixed"] | None = None


class GateResult(_Contract):
    gateId: str = Field(pattern=RULE_ID_PATTERN)
    result: GateOutcome
    evaluator: Literal["code", "rules_hook", "vision", "delegated"] | None = None
    checkIds: list[Annotated[str, Field(pattern=RULE_ID_PATTERN)]] | None = Field(
        default=None, max_length=10
    )
    owner: str | None = Field(default=None, max_length=40)
    fix: FixRoute | None = None


class JudgeInfo(_Contract):
    role: Literal["first_pass", "final"]
    status: Literal["ok", "repaired", "fallback", "failed", "skipped"]
    deployment: Literal["chat", "vision-judge", "chat-fallback"] | None = None
    model: Literal["gpt-6-luna", "gpt-6-sol"] | None = None
    modelVersion: str | None = Field(default=None, max_length=40)
    effort: Literal["xhigh", "high"] | None = None
    latencyMs: int | None = Field(default=None, ge=0)


class PhaseInfo(_Contract):
    phase: Literal["code", "text", "vision_first", "vision_final"]
    status: Literal["done", "skipped", "short_circuit", "failed", "not_applicable"]
    durationMs: int | None = Field(default=None, ge=0)


class SlopInfo(_Contract):
    score: int = Field(ge=0, le=100)
    band: Literal["pass", "refine", "fail"]
    definitionVersion: str | None = Field(default=None, max_length=20)


class SafetyInfo(_Contract):
    worstSeverity: SafetySeverity
    source: Literal["generation", "composer", "guardian", "builtin_filter"]
    categories: dict[str, SafetySeverity] | None = Field(default=None, max_length=4)


class CalibrationInfo(_Contract):
    version: str = Field(max_length=20)
    status: Literal["uncalibrated", "calibrated"]
    engineId: str | None = Field(default=None, max_length=60)


class GuardianVerdict(_Contract):
    """Guardian hook return shape; `not_evaluated` is never a pass."""

    schemaVersion: Literal[1]
    verdict: Literal["pass", "refine", "fail", "not_evaluated"]
    score: int | None = Field(default=None, ge=0, le=100)
    slopScore: int | None = Field(default=None, ge=0, le=100)
    judge: Literal["first_pass", "final", "code_only", "none"]
    borderline: bool | None = None
    rubricId: str | None = Field(default=None, max_length=80)
    rubricVersion: str | None = Field(default=None, max_length=20)
    packVersions: list[PackVersion] | None = Field(default=None, max_length=30)
    findings: list[Finding] = Field(max_length=50)
    # 007 additive fields
    rawScore: int | None = Field(default=None, ge=0, le=100)
    stage: Literal["in_loop", "final"] | None = None
    loop: int | None = Field(default=None, ge=0, le=2)
    attempt: int | None = Field(default=None, ge=1, le=2)
    channelId: str | None = Field(default=None, max_length=60)
    criteria: list[CriterionScore] | None = Field(default=None, max_length=24)
    hardGates: list[GateResult] | None = Field(default=None, max_length=80)
    slop: SlopInfo | None = None
    safety: SafetyInfo | None = None
    judges: list[JudgeInfo] | None = Field(default=None, max_length=2)
    phases: list[PhaseInfo] | None = Field(default=None, max_length=4)
    calibration: CalibrationInfo | None = None
    previousVerdictId: str | None = Field(default=None, pattern=VERDICT_ID_PATTERN)
    verdictId: str | None = Field(default=None, pattern=VERDICT_ID_PATTERN)
    resolvedRuleIds: list[Annotated[str, Field(pattern=RULE_ID_PATTERN)]] | None = Field(
        default=None, max_length=50
    )


# campaign-result.v1


class FindingsSummary(_Contract):
    blocker: int = Field(ge=0)
    major: int = Field(ge=0)
    minor: int = Field(ge=0)


class ResultCost(_Contract):
    idr: int = Field(ge=0)
    estimateIdr: int = Field(ge=0)


class CampaignResult(_Contract):
    """`data.result` of terminal events for kinds campaign and campaign_replay."""

    resultId: str = Field(pattern=RESULT_ID_PATTERN)
    outcome: Literal["passed", "needs_review", "partial", "none"]
    candidateId: str | None = Field(default=None, pattern=CANDIDATE_ID_PATTERN)
    pickedCandidateId: str | None = Field(default=None, pattern=CANDIDATE_ID_PATTERN)
    autoPick: bool | None = None
    loopsUsed: int = Field(ge=0, le=2)
    loopCap: int = Field(ge=1, le=2)
    copyId: str | None = Field(default=None, pattern=COPY_ID_PATTERN)
    composition: Literal["done", "pending", "failed", "not_applicable"]
    # 009 composed asset ids are `ca-<ulid>` (the 006 placeholder pattern was `a-`).
    composedAssetIds: list[Annotated[str, Field(pattern=r"^c?a-[0-9A-Za-z]{10,40}$")]] | None = (
        Field(default=None, max_length=20)
    )
    approval: Literal[
        "pending_approval", "not_applicable", "changes_requested", "approved", "withdrawn"
    ]
    approvalId: str | None = Field(default=None, pattern=r"^ap-[0-9A-Za-z]{10,40}$")
    missing: list[Literal["copy", "composition", "save", "final_gate"]] | None = Field(
        default=None, max_length=5
    )
    findings: FindingsSummary | None = None
    cost: ResultCost | None = None
    engineServed: str | None = Field(default=None, pattern=ENGINE_PATTERN)
    degraded: bool | None = None
    replay: bool


# campaign-replay.v1


class ReplayEvent(_Contract):
    offsetMs: int = Field(ge=0)
    type: str = Field(max_length=64)
    data: dict[str, Any]


class CampaignReplayChunk(_Contract):
    schemaVersion: Literal[1]
    replayId: str = Field(pattern=REPLAY_ID_PATTERN)
    sourceRunId: str = Field(pattern=RUN_ID_PATTERN)
    label: str | None = Field(default=None, max_length=80)
    chunk: int = Field(ge=0, le=50)
    events: list[ReplayEvent] = Field(max_length=200)


CampaignReplay = CampaignReplayChunk


class CampaignReplayInput(_Contract):
    """Input of run kind `campaign_replay` (openapi.campaign.yaml CampaignReplayInput)."""

    replayId: str = Field(pattern=REPLAY_ID_PATTERN)


# Internal models (data-model.md; not frozen contracts)


class PrecheckFinding(_Contract):
    """006 pre-check finding; 008 fills the optional rule-finding.v1 fields (all additive)."""

    ruleId: str
    severity: Severity
    field: str
    messageKey: str
    params: dict[str, Any] | None = None
    verified: bool | None = None
    ruleSeverity: Literal["BLOCKER", "MAJOR", "MINOR"] | None = None
    checkType: Literal["code", "text", "vision"] | None = None
    detector: Literal["deterministic", "llm", "vision", "notice"] | None = None
    evidence: dict[str, Any] | None = None
    suggestion: str | None = None
    fixHintKey: str | None = None
    fixHint: str | None = None
    fix: Literal["input", "rewrite", "post", "regenerate", "none"] | None = None
    target: Literal["user", "copywriter", "composer", "art_director", "none"] | None = None
    sourceCitations: list[str] | None = None
    packId: str | None = None
    packVersion: int | None = None
    confirmable: bool | None = None
    confirmReasonIds: list[str] | None = None
    confirmReasonsRequiringText: list[str] | None = None
    confirmation: dict[str, Any] | None = None
    fingerprint: str | None = None
    explanation: dict[str, Any] | None = None
    playbookCitations: list[dict[str, Any]] | None = None
    # Confirm reason ids that need free text (pack `requiresText`, plus `other`); never serialized.
    _text_reason_ids: frozenset[str] = PrivateAttr(default_factory=frozenset)


class ReferenceItem(_Contract):
    assetId: str
    role: Literal["product_cutout", "style", "store", "prop", "previous_candidate"]
    cutoutId: str | None = None


class ReferenceSet(_Internal):
    """References in send order."""

    items: list[ReferenceItem] = Field(default_factory=list)


class ColorMatch(_Contract):
    method: str = "reinhard_edge"
    ringPx: int = Field(ge=0)
    deltaECap: float = Field(ge=0)
    applied: bool


class CompositeRecord(_Contract):
    cutoutId: str
    box: list[int] = Field(min_length=4, max_length=4, description="x, y, w, h in pixels")
    scale: float
    featherPx: int = Field(ge=0)
    coreErodePx: int = Field(ge=0)
    shadowSource: Literal["model", "code", "none"]
    colorMatch: ColorMatch
    rawGenerationId: str | None = None
    # `planned`: shot spec box; `detected`: pasted over the product the engine painted itself.
    placementSource: Literal["planned", "detected"] | None = None
    detectScore: float | None = None
    erasedPx: int | None = Field(default=None, ge=0)


class Candidate(_Internal):
    """`campaign_candidate` document (data-model section 3), id `cand-...`."""

    id: str = Field(pattern=CANDIDATE_ID_PATTERN)
    type: Literal["campaign_candidate"] = "campaign_candidate"
    runId: str
    index: int = Field(ge=0, le=3)
    loop: int = Field(ge=0, le=2)
    stage: Literal["draft", "refine", "final"]
    shotSpec: ShotSpec | None = None
    promptHash: str | None = None
    references: list[ReferenceItem] = Field(default_factory=list)
    path: Literal["edit_mask", "edit_refs", "generate", "none"]
    generationId: str | None = None
    composite: CompositeRecord | None = None
    workingRef: str | None = None
    safety: Literal["pass", "needs_review", "blocked"] = "pass"
    verdicts: list[GuardianVerdict] = Field(default_factory=list)
    status: Literal["ready", "blocked", "discarded", "picked", "best", "final"] = "ready"
    chips: list[str] = Field(default_factory=list)


class CopyVariant(_Contract):
    headline: str
    caption: str
    cta: str
    hashtags: list[str] = Field(default_factory=list)
    placeholders: list[str] = Field(default_factory=list)


class CopyChecks(_Internal):
    bannedPhrases: list[str] = Field(default_factory=list)
    emDash: bool = False
    exclamations: int = 0
    words: int = 0
    emoji: int = 0
    factsFound: list[str] = Field(default_factory=list)


class Disclaimer(_Contract):
    """Exact disclaimer string; 008 adds the copy-rules.v1 requiredDisclaimer fields."""

    ruleId: str
    text: str
    lang: Language
    disclaimerId: str | None = None
    placement: Literal["footer", "caption", "on_image", "label"] | None = None
    alsoInCaption: bool | None = None
    ocrProfile: Literal["exact", "exact_ws", "exact_ws_punct"] | None = None
    packId: str | None = None
    packVersion: int | None = None
    supplement: bool | None = None
    channels: list[str] | None = None


class CopyPack(_Internal):
    """`campaign_copy` document (data-model section 4), id `cc-...`."""

    id: str = Field(pattern=COPY_ID_PATTERN)
    type: Literal["campaign_copy"] = "campaign_copy"
    runId: str
    candidateId: str | None = None
    languages: dict[Language, CopyVariant]
    register_: str | None = Field(default=None, alias="register")
    checks: CopyChecks = Field(default_factory=CopyChecks)
    rewrites: int = Field(default=0, ge=0, le=1)
    flags: list[str] = Field(default_factory=list)
    disclaimers: list[Disclaimer] = Field(default_factory=list)
    directives: list[dict[str, Any]] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)
    # 008: full rule-finding.v1 dicts of the copy stage (incl. INFO and playbookCitations), read
    # by the run rules view and standalone confirmations.
    ruleFindings: list[dict[str, Any]] = Field(default_factory=list)
