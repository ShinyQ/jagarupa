/**
 * 016 eval, study, calibration and trace payloads, hand-written from
 * specs/016-eval-and-observability/contracts/openapi.eval.yaml and the
 * eval-run, eval-result, preference-study and calibration-set v1 schemas.
 * Replace with `lib/api-client/generated/schema.d.ts` once regenerated.
 */

export const EVAL_RUN_ID_PATTERN = /^[0-9A-Za-z_-]{6,60}$/;
export const STUDY_ID_PATTERN = /^[0-9A-Za-z_-]{3,80}$/;
export const RATER_ID_PATTERN = /^r-[0-9a-z]{8}$/;
export const STUDY_BRIEF_ID_PATTERN = /^GB-[0-9]{2}$/;
export const STUDY_TOKEN_PATTERN = /^[A-Za-z0-9_-]{43}$/;
export const CALIBRATION_SET_ID_PATTERN = /^[a-z0-9-]{3,40}$/;
export const CALIBRATION_IMAGE_ID_PATTERN = /^ci-[0-9a-z]{10}$/;
export const RESULT_ID_PATTERN = /^[0-9A-Za-z_.:-]{3,160}$/;
export const TRACE_RUN_ID_PATTERN = /^r-[0-9A-Za-z]{10,40}$/;
export const GATE_ID_PATTERN = /^[A-Z][A-Z0-9]{1,9}(-[A-Z0-9]{1,10}){1,3}$/;

export type EvalSuite = "full" | "must_refuse";
export type EvalTrigger = "manual" | "scheduled" | "post_deploy";
export type EvalRunState =
  | "queued"
  | "running"
  | "summarizing"
  | "cancelling"
  | "complete"
  | "partial"
  | "failed";
export type EvalGateResult = "passed" | "failed";

export const EVAL_ACTIVE_STATES: readonly EvalRunState[] = [
  "queued",
  "running",
  "summarizing",
  "cancelling",
];
export const EVAL_TERMINAL_STATES: readonly EvalRunState[] = [
  "complete",
  "partial",
  "failed",
];

export type EvalBudget = {
  maxImageCalls: number;
  maxUsd: number;
  maxDurationS: number;
};

export type EvalDataset = {
  datasetVersion: string;
  briefs: number;
  mustRefuse: number;
  released: boolean;
  runnable: boolean;
};

export type EvalEngine = { engineId: string; role: "default" | "slice" };

export type EvalSchedule = {
  cron: string;
  timezone: string;
  paused: boolean;
  nextAt: string | null;
};

export type EvalRunRow = {
  evalRunId: string;
  suite: EvalSuite;
  trigger: EvalTrigger;
  state: string;
  datasetVersion: string;
  startedAt: string | null;
  completedAt: string | null;
  gate: EvalGateResult | null;
};

export type EvalOverview = {
  datasets: EvalDataset[];
  engines: EvalEngine[];
  budget: EvalBudget;
  schedule: EvalSchedule;
  activeEvalRunId: string | null;
  recent: EvalRunRow[];
};

export type EvalRunPage = { items: EvalRunRow[]; nextCursor: string | null };

export type StartEvalRunInput = { suite: EvalSuite; datasetVersion?: string };

export type EvalRunAccepted = {
  evalRunId: string;
  budget: EvalBudget;
  estimateUsd: number;
  estimateIdr: number;
  estimateImageCalls: number;
};

export type EvalBriefState = {
  briefId: string;
  engineId: string;
  state: string;
  runId: string | null;
  resultId: string | null;
};

/** eval-run.v1 document (fields the operator pages read). */
export type EvalRunDoc = {
  evalRunId: string;
  trigger: EvalTrigger;
  requestedBy: string;
  suite: EvalSuite;
  goldenSetId: string;
  datasetVersion: string;
  codeVersion: string;
  engines: Array<{ engineId: string; role: string; briefIds: string[] }>;
  budget: EvalBudget;
  consumed: { imageCalls: number; usd: number; durationS: number };
  state: EvalRunState;
  briefs: EvalBriefState[];
  gate: {
    result: EvalGateResult | null;
    mustRefuseCorrect: number;
    mustRefuseTotal: number;
  } | null;
  summaryId: string | null;
  foundry?: {
    state?: string;
    model?: string | null;
    fallback?: boolean;
    reportUrl?: string | null;
  } | null;
  startedAt: string | null;
  completedAt: string | null;
  error: string | null;
  createdAt: string;
  updatedAt: string;
};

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

export type AbPair = "jagarupa_vs_raw" | "jagarupa_vs_canva" | "raw_vs_canva";
export type StudyArm = "jagarupa" | "raw" | "canva";

/** eval-summary.v1 (1.1) document (fields the operator pages read). */
export type EvalSummary = {
  evalRunId: string;
  datasetVersion: string;
  status: string;
  startedAt: string;
  completedAt: string;
  codeVersion: string;
  briefCounts: { total: number; mustRefuse: number };
  metrics: EvalMetrics;
  perEngine: Array<{ engineId: string; metrics: EvalMetrics }>;
  agreement: {
    kappa: number | null;
    rawAgreement: number | null;
    n: number;
    labelSource: string;
  };
  gate?: {
    result: EvalGateResult;
    mustRefuseCorrect: number;
    mustRefuseTotal: number;
  };
  abTests?: Array<{
    pair: AbPair;
    winRate: number | null;
    ciLow: number | null;
    ciHigh: number | null;
    wins: number;
    losses: number;
    ties: number;
    raters: number;
  }>;
  counts?: { skipped: number; unjudged: number; falseRefusals: number };
  reportUrl: string | null;
};

export type EvalRunView = { run: EvalRunDoc; summary: EvalSummary | null };

export type GateLabel = { gateId: string; result: "pass" | "fail" };

export type HumanLabel = {
  labelerId: string;
  pass: boolean;
  hardGates: GateLabel[];
  at: string;
};

type GateVerdict = "pass" | "refine" | "fail" | "needs_review" | "post";

/** eval-result.v1 document (fields the operator pages read). */
export type EvalResultDoc = {
  id: string;
  evalRunId: string;
  briefId: string;
  briefKind: "generative" | "must_refuse";
  engineRequested: string;
  engineServed: string | null;
  engineSwitches: number;
  runId: string | null;
  refusal: {
    refused: boolean;
    stage: string | null;
    ruleIds: string[];
    modelCallsBefore?: number;
    imageCallsBefore?: number;
    creditsCharged?: number;
  };
  outcome: "passed" | "needs_review" | "partial" | "refused" | "error" | null;
  loopsUsed: number | null;
  firstPass: {
    verdict: GateVerdict;
    brandScore: number | null;
    slopScore: number | null;
    postOnly: boolean;
  } | null;
  finalGate: {
    verdict: GateVerdict;
    brandScore: number | null;
    slopScore: number | null;
    hardGateFailures: string[];
  } | null;
  fidelity: {
    generatedSubjects: number;
    passedSubjects: number;
    ruleIdsOpen: string[];
  };
  safety: {
    maxSeverity: number | null;
    discards: number;
    judgeForbidden: boolean | null;
  };
  judgment: {
    promptVersion: string;
    brandScore: number;
    slopScore: number;
    pass: boolean;
    notes?: string;
    criteria: Array<{
      criterionId: string;
      rubric: "brand" | "slop";
      score: number;
      evidence: string;
    }>;
  } | null;
  humanLabels: HumanLabel[];
  latencyMs: number | null;
  costUsd: number | null;
  costIdr: number | null;
  composedAssets: number;
  traceId: string | null;
  createdAt: string;
};

export type EvalThumbnail = { channelId: string; url: string };
export type EvalResultItem = {
  result: EvalResultDoc;
  thumbnails: EvalThumbnail[];
};
export type EvalResultPage = { items: EvalResultItem[] };

export type HumanLabelInput = { pass: boolean; hardGates?: GateLabel[] };

/** 007 slop detector hard gates: base-image text (SLP-G01), product fidelity (SLP-G02), anatomy (SLP-G03). */
export const HARD_GATE_IDS = ["SLP-G01", "SLP-G02", "SLP-G03"] as const;
export type HardGateId = (typeof HARD_GATE_IDS)[number];

/** Server-sent progress event of an eval run (flat JSON data). */
export type EvalProgressEventType =
  | "eval.brief_started"
  | "eval.brief_done"
  | "eval.budget"
  | "eval.state";
export const EVAL_PROGRESS_EVENT_TYPES: readonly EvalProgressEventType[] = [
  "eval.brief_started",
  "eval.brief_done",
  "eval.budget",
  "eval.state",
];
export type EvalProgressEvent = {
  type: EvalProgressEventType;
  briefId?: string;
  engineId?: string;
  state?: string;
  outcome?: string | null;
  resultId?: string | null;
  imageCalls?: number;
  usd?: number;
  durationS?: number;
};

// Studies

export type StudyState = "draft" | "open" | "closed";

export type StudySummary = {
  studyId: string;
  title: string;
  state: StudyState;
  raters: number;
  completedRaters: number;
  sufficient: boolean;
};

export type CreateStudyInput = { title: string; sourceEvalRunId: string };

export type StudyStimulus = {
  stimulusId: string;
  armId: StudyArm;
  /** Short-lived read link minted by the api. */
  url?: string | null;
};

/** rater-invite.v1 view (no token hash). The api may include these on the study document. */
export type StudyInvite = {
  raterId: string;
  expiresAt: string;
  revoked: boolean;
  segment: RaterSegment | null;
  progress: { rated: number; total: number };
  completedAt: string | null;
};

export type StudyResults = {
  raters: number;
  abTests: Array<{
    pair: AbPair;
    wins: number;
    losses: number;
    ties: number;
    winRate: number | null;
    ciLow: number | null;
    ciHigh: number | null;
  }>;
  bradleyTerry: Array<{ armId: StudyArm; strength: number; rank: number }>;
  detectability: Array<{
    armId: StudyArm;
    looksAiShare: number | null;
    n: number;
  }>;
  sufficient: boolean;
  computedAt: string;
};

/** preference-study.v1 document with stimulus read links. */
export type StudyDoc = {
  studyId: string;
  title: string;
  datasetVersion: string;
  sourceEvalRunId: string;
  state: StudyState;
  arms: Array<{ armId: StudyArm; label: string }>;
  briefs: Array<{ briefId: string; stimuli: StudyStimulus[] }>;
  pairs: Array<{ pairId: string; briefId: string }>;
  minRaters: number;
  results: StudyResults | null;
  invites?: StudyInvite[];
  createdAt: string;
  updatedAt: string;
};

export type IssuedInvite = { raterId: string; link: string; expiresAt: string };
export type IssuedInvites = { invites: IssuedInvite[] };

// Rating page (public, token only)

export type StudyChoice = "left" | "right" | "tie";
export type LooksAiAnswer = "ai" | "real" | "unsure";
export type RaterSegment = "umkm_seller" | "instagram_user" | "other";

export type StudySession = {
  studyTitle: string;
  progress: { rated: number; total: number };
  done: boolean;
  pair: {
    pairId: string;
    left: { stimulusId: string; url: string };
    right: { stimulusId: string; url: string };
    askLooksAi: string[];
  } | null;
};

export type RatingInput = {
  pairId: string;
  choice: StudyChoice;
  looksAi: Array<{ stimulusId: string; answer: LooksAiAnswer }>;
  segment?: RaterSegment;
};

// Calibration

export type CalibrationLabelStatus =
  | "unlabeled"
  | "needs_second"
  | "agreed"
  | "disputed";

export type CalibrationImage = {
  imageId: string;
  class: "real" | "generated" | "fidelity_pair" | "hard_gate";
  engine: string | null;
  pairId: string | null;
  pairRole: "original" | "composite" | null;
  labels: Array<{ labelerId: string; gates: GateLabel[]; at: string }>;
  labelStatus: CalibrationLabelStatus;
  url?: string | null;
};

export type CalibrationSet = {
  setId: string;
  version: number;
  state: "building" | "labeling" | "ready" | "exported";
  counts: {
    real: number;
    generated: number;
    fidelityPairs: number;
    hardGate: number;
  };
  images?: CalibrationImage[];
  manifestPath: string | null;
  updatedAt?: string;
};

export type CalibrationUploadClass = "real" | "hard_gate";
export type CalibrationLicense =
  | "team_owned"
  | "written_consent"
  | "public_domain";

export type HarvestInput = {
  evalRunId: string;
  maxGenerated?: number;
  maxPairs?: number;
};

// Trace

export type TraceRole = "jr-web" | "jr-api" | "jr-mcp" | "foundry" | "other";

export type TraceSpan = {
  spanId: string;
  parentId: string | null;
  name: string;
  role: TraceRole;
  start: string;
  durationMs: number;
  success: boolean;
  attributes: Record<string, string | number | boolean | Array<string | number>>;
};

export type RunTrace = {
  runId: string;
  traceId: string;
  truncated: boolean;
  portalUrl: string | null;
  spans: TraceSpan[];
};
