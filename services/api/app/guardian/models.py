"""Guardian models (T012). The verdict itself is the 006 `GuardianVerdict` extended with the
additive 007 fields (`app.campaign.models`); this module adds the 007-owned contracts in
`contracts/guardian/`: vision judgment (strict structured output), composed-asset input (from
009), calibration file, Slop Detector definition, gate catalog and the report projection."""

from __future__ import annotations

import datetime as dt
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.campaign.models import (
    MESSAGE_KEY_PATTERN,
    RULE_ID_PATTERN,
    SLUG_PATTERN,
    VERDICT_ID_PATTERN,
    CalibrationInfo,
    CriterionScore,
    Finding,
    FixRoute,
    GateResult,
    GuardianVerdict,
    JudgeInfo,
    PhaseInfo,
    SafetyInfo,
    ShotSpecField,
    SlopInfo,
)
from app.rules.models import PlaybookCitation

RuleId = Annotated[str, Field(pattern=RULE_ID_PATTERN)]
Unit = Annotated[float, Field(ge=0, le=1)]
Region = Annotated[list[Unit], Field(min_length=4, max_length=4)]
Stage = Literal["in_loop", "final"]
Condition = Literal[
    "product_present", "people_present", "copy_present", "layout_present", "generative_channel"
]
SeverityT = Literal["BLOCKER", "MAJOR", "MINOR", "INFO"]
TargetAgent = Literal["art_director", "copywriter", "composer", "none"]
Method = Literal["code", "text", "vision"]

__all__ = [
    "CalibrationFile",
    "CalibrationInfo",
    "ComposedAssetInput",
    "CriterionScore",
    "Finding",
    "GateCatalog",
    "GateResult",
    "GuardianReport",
    "GuardianVerdict",
    "JudgeInfo",
    "PhaseInfo",
    "SafetyInfo",
    "SlopDefinition",
    "SlopInfo",
    "VisionJudgment",
]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True, serialize_by_alias=True)


# vision-judgment.v1 (strict structured output: every property required, no combinators)


class VisionCriterion(_Strict):
    criterionId: str = Field(max_length=41)
    rubric: Literal["brand", "slop"]
    score: int = Field(ge=0, le=5)
    note: str = Field(max_length=200)


class VisionFinding(_Strict):
    ruleId: str = Field(max_length=40)
    severity: SeverityT
    region: Region
    evidence: str = Field(max_length=300)
    fix: FixRoute
    fixHint: str = Field(max_length=300)
    shotSpecFields: list[ShotSpecField] = Field(max_length=11)


class VisibleText(_Strict):
    text: str = Field(max_length=120)
    region: Region


class VisionJudgment(_Strict):
    criteria: list[VisionCriterion] = Field(max_length=20)
    findings: list[VisionFinding] = Field(max_length=30)
    visibleText: list[VisibleText] = Field(max_length=20)


# composed-asset-input.v1 (009 Composer output consumed by the final gate)

CopyRole = Literal["headline", "subhead", "price", "cta", "footer", "disclaimer", "badge", "other"]
LayoutRole = Literal[
    "headline",
    "subhead",
    "price",
    "cta",
    "footer",
    "disclaimer",
    "badge",
    "halal_mark",
    "logo",
    "product",
    "other",
]


class ApprovedCopy(_Strict):
    role: CopyRole
    text: str = Field(max_length=600)


class RequiredDisclaimer(_Strict):
    ruleId: RuleId
    text: str = Field(max_length=600)


class LayoutItem(_Strict):
    role: LayoutRole
    box: Region
    text: str | None = Field(default=None, max_length=600)
    fontPx: float | None = Field(default=None, ge=1, le=2000)
    contrast: float | None = Field(default=None, ge=1, le=21)


class ProductPlacement(_Strict):
    skuClusterId: str = Field(max_length=60)
    box: Region
    cutoutRef: str = Field(max_length=512)
    maskRef: str | None = Field(default=None, max_length=512)
    gradeRecipeId: str | None = Field(default=None, max_length=60)


class GradeRecipe(_Strict):
    presetId: str | None = Field(default=None, max_length=60)
    lut: str | None = Field(default=None, max_length=60)
    saturation: float | None = Field(default=None, ge=-1, le=1)
    grain: float | None = Field(default=None, ge=0, le=10)
    vignette: float | None = Field(default=None, ge=0, le=1)


class ComposedSafety(_Strict):
    worstSeverity: Literal[0, 2, 4, 6]
    categories: dict[str, Literal[0, 2, 4, 6]] | None = Field(default=None, max_length=4)
    analyzedAt: str | None = None


class ComposedAssetInput(_Strict):
    schemaVersion: Literal[1]
    composedAssetId: str = Field(pattern=r"^ca-[0-9A-Za-z]{10,40}$")
    candidateId: str = Field(pattern=r"^cand-[0-9A-Za-z]{10,40}$")
    channelId: str = Field(max_length=60)
    width: int = Field(ge=50, le=8000)
    height: int = Field(ge=50, le=8000)
    assetRef: str = Field(max_length=512)
    approvedCopy: list[ApprovedCopy] = Field(max_length=20)
    requiredDisclaimers: list[RequiredDisclaimer] = Field(max_length=12)
    layout: list[LayoutItem] = Field(max_length=30)
    logoBox: Region | None = None
    productPlacements: list[ProductPlacement] = Field(max_length=1)
    gradeRecipe: GradeRecipe | None = None
    safety: ComposedSafety | None = None
    postFixesApplied: list[RuleId] | None = Field(default=None, max_length=30)


# guardian-calibration.v1

Thresholds = dict[str, float]


class CalibrationProvenance(_Strict):
    setId: str | None = Field(default=None, max_length=80)
    date: dt.date | None = None
    operator: str | None = Field(default=None, max_length=80)
    reportRef: str | None = Field(default=None, max_length=512)


class JudgeCalibration(_Strict):
    borderlineMargin: int = Field(ge=0, le=20)


class OcrCalibration(_Strict):
    minConfidence: float = Field(ge=0, le=1)
    minLength: int = Field(ge=1, le=5)
    strayRatio: float = Field(ge=0, le=1)
    disclaimerRatio: float = Field(ge=0, le=1)


class EngineCalibration(_Strict):
    checks: dict[str, Thresholds]


class CalibrationFile(_Strict):
    version: str = Field(pattern=r"^[0-9]+\.[0-9]+\.[0-9]+$")
    status: Literal["uncalibrated", "calibrated"]
    provenance: CalibrationProvenance | None = None
    judge: JudgeCalibration
    ocr: OcrCalibration
    checks: dict[str, Thresholds]
    engines: dict[str, EngineCalibration] | None = None


# slop-detector.v1


class SlopScale(_Strict):
    min: Literal[0]
    max: Literal[5]


class SlopScoring(_Strict):
    scale: SlopScale
    formula: Literal["sum(weight * score / 5)"]
    pass_threshold: int = Field(ge=50, le=100)
    refine_band: list[int] = Field(min_length=2, max_length=2)
    min_criterion_ratio: float = Field(ge=0, le=1)


class SlopCriterion(_Strict):
    id: str = Field(pattern=SLUG_PATTERN)
    weight: int = Field(ge=0, le=100)
    method: list[Method] = Field(min_length=1)
    checks: list[RuleId] = Field(max_length=12)
    stages: list[Stage] = Field(min_length=1, max_length=2)
    scoring_guide: dict[Literal["5", "3", "0"], str] | None = None


class SlopCheck(_Strict):
    id: RuleId
    method: Method
    stages: list[Stage] = Field(min_length=1, max_length=2)
    conditions: list[Condition] | None = Field(default=None, max_length=5)
    check: str = Field(max_length=300)
    metric: str | None = Field(default=None, max_length=300)
    threshold_ref: str | None = Field(default=None, max_length=80)
    severity: SeverityT
    fix: FixRoute
    target_agent: TargetAgent
    fix_hint_key: str | None = Field(default=None, pattern=MESSAGE_KEY_PATTERN)
    gates: list[RuleId] | None = Field(default=None, max_length=4)
    applies: bool | None = None


class SlopGate(_Strict):
    id: RuleId
    method: str = Field(pattern=r"^(code|text|vision)(\+(code|text|vision))*$")
    checks: list[RuleId] = Field(min_length=1, max_length=6)
    fix: FixRoute
    links: list[RuleId] | None = Field(default=None, max_length=4)


class SlopDefinition(_Strict):
    id: Literal["slop-detector"]
    version: str = Field(pattern=r"^[0-9]+\.[0-9]+\.[0-9]+$")
    effective_date: dt.date
    scoring: SlopScoring
    evaluation_order: list[Literal["code", "text", "vision"]] = Field(min_length=3, max_length=3)
    criteria: list[SlopCriterion] = Field(min_length=1, max_length=12)
    checks: list[SlopCheck] = Field(min_length=1, max_length=60)
    hard_gates: list[SlopGate] = Field(min_length=1, max_length=10)
    banned_phrases_ref: str | None = Field(default=None, max_length=120)

    def check(self, check_id: str) -> SlopCheck | None:
        return next((c for c in self.checks if c.id == check_id), None)


# guardian-gates.v1


class GateSpec(_Strict):
    id: RuleId
    evaluator: Literal["code", "rules_hook", "vision", "delegated"]
    checks: list[RuleId] | None = Field(default=None, max_length=6)
    stages: list[Stage] = Field(min_length=1, max_length=2)
    conditions: list[Condition] | None = Field(default=None, max_length=5)
    owner: Literal["003", "008", "009", "010"] | None = None
    fix: FixRoute | None = None


class GateCatalog(_Strict):
    version: str = Field(pattern=r"^[0-9]+\.[0-9]+\.[0-9]+$")
    criteriaStages: dict[str, list[Stage]]
    gates: list[GateSpec] = Field(max_length=120)

    def gate(self, gate_id: str) -> GateSpec | None:
        return next((g for g in self.gates if g.id == gate_id), None)


# guardian-report.v1


class ReportSummary(_Strict):
    finalVerdict: Literal["pass", "refine", "fail", "not_evaluated"]
    loopsUsed: int = Field(ge=0, le=3)
    recomposed: bool | None = None
    escalations: int | None = Field(default=None, ge=0)
    calibrationStatus: Literal["uncalibrated", "calibrated"] | None = None


class ReportFinding(_Strict):
    ruleId: RuleId
    checkId: RuleId | None = None
    severity: SeverityT
    fix: FixRoute
    targetAgent: TargetAgent
    messageKey: str = Field(max_length=128, pattern=MESSAGE_KEY_PATTERN)
    params: dict[str, str | int | float | bool] | None = Field(default=None, max_length=8)
    region: Region | None = None
    evidence: str | None = Field(default=None, max_length=300)
    evidenceRef: str | None = Field(default=None, max_length=512)
    gate: Literal["brand", "slop", "safety", "channel"] | None = None
    method: Method | None = None
    criterionId: str | None = Field(default=None, pattern=SLUG_PATTERN)
    needsReview: bool | None = None
    status: Literal["open", "fixed_in_post", "resolved"]
    verified: bool | None = None
    group: Literal["fixed", "remade", "check"] | None = None
    playbookCitations: list[PlaybookCitation] | None = Field(default=None, max_length=3)


class ReportPack(_Strict):
    packId: str = Field(max_length=80)
    version: int = Field(ge=1)


class ReportVersions(_Strict):
    rubricId: str | None = Field(default=None, max_length=80)
    rubricVersion: str | None = Field(default=None, max_length=20)
    slopVersion: str | None = Field(default=None, max_length=20)
    calibrationVersion: str | None = Field(default=None, max_length=20)
    gatesVersion: str | None = Field(default=None, max_length=20)
    packs: list[ReportPack] | None = Field(default=None, max_length=30)


Route = Literal[
    "copywriter",
    "art_director",
    "copywriter_post",
    "best_candidate",
    "composer_recompose",
    "finish",
]


class ReportVerdict(_Strict):
    verdictId: str = Field(pattern=VERDICT_ID_PATTERN)
    subjectId: str = Field(max_length=60)
    candidateId: str | None = Field(default=None, pattern=r"^cand-[0-9A-Za-z]{10,40}$")
    stage: Stage
    loop: int = Field(ge=0, le=2)
    attempt: int = Field(ge=1, le=2)
    channelId: str | None = Field(default=None, max_length=60)
    verdict: Literal["pass", "refine", "fail", "not_evaluated"]
    score: int | None = Field(default=None, ge=0, le=100)
    rawScore: int | None = Field(default=None, ge=0, le=100)
    slopScore: int | None = Field(default=None, ge=0, le=100)
    slopBand: Literal["pass", "refine", "fail"] | None = None
    judge: Literal["first_pass", "final", "code_only", "none"]
    borderline: bool | None = None
    route: Route | None = None
    criteria: list[CriterionScore] | None = Field(default=None, max_length=24)
    hardGates: list[GateResult] | None = Field(default=None, max_length=80)
    findings: list[ReportFinding] = Field(max_length=50)
    judges: list[JudgeInfo] | None = Field(default=None, max_length=2)
    versions: ReportVersions | None = None
    overviewRef: str | None = Field(default=None, max_length=512)
    createdAt: str | None = None


class FidelityRow(_Strict):
    verdictId: str = Field(pattern=VERDICT_ID_PATTERN)
    skuClusterId: str | None = Field(default=None, max_length=60)
    outcome: Literal["same", "fixed_in_post", "different", "not_applicable"]
    origRef: str | None = Field(default=None, max_length=512)
    candRef: str | None = Field(default=None, max_length=512)
    phashDistance: int | None = Field(default=None, ge=0, le=64)
    ssim: float | None = Field(default=None, ge=-1, le=1)
    deltaE: float | None = Field(default=None, ge=0)
    cosine: float | None = Field(default=None, ge=-1, le=1)
    labelRatio: float | None = Field(default=None, ge=0, le=1)


class GuardianReport(_Strict):
    runId: str = Field(max_length=40)
    summary: ReportSummary | None = None
    verdicts: list[ReportVerdict] = Field(max_length=20)
    fidelity: list[FidelityRow] = Field(max_length=2)


class EvidenceLink(_Strict):
    url: str
    expiresAt: str
