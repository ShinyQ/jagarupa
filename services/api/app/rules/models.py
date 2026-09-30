"""Pydantic models of the 008 rules contracts (`contracts/rules/*.schema.json`).

Pack JSON is validated against the frozen JSON Schemas first (`validate.py`); these models give the
engine typed access and are checked for field-set compatibility by the contract tests. Flat: every
model is a plain object with `extra="forbid"` like the schemas.
"""

from __future__ import annotations

from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

RULE_ID = r"^[A-Z][A-Z0-9]{1,9}(-[A-Z0-9]{1,10}){1,3}$"
PACK_ID = r"^[a-z]+/[a-z0-9-]{2,60}$"
SLUG = r"^[a-z][a-z0-9_]{2,40}$"
SOURCE_ID = r"^[a-z][a-z0-9-]{2,40}$"
MESSAGE_KEY = r"^rules\.[A-Za-z0-9_.-]{3,120}$"
FINGERPRINT = r"^[a-f0-9]{16,64}$"
DISCLAIMER_ID = r"^[A-Z]{2,5}-[0-9]{2}$"

Layer = Literal["global", "category", "tenant", "brand"]
PackSeverity = Literal["BLOCKER", "MAJOR", "MINOR"]
FindingSeverity = Literal["BLOCKER", "MAJOR", "MINOR", "INFO"]
Stage = Literal["precheck", "copy", "in_loop", "final"]
CheckType = Literal["code", "text", "vision"]
Evaluator = Literal[
    "lexicon",
    "brief_compare",
    "profile_halal",
    "profile_halal_mandatory",
    "profile_registration",
    "required_disclaimer",
    "llm_text",
    "vision",
    "delegated",
]
Fix = Literal["input", "rewrite", "post", "regenerate", "none"]
Target = Literal["user", "copywriter", "composer", "art_director", "none"]
Placement = Literal["footer", "caption", "on_image", "label"]
OcrProfile = Literal["exact", "exact_ws", "exact_ws_punct"]
SEVERITY_RANK: dict[str, int] = {"INFO": 0, "MINOR": 1, "MAJOR": 2, "BLOCKER": 3}


class _Flat(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)


# rules-pack.v1 ---------------------------------------------------------------------------------


class I18nText(_Flat):
    id: str = Field(min_length=1, max_length=400)
    en: str = Field(min_length=1, max_length=400)


class Source(_Flat):
    id: str = Field(pattern=SOURCE_ID)
    citation: str = Field(max_length=200)
    url: str | None = Field(default=None, max_length=300, pattern=r"^https://")
    status: Literal["verified", "secondary", "unverified", "house_rule"]


class Parameter(_Flat):
    type: Literal["percent", "number", "string", "date", "boolean"]
    number: float | None = None
    string: str | None = Field(default=None, max_length=200)
    boolean: bool | None = None
    effectiveFrom: date | None = None
    effectiveTo: date | None = None
    sourceId: str | None = Field(default=None, pattern=SOURCE_ID)


class Lexicon(_Flat):
    id: str = Field(pattern=SLUG)
    lang: Literal["id", "en", "any"]
    terms: list[str] = Field(min_length=1, max_length=300)
    patterns: list[str] | None = Field(default=None, max_length=30)
    exceptions: list[str] | None = Field(default=None, max_length=100)
    normalization: Literal["none", "basic", "slang_id"] = "basic"
    blocklist: Literal["none", "jr-id-terms", "jr-brand-banned"] = "none"


class Placeholder(_Flat):
    name: str = Field(pattern=r"^[a-z][a-z0-9_]{1,30}$")
    type: Literal["text", "url", "date", "int", "money", "percent"]
    from_: str = Field(alias="from", pattern=r"^(brief|pack|profile)\.[A-Za-z0-9_.]{2,80}$")


class Disclaimer(_Flat):
    id: str = Field(pattern=DISCLAIMER_ID)
    text: I18nText
    placeholders: list[Placeholder] | None = Field(default=None, max_length=8)
    placement: Placement
    alsoInCaption: bool = False
    ocrProfile: OcrProfile


class ConfirmReason(_Flat):
    id: str = Field(pattern=SLUG)
    label: I18nText
    requiresText: bool = False


class Conditions(_Flat):
    categories: list[str] | None = None
    channels: list[str] | None = None
    stages: list[Stage] | None = None
    briefFlags: (
        list[Literal["show_halal_mark", "show_registration", "ai_generated_pixels", "has_people"]]
        | None
    ) = None


class Explain(_Flat):
    seller: I18nText


class Rule(_Flat):
    id: str = Field(pattern=RULE_ID)
    title: I18nText
    topic: str | None = None
    sourceIds: list[str] = Field(min_length=1, max_length=5)
    severity: PackSeverity
    checkType: CheckType
    evaluator: Evaluator
    secondaryEvaluator: Literal["llm_text", "vision"] | None = None
    params: dict[str, Any]
    secondaryParams: dict[str, Any] | None = None
    explain: Explain
    fixHint: I18nText
    fix: Fix
    target: Target
    messageKey: str = Field(pattern=MESSAGE_KEY)
    verified: bool
    effectiveFrom: date
    effectiveTo: date | None = None
    noticeDays: int | None = Field(default=None, ge=0, le=180)
    conditions: Conditions | None = None
    confirmReasonIds: list[str] | None = None
    mapsTo: list[str] | None = None


class RuleExtension(_Flat):
    ruleId: str = Field(pattern=RULE_ID)
    raiseSeverityTo: Literal["BLOCKER", "MAJOR"] | None = None
    addTerms: list[str] | None = None
    removeExceptions: list[str] | None = None
    widenConditions: Conditions | None = None
    note: str | None = Field(default=None, max_length=200)


class Binding(_Flat):
    tenantId: str | None = Field(default=None, pattern=r"^t-[a-z0-9-]{3,60}$")
    brandId: str | None = Field(default=None, pattern=r"^b-[0-9A-Za-z]{10,40}$")


class Selection(_Flat):
    categories: list[str] | None = None


class SlopDefinitionRef(_Flat):
    schema_: Literal["slop-detector.v1"] = Field(alias="schema")
    file: str = Field(max_length=120)


class Pack(_Flat):
    schemaVersion: Literal[1]
    packId: str = Field(pattern=PACK_ID)
    version: int = Field(ge=1)
    layer: Layer
    kind: Literal["rules", "slop_definition"] = "rules"
    binding: Binding | None = None
    title: I18nText
    description: I18nText | None = None
    verified: bool
    checked: date
    effectiveFrom: date
    effectiveTo: date | None = None
    supersedes: list[str] | None = None
    changeNote: str | None = Field(default=None, max_length=300)
    selection: Selection | None = None
    sources: list[Source] = Field(min_length=1, max_length=40)
    parameters: dict[str, Parameter] | None = None
    lexicons: list[Lexicon] | None = None
    disclaimers: list[Disclaimer] | None = None
    confirmReasons: list[ConfirmReason] | None = None
    rules: list[Rule]
    ruleExtensions: list[RuleExtension] | None = None
    slopDefinitionRef: SlopDefinitionRef | None = None


# rule-finding.v1 -------------------------------------------------------------------------------


class Evidence(_Flat):
    quote: str | None = Field(default=None, max_length=160)
    start: int | None = Field(default=None, ge=0)
    end: int | None = Field(default=None, ge=0)
    expected: str | None = Field(default=None, max_length=300)
    found: str | None = Field(default=None, max_length=300)
    missingField: str | None = Field(default=None, max_length=80)
    region: list[float] | None = Field(default=None, min_length=4, max_length=4)


class SellerText(_Flat):
    id: str = Field(max_length=500)
    en: str = Field(max_length=500)


class Explanation(_Flat):
    seller: SellerText


class FindingConfirmation(_Flat):
    confirmationId: str = Field(pattern=r"^rc-[0-9A-Za-z]{10,40}$")
    status: Literal["final"]


class PlaybookCitation(_Flat):
    refId: str = Field(max_length=20)
    sourceFile: str = Field(pattern=r"^umkm/[a-z0-9-]{3,60}\.md$")
    section: str | None = Field(max_length=200)
    ruleIds: list[str] = Field(max_length=10)
    excerpt: str = Field(max_length=300)
    playbookVersion: str = Field(pattern=r"^pb-[0-9]{8}-[a-f0-9]{8}$")


class Finding(_Flat):
    """rule-finding.v1."""

    ruleId: str = Field(pattern=RULE_ID)
    severity: FindingSeverity
    ruleSeverity: PackSeverity | None = None
    field: str = Field(max_length=60)
    messageKey: str = Field(pattern=MESSAGE_KEY)
    params: dict[str, str | int | float | bool] | None = Field(default=None, max_length=8)
    checkType: CheckType
    detector: Literal["deterministic", "llm", "vision", "notice"]
    evidence: Evidence | None = None
    suggestion: str | None = Field(default=None, max_length=120)
    fixHintKey: str | None = Field(default=None, pattern=MESSAGE_KEY)
    fixHint: str | None = Field(default=None, max_length=300)
    fix: Fix
    target: Target
    sourceCitations: list[str] | None = Field(default=None, max_length=5)
    packId: str = Field(pattern=PACK_ID)
    packVersion: int = Field(ge=1)
    verified: bool
    confirmable: bool | None = None
    confirmReasonIds: list[str] | None = Field(default=None, max_length=9)
    confirmReasonsRequiringText: list[str] | None = Field(default=None, max_length=9)
    confirmation: FindingConfirmation | None = None
    fingerprint: str = Field(pattern=FINGERPRINT)
    explanation: Explanation
    playbookCitations: list[PlaybookCitation] | None = Field(default=None, max_length=3)


# copy-rules.v1 ---------------------------------------------------------------------------------


class PackVersionRef(_Flat):
    packId: str = Field(max_length=80)
    version: int = Field(ge=1)


class RequiredDisclaimer(_Flat):
    ruleId: str = Field(pattern=RULE_ID)
    disclaimerId: str = Field(pattern=DISCLAIMER_ID)
    lang: Literal["id", "en"]
    supplement: bool | None = None
    text: str = Field(min_length=1, max_length=400)
    placement: Placement
    alsoInCaption: bool | None = None
    channels: list[str] | None = None
    ocrProfile: OcrProfile
    packId: str = Field(pattern=PACK_ID)
    packVersion: int = Field(ge=1)


class Directive(_Flat):
    type: Literal["halal_mark", "registration_text", "ai_label"]
    ruleId: str = Field(pattern=RULE_ID)
    skuClusterId: str | None = Field(default=None, max_length=60)
    certId: str | None = Field(default=None, pattern=r"^hc-[0-9A-Za-z]{10,40}$")
    validUntil: date | None = None
    assetRef: Literal["halal_mark_official"] | None = None
    text: str | None = Field(default=None, max_length=80)
    channels: list[str] | None = None


class RuleResult(_Flat):
    ruleId: str = Field(pattern=RULE_ID)
    status: Literal["pass", "fail", "not_applicable", "not_evaluated", "delegated"]
    owner: Literal["003", "007", "009"] | None = None
    reason: (
        Literal[
            "llm_unavailable",
            "pack_unresolved",
            "stage_not_applicable",
            "inactive_date",
            "missing_input",
        ]
        | None
    ) = None


class VisionRule(_Flat):
    ruleId: str = Field(pattern=RULE_ID)
    severity: PackSeverity
    instruction: str = Field(max_length=600)
    stages: list[Literal["in_loop", "final"]] = Field(min_length=1)
    referenceAsset: Literal["none", "halal_mark_official"] | None = None
    fix: Literal["post", "regenerate", "rewrite", "none"] | None = None
    messageKey: str = Field(pattern=MESSAGE_KEY)
    verified: bool
    packId: str = Field(pattern=PACK_ID)
    packVersion: int = Field(ge=1)


class GenerationConstraint(_Flat):
    ruleId: str = Field(pattern=RULE_ID)
    text: str = Field(max_length=200)


class BannedList(_Flat):
    lexiconId: str = Field(pattern=SLUG)
    lang: Literal["id", "en", "any"]
    ruleId: str = Field(pattern=RULE_ID)


class LlmStatus(_Flat):
    status: Literal["ran", "skipped_blocker", "skipped_stage", "unavailable"]
    deployment: Literal["chat", "chat-fallback"] | None = None
    droppedFindings: int | None = Field(default=None, ge=0)


class PlaybookStatus(_Flat):
    status: Literal["ok", "reused", "degraded", "disabled", "skipped"]
    mode: Literal["minimal", "ga_minimal", "none"] | None = None
    playbookVersion: str | None = Field(default=None, pattern=r"^pb-[0-9]{8}-[a-f0-9]{8}$")
    citationCount: int = Field(ge=0)
    droppedForSafety: int | None = Field(default=None, ge=0)


class CopyRulesDoc(_Flat):
    """copy-rules.v1 (return shape of `copy_checks` and `text_checks`)."""

    schemaVersion: Literal[1] = 1
    stage: Stage
    rulesFingerprint: str = Field(pattern=FINGERPRINT)
    packVersions: list[PackVersionRef] = Field(max_length=40)
    findings: list[Finding] = Field(max_length=60)
    requiredDisclaimers: list[RequiredDisclaimer] = Field(max_length=24)
    directives: list[Directive] = Field(max_length=20)
    ruleResults: list[RuleResult] = Field(max_length=120)
    visionRules: list[VisionRule] | None = Field(default=None, max_length=30)
    generationConstraints: list[GenerationConstraint] | None = Field(default=None, max_length=20)
    bannedLists: list[BannedList] | None = Field(default=None, max_length=30)
    llm: LlmStatus | None = None
    adviceLabel: bool | None = None
    playbook: PlaybookStatus | None = None


# rule-confirmation.v1 and rules-llm-judgment.v1 ------------------------------------------------


class Confirmation(_Flat):
    schemaVersion: Literal[1] = 1
    confirmationId: str = Field(pattern=r"^rc-[0-9A-Za-z]{10,40}$")
    runId: str = Field(pattern=r"^r-[0-9A-Za-z]{10,40}$")
    stage: Stage
    ruleId: str = Field(pattern=RULE_ID)
    packId: str = Field(pattern=PACK_ID)
    packVersion: int = Field(ge=1)
    severity: Literal["MAJOR"]
    findingFingerprint: str = Field(pattern=FINGERPRINT)
    reasonId: str = Field(pattern=SLUG)
    reasonText: str | None = Field(default=None, min_length=10, max_length=300)
    confirmedBy: str = Field(max_length=80)
    confirmedRole: Literal["owner"]
    confirmedAt: str
    status: Literal["final"]
    verified: bool | None = None


class LlmFinding(_Flat):
    ruleId: str
    field: str
    quote: str
    rationale: str
    confidence: Literal["low", "medium", "high"]


class LlmJudgment(_Flat):
    findings: list[LlmFinding] = Field(max_length=20)
