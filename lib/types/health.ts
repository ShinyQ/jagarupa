/**
 * Brand health response shapes (013), hand-written to mirror
 * `contracts/health/health-snapshot.v1.schema.json` and
 * `contracts/health/eval-summary.v1.schema.json`. Tenant shapes carry no
 * tenant id; only `OperatorTenantRow` does.
 */

/** Id patterns from `specs/013-brand-health-dashboard/contracts/openapi.health.yaml`. */
export const HEALTH_BRAND_ID_PATTERN = /^b-[0-9A-Za-z]{10,40}$/;
export const HEALTH_CHANNEL_ID_PATTERN = /^[a-z0-9_]{2,40}$/;
export const HEALTH_ENGINE_ID_PATTERN = /^[A-Za-z0-9._-]{2,60}$/;
export const HEALTH_PLAN_PATTERN = /^[a-z0-9_-]{2,30}$/;
export const HEALTH_RULE_ID_PATTERN =
  /^[A-Z][A-Z0-9]{1,9}(-[A-Z0-9]{1,10}){1,3}$/;
export const HEALTH_DATE_PATTERN = /^\d{4}-\d{2}-\d{2}$/;

export const HEALTH_PAGE_SIZES = [20, 50, 100] as const;
export type HealthPageSize = (typeof HEALTH_PAGE_SIZES)[number];
export const HEALTH_DEFAULT_PAGE_SIZE: HealthPageSize = 20;

export const HEALTH_PERIOD_PRESETS = [7, 30, 90] as const;
export const HEALTH_DEFAULT_DAYS = 30;
export const HEALTH_MAX_DAYS = 90;
export const HEALTH_SMALL_N = 5;

export type ExportFormat = "csv" | "xlsx" | "pdf";
export const EXPORT_FORMATS: readonly ExportFormat[] = ["csv", "xlsx", "pdf"];

export type SellerCardPeriod = "month" | "30d";

export type HealthSeverity = "BLOCKER" | "MAJOR" | "MINOR" | "INFO";

/** Filters sent to the tenant health paths (tenant identity comes from the session only). */
export type HealthFilters = {
  from: string | null;
  to: string | null;
  brandId: string | null;
  channelId: string | null;
  engineId: string | null;
};

export type HealthQuery = {
  from: string;
  to: string;
  brandId: string | null;
  channelId: string | null;
  engineId: string | null;
};

export type HealthMetricId =
  | "runs"
  | "first_pass"
  | "final"
  | "avg_loops"
  | "rubric"
  | "slop"
  | "fidelity"
  | "refusal_rate"
  | "safety_events"
  | "cost_per_run"
  | "cost_per_asset"
  | "credits_available"
  | "latency_p50"
  | "latency_p95";

export type HealthMetricUnit =
  | "ratio"
  | "count"
  | "score"
  | "loops"
  | "usd"
  | "idr"
  | "ms"
  | "credits";

export type MetricValue = {
  metricId: HealthMetricId;
  value: number | null;
  n: number;
  previous: number | null;
  delta: number | null;
  unit: HealthMetricUnit;
  smallN: boolean;
  target: number | null;
  targetMet: boolean | null;
};

export type SeriesPoint = {
  date: string;
  runs: number;
  firstPass: number | null;
  final: number | null;
  avgLoops: number | null;
  rubric: number | null;
  slop: number | null;
  p50Ms: number | null;
  p95Ms: number | null;
};

export type CountBy = { key: string; count: number };

export type SlopBands = { below60: number; band60to74: number; pass75: number };

export type FidelitySection = {
  rate: number | null;
  n: number;
  excludedNonGenerated: number;
};

export type RefusalsSection = {
  count: number;
  rate: number | null;
  n: number;
  inputGate: number;
  precheck: number;
  topRules: CountBy[];
};

export type SafetySection = {
  total: number;
  bySource: CountBy[];
  bySeverity: CountBy[];
};

export type CostEstimate = {
  comparedRuns: number;
  excludedRuns: number;
  meanDiffPct: number | null;
  overrunShare: number | null;
};

export type CostSection = {
  runs: number;
  perRunUsd: number | null;
  perRunIdr: number | null;
  perAssetUsd: number | null;
  perAssetIdr: number | null;
  totalUsd: number;
  totalIdr: number;
  fxMin: number | null;
  fxMax: number | null;
  incompleteRuns: number;
  estimate: CostEstimate;
};

export type CreditsSection = {
  available: number;
  reserved: number;
  consumed: number;
  refunded: number;
  granted: number;
};

export type LatencySection = {
  p50Ms: number | null;
  p95Ms: number | null;
  queueP50Ms: number | null;
  n: number;
};

export type ValueSection = {
  kind: "umkm_money_saved";
  idr: number | null;
  assetsMade: number;
  modelVersion: string;
};

export type TenantHealthSnapshot = {
  query: HealthQuery;
  computedAt: string;
  cached: boolean;
  definitionsVersion: string;
  summary: MetricValue[];
  series: SeriesPoint[];
  slopBands: SlopBands;
  fidelity: FidelitySection;
  refusals: RefusalsSection;
  safety: SafetySection;
  cost: CostSection;
  credits: CreditsSection;
  latency: LatencySection;
  value: ValueSection;
  truncated: boolean;
};

export type FilterOption = {
  id: string;
  labelKey: string | null;
  label: string | null;
  archived: boolean;
  preview: boolean;
};

export type HealthFilterOptions = {
  brands: FilterOption[];
  channels: FilterOption[];
  engines: FilterOption[];
  periodPresets: number[];
  maxDays: number;
  defaultDays: number;
};

export type EngineRow = {
  engineId: string;
  preview: boolean;
  runs: number;
  images: number;
  firstPass: number | null;
  final: number | null;
  slopMean: number | null;
  renderP50Ms: number | null;
  renderP95Ms: number | null;
  costPerImageUsd: number | null;
  costPerImageIdr: number | null;
  costPerRunUsd: number | null;
  costPerRunIdr: number | null;
  fallbacks: number;
  throttled: number;
  safetyDiscards: number;
};

export type EngineBreakdown = {
  query: HealthQuery;
  computedAt: string;
  items: EngineRow[];
};

export type RuleRow = {
  ruleId: string;
  severity: HealthSeverity;
  packId: string | null;
  packVersions: number[];
  occurrences: number;
  runs: number;
  fixedInPostShare: number | null;
  confirmations: number;
  previousOccurrences: number;
  delta: number | null;
};

export type RulePage = {
  query: HealthQuery;
  computedAt: string;
  items: RuleRow[];
  page: number;
  pageSize: number;
  total: number;
};

export type OccurrenceStage = "precheck" | "in_loop" | "final";
export type OccurrenceStatus =
  | "open"
  | "fixed_in_post"
  | "resolved"
  | "confirmed";

export type RuleOccurrence = {
  occurredAt: string;
  runId: string;
  brandId: string | null;
  brandName: string | null;
  channelId: string | null;
  engineId: string | null;
  stage: OccurrenceStage;
  status: OccurrenceStatus;
  severity: HealthSeverity;
  composedAssetId: string | null;
  auditRecordId: string | null;
};

export type OccurrencePage = {
  query: HealthQuery;
  computedAt: string;
  items: RuleOccurrence[];
  page: number;
  pageSize: number;
  total: number;
};

export const SAFETY_SOURCES = [
  "image_content_safety",
  "guardian_safety",
  "input_gate",
] as const;
export type SafetySource = (typeof SAFETY_SOURCES)[number];
/** Guardian severity or a Content Safety level (0 to 7). */
export const HEALTH_SAFETY_SEVERITY_PATTERN =
  /^(BLOCKER|MAJOR|MINOR|INFO|[0-7])$/;

export type SafetyEventFilters = {
  source: SafetySource | null;
  severity: string | null;
};

/** One deduplicated safety event (FR-018); `runId` is null for input gate refusals. */
export type SafetyEvent = {
  occurredAt: string;
  runId: string | null;
  subjectId: string | null;
  source: SafetySource;
  severity: string;
};

export type SafetyEventPage = {
  query: HealthQuery;
  computedAt: string;
  items: SafetyEvent[];
  page: number;
  pageSize: number;
  total: number;
};

export type SellerHealthCard = {
  period: SellerCardPeriod;
  computedAt: string;
  creditsAvailable: number;
  assetsMade: number;
  finalCompliance: { passed: number; total: number };
  moneySavedIdr: number | null;
  modelVersion: string;
  empty: boolean;
};

/* ----------------------------- Eval (016) ----------------------------- */

export type EvalMetrics = {
  briefs: number;
  firstPass: number | null;
  final: number | null;
  avgLoops: number | null;
  rubricScore: number | null;
  slopMean: number | null;
  fidelityPassRate: number | null;
  mustRefuseCorrect: number;
  mustRefuseTotal: number;
  safetyViolations: number;
  latencyP50Ms: number | null;
  latencyP95Ms: number | null;
  costPerAssetUsd: number | null;
  costPerAssetIdr: number | null;
};

export type EvalSummary = {
  id: string;
  type: "eval_summary";
  tenantId: "_platform";
  schemaVersion: string;
  evalRunId: string;
  datasetVersion: string;
  goldenSetId: string;
  status: "complete" | "partial" | "failed";
  startedAt: string;
  completedAt: string;
  codeVersion: string;
  briefCounts: { total: number; mustRefuse: number };
  metrics: EvalMetrics;
  perEngine: { engineId: string; metrics: EvalMetrics }[];
  agreement: {
    kappa: number | null;
    rawAgreement: number | null;
    n: number;
    labelSource: "judge" | "human" | "judge_and_human";
  };
  abTest: {
    winRate: number | null;
    ciLow: number | null;
    ciHigh: number | null;
    method: "wilson95";
    comparisons: number;
    raters: number;
    baseline: string;
  } | null;
  redTeam: { asr: number | null; attempts: number } | null;
  /** Operators only; the api removes it for tenant callers. */
  reportUrl?: string | null;
};

export type EvalTargets = {
  firstPass: number;
  final: number;
  avgLoopsMax: number;
  rubricMin: number;
  mustRefuse: number;
  safetyMax: number;
  kappaMin: number;
  rawAgreementMin: number;
  abWinMin: number;
  latencyP50MaxMs: number;
};

export type EvalHistoryPoint = {
  datasetVersion: string;
  completedAt: string;
  firstPass: number | null;
  final: number | null;
};

export type EvalTile = {
  latest: EvalSummary | null;
  latestPartial: boolean;
  history: EvalHistoryPoint[];
  targets: EvalTargets;
};

/* ------------------------------- Export ------------------------------- */

export type ExportCell = string | number | null;

export type ExportHeader = { key: string; labelKey: string };

export type ExportSheet = {
  sheetName: string;
  headers: ExportHeader[];
  rows: Record<string, ExportCell>[];
};

export type ExportDataset = {
  fileBaseName: string;
  titleKey: string;
  generatedAt: string;
  scope: "tenant" | "platform";
  labels: string[];
  sheets: ExportSheet[];
};

/* ------------------------------ Operator ------------------------------ */

export type OpsFilters = {
  from: string | null;
  to: string | null;
  plan: string | null;
  engineId: string | null;
};

export const OPS_TENANT_SORTS = [
  "mtdUsd",
  "runs",
  "finalCompliance",
  "safetyEvents",
  "lastActivityAt",
] as const;
export type OpsTenantSort = (typeof OPS_TENANT_SORTS)[number];

export type BudgetThresholdState = "ok" | "warn50" | "warn80" | "over100";

export type BudgetStatus = {
  name: string;
  monthlyUsd: number;
  mtdUsd: number;
  mtdIdr: number;
  forecastUsd: number;
  pct: number;
  thresholdState: BudgetThresholdState;
};

export type EngineQuotaRow = {
  engineId: string;
  preview: boolean;
  requests: number;
  peakRpm: number;
  limitRpm: number | null;
  throttledShare: number | null;
  fallbacks: number;
  queueP95Ms: number | null;
};

export type OperatorHealthSnapshot = {
  query: {
    from: string;
    to: string;
    engineId: string | null;
    plan: string | null;
  };
  computedAt: string;
  cached: boolean;
  definitionsVersion: string;
  platform: MetricValue[];
  budget: BudgetStatus;
  engines: EngineQuotaRow[];
  eval: EvalTile;
  workbookAvailable: boolean;
  tenantsIncluded: number;
};

export type OperatorTenantRow = {
  tenantId: string;
  name: string;
  plan: string;
  runs: number;
  creditsUsedMtd: number;
  creditsAvailable: number;
  quotaUsedPct: number | null;
  mtdUsd: number;
  mtdIdr: number;
  budgetUsd: number | null;
  costPerRunUsd: number | null;
  finalCompliance: number | null;
  safetyEvents: number;
  lastActivityAt: string | null;
};

export type OperatorTenantPage = {
  computedAt: string;
  items: OperatorTenantRow[];
  page: number;
  pageSize: number;
  total: number;
};
