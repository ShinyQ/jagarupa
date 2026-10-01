/**
 * Guardian report (feature 007), mirrored by hand from
 * contracts/guardian/guardian-report.v1.schema.json (the OpenAPI snapshot only
 * carries a ref for the body). Read through `getGuardianReport`.
 */

import type { PlaybookCitation } from "./rules";

export const VERDICT_ID_PATTERN = /^gv-[0-9A-Za-z_-]{10,160}$/;
/** Relative evidence path from the report; never a URL. */
export const EVIDENCE_REF_MAX_LENGTH = 512;

export type GuardianVerdictValue = "pass" | "refine" | "fail" | "not_evaluated";
export type GuardianStage = "in_loop" | "final";
export type GuardianJudge = "first_pass" | "final" | "code_only" | "none";
export type GuardianRoute =
  | "copywriter"
  | "art_director"
  | "copywriter_post"
  | "best_candidate"
  | "composer_recompose"
  | "finish";
export type CalibrationStatus = "uncalibrated" | "calibrated";

export type GuardianSeverity = "BLOCKER" | "MAJOR" | "MINOR" | "INFO";
export const GUARDIAN_SEVERITIES: readonly GuardianSeverity[] = [
  "BLOCKER",
  "MAJOR",
  "MINOR",
  "INFO",
];
export type GuardianFix = "post" | "regenerate" | "rewrite" | "none";
export type GuardianTarget = "art_director" | "copywriter" | "composer" | "none";
export type FindingStatus = "open" | "fixed_in_post" | "resolved";
/** Seller groups (FR-053): fixed automatically, made again, to check. */
export type FindingGroup = "fixed" | "remade" | "check";
export const FINDING_GROUPS: readonly FindingGroup[] = ["check", "fixed", "remade"];

/** Normalized `[x, y, w, h]` in 0..1 of the candidate image. */
export type GuardianRegion = [number, number, number, number];

export type GuardianFinding = {
  ruleId: string;
  checkId?: string;
  severity: GuardianSeverity;
  fix: GuardianFix;
  targetAgent: GuardianTarget;
  messageKey: string;
  params?: Record<string, string | number | boolean>;
  region?: GuardianRegion;
  evidence?: string;
  evidenceRef?: string;
  gate?: "brand" | "slop" | "safety" | "channel";
  method?: "code" | "text" | "vision";
  criterionId?: string;
  needsReview?: boolean;
  status: FindingStatus;
  verified?: boolean;
  group?: FindingGroup;
  /** 008 "Panduan JagaRupa" citations of a text-phase rules finding (advisory). */
  playbookCitations?: PlaybookCitation[];
};

export type CriterionScore = {
  criterionId: string;
  rubric: "brand" | "slop";
  applicable: boolean;
  score?: number;
  weight?: number;
  weightedPoints?: number;
  minMet?: boolean;
  source?: "code" | "first_pass" | "final" | "mixed";
};

export type GateResultValue =
  | "pass"
  | "fail"
  | "not_applicable"
  | "not_evaluated"
  | "delegated";

export type GateResult = {
  gateId: string;
  result: GateResultValue;
  evaluator?: "code" | "rules_hook" | "vision" | "delegated";
  checkIds?: string[];
  owner?: string;
  fix?: GuardianFix;
};

export type JudgeInfo = {
  role: "first_pass" | "final";
  status: "ok" | "repaired" | "fallback" | "failed" | "skipped";
  deployment?: "chat" | "vision-judge" | "chat-fallback";
  model?: "gpt-6-luna" | "gpt-6-sol";
  modelVersion?: string;
  effort?: "xhigh" | "high";
  latencyMs?: number;
};

export type GuardianVersions = {
  rubricId?: string;
  rubricVersion?: string;
  slopVersion?: string;
  calibrationVersion?: string;
  gatesVersion?: string;
  packs?: Array<{ packId: string; version: number }>;
};

export type GuardianReportVerdict = {
  verdictId: string;
  subjectId: string;
  candidateId?: string;
  stage: GuardianStage;
  loop: number;
  attempt: number;
  channelId?: string;
  verdict: GuardianVerdictValue;
  score?: number;
  rawScore?: number;
  slopScore?: number;
  slopBand?: "pass" | "refine" | "fail";
  judge: GuardianJudge;
  borderline?: boolean;
  route?: GuardianRoute;
  criteria?: CriterionScore[];
  hardGates?: GateResult[];
  findings: GuardianFinding[];
  judges?: JudgeInfo[];
  versions?: GuardianVersions;
  overviewRef?: string;
  createdAt?: string;
};

export type FidelityOutcome = "same" | "fixed_in_post" | "different" | "not_applicable";

export type FidelityEntry = {
  verdictId: string;
  skuClusterId?: string;
  outcome: FidelityOutcome;
  origRef?: string;
  candRef?: string;
  phashDistance?: number;
  ssim?: number;
  deltaE?: number;
  cosine?: number;
  labelRatio?: number;
};

export type GuardianReportSummary = {
  finalVerdict: GuardianVerdictValue;
  loopsUsed: number;
  recomposed?: boolean;
  escalations?: number;
  calibrationStatus?: CalibrationStatus;
};

export type GuardianReport = {
  runId: string;
  summary?: GuardianReportSummary;
  verdicts: GuardianReportVerdict[];
  fidelity: FidelityEntry[];
};

/** Guardian evaluation phases narrated on the timeline (`agentStep.phase`). */
export type GuardianPhase = "code" | "text" | "vision_first" | "vision_final";
export const GUARDIAN_PHASES: readonly GuardianPhase[] = [
  "code",
  "text",
  "vision_first",
  "vision_final",
];
