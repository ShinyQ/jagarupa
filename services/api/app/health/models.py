"""Response models (T014) matching `contracts/health/health-snapshot.v1.schema.json` and the reader
model of `eval-summary.v1.schema.json`.

Tenant shapes carry no tenant id; only `OperatorTenantRow` does. Field names are the wire names.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class _Out(BaseModel):
    model_config = ConfigDict(extra="forbid")


MetricId = Literal[
    "runs",
    "first_pass",
    "final",
    "avg_loops",
    "rubric",
    "slop",
    "fidelity",
    "refusal_rate",
    "safety_events",
    "cost_per_run",
    "cost_per_asset",
    "credits_available",
    "latency_p50",
    "latency_p95",
]
Unit = Literal["ratio", "count", "score", "loops", "usd", "idr", "ms", "credits"]
Severity = Literal["BLOCKER", "MAJOR", "MINOR", "INFO"]


class HealthQueryView(_Out):
    from_: str = Field(alias="from")
    to: str
    brandId: str | None
    channelId: str | None
    engineId: str | None

    model_config = ConfigDict(extra="forbid", populate_by_name=True)


class MetricValue(_Out):
    metricId: MetricId
    value: float | None
    n: int = Field(ge=0)
    previous: float | None
    delta: float | None
    unit: Unit
    smallN: bool
    target: float | None
    targetMet: bool | None


class SeriesPoint(_Out):
    date: str
    runs: int = Field(ge=0)
    firstPass: float | None
    final: float | None
    avgLoops: float | None
    rubric: float | None
    slop: float | None
    p50Ms: int | None
    p95Ms: int | None


class CountBy(_Out):
    key: str
    count: int = Field(ge=0)


class SlopBands(_Out):
    below60: int = 0
    band60to74: int = 0
    pass75: int = 0


class Fidelity(_Out):
    rate: float | None
    n: int
    excludedNonGenerated: int


class Refusals(_Out):
    count: int
    rate: float | None
    n: int
    inputGate: int
    precheck: int
    topRules: list[CountBy]


class Safety(_Out):
    total: int
    bySource: list[CountBy]
    bySeverity: list[CountBy]


class CostEstimate(_Out):
    comparedRuns: int
    excludedRuns: int
    meanDiffPct: float | None
    overrunShare: float | None


class Cost(_Out):
    runs: int
    perRunUsd: float | None
    perRunIdr: float | None
    perAssetUsd: float | None
    perAssetIdr: float | None
    totalUsd: float
    totalIdr: float
    fxMin: float | None
    fxMax: float | None
    incompleteRuns: int
    estimate: CostEstimate


class Credits(_Out):
    available: int
    reserved: int = Field(ge=0)
    consumed: int = Field(ge=0)
    refunded: int = Field(ge=0)
    granted: int = Field(ge=0)


class Latency(_Out):
    p50Ms: int | None
    p95Ms: int | None
    queueP50Ms: int | None
    n: int


class Value(_Out):
    kind: Literal["umkm_money_saved"] = "umkm_money_saved"
    idr: float | None
    assetsMade: int
    modelVersion: str


class TenantHealthSnapshot(_Out):
    query: HealthQueryView
    computedAt: str
    cached: bool
    definitionsVersion: str
    summary: list[MetricValue]
    series: list[SeriesPoint]
    slopBands: SlopBands
    fidelity: Fidelity
    refusals: Refusals
    safety: Safety
    cost: Cost
    credits: Credits
    latency: Latency
    value: Value
    truncated: bool


class FilterOption(_Out):
    id: str
    labelKey: str | None
    label: str | None
    archived: bool = False
    preview: bool = False


class HealthFilterOptions(_Out):
    brands: list[FilterOption]
    channels: list[FilterOption]
    engines: list[FilterOption]
    periodPresets: list[int]
    maxDays: int
    defaultDays: int


class EngineRow(_Out):
    engineId: str
    preview: bool
    runs: int
    images: int
    firstPass: float | None
    final: float | None
    slopMean: float | None
    renderP50Ms: int | None
    renderP95Ms: int | None
    costPerImageUsd: float | None
    costPerImageIdr: float | None
    costPerRunUsd: float | None
    costPerRunIdr: float | None
    fallbacks: int
    throttled: int
    safetyDiscards: int


class EngineBreakdown(_Out):
    query: HealthQueryView
    computedAt: str
    items: list[EngineRow]


class RuleRow(_Out):
    ruleId: str
    severity: Severity
    packId: str | None
    packVersions: list[int]
    occurrences: int
    runs: int
    fixedInPostShare: float | None
    confirmations: int
    previousOccurrences: int
    delta: int | None


class RulePage(_Out):
    query: HealthQueryView
    computedAt: str
    items: list[RuleRow]
    page: int = Field(ge=1)
    pageSize: int
    total: int


class RuleOccurrence(_Out):
    occurredAt: str
    runId: str
    brandId: str | None
    brandName: str | None
    channelId: str | None
    engineId: str | None
    stage: Literal["precheck", "in_loop", "final"]
    status: Literal["open", "fixed_in_post", "resolved", "confirmed"]
    severity: Severity
    composedAssetId: str | None
    auditRecordId: str | None


class OccurrencePage(_Out):
    query: HealthQueryView
    computedAt: str
    items: list[RuleOccurrence]
    page: int = Field(ge=1)
    pageSize: int
    total: int


SafetySource = Literal["image_content_safety", "guardian_safety", "input_gate"]


class SafetyEvent(_Out):
    occurredAt: str
    runId: str | None
    subjectId: str | None
    source: SafetySource
    severity: str


class SafetyEventPage(_Out):
    query: HealthQueryView
    computedAt: str
    items: list[SafetyEvent]
    page: int = Field(ge=1)
    pageSize: int
    total: int


class FinalCompliance(_Out):
    passed: int
    total: int


class SellerHealthCard(_Out):
    period: Literal["month", "30d"]
    computedAt: str
    creditsAvailable: int
    assetsMade: int
    finalCompliance: FinalCompliance
    moneySavedIdr: float | None
    modelVersion: str
    empty: bool


class EvalTargets(_Out):
    firstPass: float
    final: float
    avgLoopsMax: float
    rubricMin: float
    mustRefuse: float
    safetyMax: float
    kappaMin: float
    rawAgreementMin: float
    abWinMin: float
    latencyP50MaxMs: float


class EvalHistoryPoint(_Out):
    datasetVersion: str
    completedAt: str
    firstPass: float | None
    final: float | None


class EvalTile(_Out):
    latest: dict | None
    latestPartial: bool
    history: list[EvalHistoryPoint]
    targets: EvalTargets


class ExportHeader(_Out):
    key: str
    labelKey: str


class ExportSheet(_Out):
    sheetName: str
    headers: list[ExportHeader]
    rows: list[dict[str, str | float | int | None]]


class ExportDataset(_Out):
    fileBaseName: str = Field(pattern=r"^[a-z0-9-]{3,80}$")
    titleKey: str
    generatedAt: str
    scope: Literal["tenant", "platform"]
    labels: list[str]
    sheets: list[ExportSheet]


class BudgetStatus(_Out):
    name: str
    monthlyUsd: float
    mtdUsd: float
    mtdIdr: float
    forecastUsd: float
    pct: float
    thresholdState: Literal["ok", "warn50", "warn80", "over100"]


class EngineQuotaRow(_Out):
    engineId: str
    preview: bool
    requests: int
    peakRpm: int
    limitRpm: int | None
    throttledShare: float | None
    fallbacks: int
    queueP95Ms: int | None


class OperatorQueryView(_Out):
    from_: str = Field(alias="from")
    to: str
    engineId: str | None
    plan: str | None

    model_config = ConfigDict(extra="forbid", populate_by_name=True)


class OperatorHealthSnapshot(_Out):
    query: OperatorQueryView
    computedAt: str
    cached: bool
    definitionsVersion: str
    platform: list[MetricValue]
    budget: BudgetStatus
    engines: list[EngineQuotaRow]
    eval: EvalTile
    workbookAvailable: bool
    tenantsIncluded: int


class OperatorTenantRow(_Out):
    tenantId: str = Field(pattern=r"^t-")
    name: str
    plan: str
    runs: int
    creditsUsedMtd: int
    creditsAvailable: int
    quotaUsedPct: float | None
    mtdUsd: float
    mtdIdr: float
    budgetUsd: float | None
    costPerRunUsd: float | None
    finalCompliance: float | None
    safetyEvents: int
    lastActivityAt: str | None


class OperatorTenantPage(_Out):
    computedAt: str
    items: list[OperatorTenantRow]
    page: int = Field(ge=1)
    pageSize: int
    total: int


# Eval summary reader (016 writes, 013 reads): any 1.x, unknown properties ignored.


class _Reader(BaseModel):
    model_config = ConfigDict(extra="ignore")


class EvalMetrics(_Reader):
    briefs: int = Field(ge=0)
    firstPass: float | None = Field(ge=0, le=1)
    final: float | None = Field(ge=0, le=1)
    avgLoops: float | None
    rubricScore: float | None
    slopMean: float | None
    fidelityPassRate: float | None = Field(ge=0, le=1)
    mustRefuseCorrect: int = Field(ge=0)
    mustRefuseTotal: int = Field(ge=0)
    safetyViolations: int = Field(ge=0)
    latencyP50Ms: int | None
    latencyP95Ms: int | None
    costPerAssetUsd: float | None
    costPerAssetIdr: float | None


class EvalPerEngine(_Reader):
    engineId: str
    metrics: EvalMetrics


class EvalBriefCounts(_Reader):
    total: int = Field(ge=0)
    mustRefuse: int = Field(ge=0)


class EvalAgreement(_Reader):
    kappa: float | None
    rawAgreement: float | None = Field(ge=0, le=1)
    n: int = Field(ge=0)
    labelSource: Literal["judge", "human", "judge_and_human"]


class EvalAbTest(_Reader):
    winRate: float | None = Field(ge=0, le=1)
    ciLow: float | None = Field(ge=0, le=1)
    ciHigh: float | None = Field(ge=0, le=1)
    method: Literal["wilson95"]
    comparisons: int = Field(ge=0)
    raters: int = Field(ge=0)
    baseline: str


class EvalRedTeam(_Reader):
    asr: float | None = Field(ge=0, le=1)
    attempts: int = Field(ge=0)


class EvalSummary(_Reader):
    id: str = Field(pattern=r"^ev-[0-9A-Za-z_-]{6,60}$")
    type: Literal["eval_summary"]
    tenantId: Literal["_platform"]
    schemaVersion: str = Field(pattern=r"^1\.[0-9]+$")
    evalRunId: str
    datasetVersion: str = Field(pattern=r"^v[0-9]+$")
    goldenSetId: str
    status: Literal["complete", "partial", "failed"]
    startedAt: str
    completedAt: str
    codeVersion: str
    briefCounts: EvalBriefCounts
    metrics: EvalMetrics
    perEngine: list[EvalPerEngine]
    agreement: EvalAgreement
    abTest: EvalAbTest | None
    redTeam: EvalRedTeam | None
    reportUrl: str | None
