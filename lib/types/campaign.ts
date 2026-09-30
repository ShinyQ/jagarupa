/**
 * Hand-written mirrors of the 006 campaign surface:
 * specs/006-campaign-engine/contracts/openapi.campaign.yaml, the campaign JSON
 * Schemas (brief, result, guardian verdict) and run-event.campaign.patch.json.
 * Tenant ids never appear here: the api takes the tenant from the caller context.
 */

import type { CostEstimate } from "@/lib/types/images";
import type { DisplayFinding, MajorConfirmation, PrecheckResultV8 } from "@/lib/types/rules";

export const CAMPAIGN_RUN_KINDS = ["campaign", "campaign_replay"] as const;
export type CampaignRunKind = (typeof CAMPAIGN_RUN_KINDS)[number];

export const SKU_ID_PATTERN = /^sku-[0-9A-Za-z]{10,40}$/;
export const ASSET_ID_PATTERN = /^la-[0-9A-Za-z]{10,40}$/;
export const CANDIDATE_ID_PATTERN = /^cand-[0-9A-Za-z]{10,40}$/;
export const REPLAY_ID_PATTERN = /^rp-[0-9A-Za-z]{10,40}$/;
export const CHANNEL_ID_PATTERN = /^[a-z][a-z0-9_]{2,40}$/;
export const PRESET_ID_PATTERN = /^(auto|[a-z][a-z0-9_]{2,40})$/;
export const RULE_ID_PATTERN = /^[A-Z][A-Z0-9]{1,9}(-[A-Z0-9]{1,10}){1,3}$/;

/* Brief (campaign-brief.v1.schema.json) */

export const CAMPAIGN_GOALS = ["promo", "new_product", "occasion"] as const;
export type CampaignGoal = (typeof CAMPAIGN_GOALS)[number];

export const CAMPAIGN_OCCASIONS = [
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
] as const;
export type CampaignOccasion = (typeof CAMPAIGN_OCCASIONS)[number];

export const PROMO_TYPES = [
  "none",
  "percent_discount",
  "price_cut",
  "free_shipping",
  "bundle",
] as const;
export type PromoType = (typeof PROMO_TYPES)[number];

export const REGISTRATION_TYPES = ["PIRT", "BPOM_MD", "BPOM_ML", "BPOM_NA"] as const;
export type RegistrationType = (typeof REGISTRATION_TYPES)[number];
export type RegistrationDisplay = "none" | RegistrationType;

export const BRIEF_LANGUAGES = ["id", "en"] as const;
export type BriefLanguage = (typeof BRIEF_LANGUAGES)[number];

export const BRIEF_LIMITS = {
  facts: { maxItems: 5, maxLength: 80 },
  claims: { maxItems: 3, maxLength: 80 },
  keyMessage: { maxLength: 120 },
  promoHeadline: { maxLength: 80 },
  promoPercent: { min: 1, max: 90 },
  priceIdr: { min: 0, max: 1_000_000_000 },
  channels: { minItems: 1, maxItems: 8 },
  confirmedMajorRuleIds: { maxItems: 10 },
  majorConfirmations: { maxItems: 10 },
} as const;

export type Promo = {
  type: PromoType;
  percent?: number;
  normalPriceIdr?: number;
  promoPriceIdr?: number;
  /** ISO date `YYYY-MM-DD`. */
  startDate?: string;
  endDate?: string;
  headline?: string;
};

export type CampaignBrief = {
  schemaVersion: 1;
  productSkuClusterId: string;
  productAssetId?: string;
  goal: CampaignGoal;
  occasion?: CampaignOccasion;
  promo?: Promo;
  priceIdr?: number;
  channels: string[];
  facts?: string[];
  claims?: string[];
  showHalalMark?: boolean;
  showRegistration?: RegistrationDisplay;
  useStorePhotos?: boolean;
  presetId?: string;
  languages: BriefLanguage[];
  keyMessage?: string;
  imageEngine?: string;
  allowFallback?: boolean;
  confirmedMajorRuleIds?: string[];
  /** 008: one entry with a reason for every open MAJOR pre-check finding (FR-051). */
  majorConfirmations?: MajorConfirmation[];
  fromRunId?: string;
  /** 011: 0 to 2 approved campaign assets of the brief brand, pinned as style references. */
  styleReferenceAssetIds?: string[];
  /** 011: fill free style slots from approved campaigns of the brand (default true). */
  styleMemory?: boolean;
  /** 015: voice brief the form was filled from (admission checks it). */
  voiceBriefId?: string;
  /** 010: approval request this run revises (FR-014); set by the revision prefill. */
  revisionOf?: string;
};

/** Estimate and pre-check accept partial briefs (goal, channels and languages required). */
export type PartialCampaignBrief = Partial<CampaignBrief> &
  Pick<CampaignBrief, "goal" | "channels" | "languages">;

/* Options (GET /api/v1/campaigns/options) */

export type OptionItem = { id: string; labelKey: string };

export type GenerationMode = "generate" | "cutout_on_white" | "real_photo_only";

export type ChannelOption = OptionItem & {
  ratio: string;
  generationMode: GenerationMode;
};

export type ProductNotReadyReason = "cutout_missing" | "cutout_failed" | "quality_poor";

export type ProductOption = {
  skuClusterId: string;
  name: string;
  coverAssetId: string;
  cutoutReady: boolean;
  halalDisplayAllowed: boolean;
  /** 008 (FR-061): certificate status on today's date and its end date, when the api sends them. */
  halalStatus?: "valid" | "expiring" | "expired" | "none";
  halalValidUntil?: string | null;
  registrations: RegistrationType[];
  notReadyReason?: ProductNotReadyReason | null;
};

export type PresetOption = {
  presetId: string;
  labelKey: string;
  isDefault: boolean;
  previewAssetId?: string;
};

export type CandidateCount = 1 | 2 | 4;

export type CampaignOptions = {
  fields: { visible: string[]; required: string[] };
  goals: OptionItem[];
  occasions: OptionItem[];
  promoTypes: OptionItem[];
  channels: ChannelOption[];
  products: ProductOption[];
  presets: PresetOption[];
  chips: OptionItem[];
  nDefault: CandidateCount;
  loopCap: number;
  languages: BriefLanguage[];
  brandReady: boolean;
};

/* Estimate and pre-check */

export type NReason = "default" | "rate_budget" | "credits" | "engine_capability";

export type CampaignEstimate = {
  n: CandidateCount;
  nReason: NReason;
  loopCap: number;
  skipsGeneration: boolean;
  /** 005 CostEstimate per offered engine. */
  estimates: CostEstimate[];
};

export type Severity = "BLOCKER" | "MAJOR" | "MINOR" | "INFO";

/** 006 pre-check finding, extended additively by 008 (rule-finding.v1 fields). */
export type PrecheckFinding = DisplayFinding;

/** 006 pre-check result, extended additively by 008 (PrecheckResultV8). */
export type PrecheckResult = PrecheckResultV8;

/* Runs */

export type CampaignReplayInput = { replayId: string };

export type CreateCampaignRun =
  | { kind: "campaign"; input: CampaignBrief }
  | { kind: "campaign_replay"; input: CampaignReplayInput };

export type CampaignRunAccepted = {
  runId: string;
  state: "queued";
  estimatedCredits: number;
};

/* Guardian (guardian-verdict.v1.schema.json) */

export type FindingFix = "post" | "regenerate" | "rewrite" | "none";
export type FindingTarget = "art_director" | "copywriter" | "composer" | "none";
/** Normalized `[x, y, w, h]` in 0..1 of the candidate image. */
export type Region = [number, number, number, number];

export type Finding = {
  ruleId: string;
  severity: Severity;
  fix: FindingFix;
  targetAgent: FindingTarget;
  messageKey: string;
  params?: Record<string, string | number | boolean>;
  region?: Region;
  evidenceRef?: string;
  verified?: boolean;
  fixHint?: string;
  evidence?: string;
  shotSpecFields?: string[];
};

export type VerdictValue = "pass" | "refine" | "fail" | "not_evaluated";
export type JudgeKind = "first_pass" | "final" | "code_only" | "none";

export type GuardianVerdict = {
  schemaVersion: 1;
  verdict: VerdictValue;
  score?: number;
  slopScore?: number;
  judge: JudgeKind;
  borderline?: boolean;
  rubricId?: string;
  rubricVersion?: string;
  findings: Finding[];
};

/* Detail (GET /api/v1/runs/{runId}/campaign) */

export type CandidateStage = "draft" | "refine" | "final";
export type CandidateStatus = "ready" | "blocked" | "discarded" | "picked" | "best" | "final";

export const CHIP_IDS = [
  "ini_bagus",
  "terlalu_ai",
  "warna_norak",
  "produknya_beda",
  "kurang_lokal",
  "terlalu_ramai",
  "teks_tidak_natural",
] as const;
export type ChipId = (typeof CHIP_IDS)[number];

export type CandidateSummary = {
  candidateId: string;
  index: number;
  loop: number;
  stage: CandidateStage;
  status: CandidateStatus;
  presetId: string;
  composited: boolean;
  verdicts?: GuardianVerdict[];
  chips?: string[];
};

export type PickState = "none" | "awaiting" | "received" | "auto" | "skipped";

export type CopyVariant = {
  headline: string;
  caption: string;
  cta: string;
  hashtags: string[];
  placeholders?: string[];
};

export type CopyDisclaimer = { ruleId: string; text: string; lang: BriefLanguage };

/** CopyPack (data-model section 4); the api may omit internal check fields. */
export type CopyPack = {
  copyId?: string;
  languages: Partial<Record<BriefLanguage, CopyVariant>>;
  register?: CopyRegister;
  disclaimers?: CopyDisclaimer[];
  /** Phrases (banned or failing checks) left in the copy after the one rewrite. */
  flags?: string[];
  rewrites?: number;
};

export type ResultOutcome = "passed" | "needs_review" | "partial" | "none";

/** campaign-result.v1.schema.json */
export type CampaignResult = {
  resultId: string;
  outcome: ResultOutcome;
  candidateId?: string;
  pickedCandidateId?: string;
  autoPick?: boolean;
  loopsUsed: number;
  loopCap: number;
  copyId?: string;
  composition: "done" | "pending" | "failed" | "not_applicable";
  composedAssetIds?: string[];
  approval: "pending_approval" | "not_applicable";
  missing?: string[];
  findings?: { blocker: number; major: number; minor: number };
  cost?: { idr: number; estimateIdr: number };
  engineServed?: string;
  degraded?: boolean;
  replay: boolean;
};

export type CampaignRunDetail = {
  runId: string;
  kind: CampaignRunKind;
  brief: CampaignBrief;
  profile: {
    loopCap?: number;
    n?: number;
    draftQuality?: string;
    finalQuality?: string;
    pickTimeoutS?: number;
  };
  candidates: CandidateSummary[];
  pick: { state?: PickState; candidateId?: string | null; expiresAt?: string | null };
  copy?: CopyPack | null;
  result?: CampaignResult | null;
  eventsAvailable: boolean;
  replayOf?: string | null;
};

/* Pick and chips */

export type ChipItem = { candidateId: string; chip: ChipId };
export type PickRequest = { candidateId: string; chips?: ChipItem[] };
export type ChipsRequest = { chips: ChipItem[] };

/* Replays */

export type Replay = {
  replayId: string;
  sourceRunId: string;
  label: string;
  pinnedAt: string;
  durationS: number;
};

export type ReplayList = { items: Replay[]; limit: 5 };
export type PinRequest = { runId: string; label?: string };

/* Run events (run-event.campaign.patch.json) */

export const CAMPAIGN_EVENT_TYPES = [
  "agent.step",
  "candidate.ready",
  "pick.requested",
  "pick.received",
  "guardian.finding",
  "guardian.verdict",
  "loop.iteration",
  "copy.ready",
  "campaign.style_refs_selected",
] as const;
export type CampaignEventType = (typeof CAMPAIGN_EVENT_TYPES)[number];

export const CAMPAIGN_AGENTS = [
  "brief",
  "brand_knowledge",
  "references",
  "art_director",
  "image",
  "composite",
  "pick",
  "refine_final",
  "guardian",
  "copywriter",
  "composer",
  "final_gate",
  "save",
] as const;
export type CampaignAgent = (typeof CAMPAIGN_AGENTS)[number];

export const AGENT_STATUSES = [
  "started",
  "completed",
  "skipped",
  "retrying",
  "failed",
] as const;
export type AgentStatus = (typeof AGENT_STATUSES)[number];

export const CAMPAIGN_PROGRESS_STEPS = [
  "campaign.admitted",
  "campaign.draft_stage",
  "campaign.awaiting_pick",
  "campaign.refine",
  "campaign.copy",
  "campaign.compose",
  "campaign.save",
] as const;
export type CampaignProgressStep = (typeof CAMPAIGN_PROGRESS_STEPS)[number];

export type EventParams = Record<string, string | number | boolean>;

export type AgentStepData = {
  agent: CampaignAgent;
  status: AgentStatus;
  messageKey: string;
  params?: EventParams;
  loop?: number;
  candidateIndex?: number;
  deployment?: "chat" | "chat-fallback" | "vision-judge" | "none";
  degraded?: boolean;
  durationMs?: number;
  reasonCode?: string;
  /** Guardian evaluation phase (007 run-event patch), narrated as `guardian.phases.<phase>`. */
  phase?: "code" | "text" | "vision_first" | "vision_final";
};

export type CandidateReadyData = {
  candidateId: string;
  index: number;
  loop: number;
  stage: CandidateStage;
  path: "edit_mask" | "edit_refs" | "generate" | "none";
  generationId?: string;
  /** Blob path relative to the tenant root; the web asks for a read link instead. */
  ref: string;
  presetId: string;
  composited: boolean;
  safety?: "pass" | "needs_review";
  referenceCount?: number;
};

export type PickRequestedData = {
  candidateIds: string[];
  n: CandidateCount;
  nReason?: NReason | "safety_discarded";
  expiresAt: string;
};

export type PickReceivedData = {
  candidateId: string;
  auto: boolean;
  chips?: ChipItem[];
};

export type GuardianFindingData = {
  candidateId: string;
  stage: "brief" | "in_loop" | "copy" | "final";
  loop: number;
  ruleId: string;
  severity: Severity;
  fix: FindingFix;
  targetAgent?: FindingTarget;
  messageKey: string;
  params?: EventParams;
  region?: Region;
  evidenceRef?: string;
  verified?: boolean;
};

export type GuardianVerdictData = {
  candidateId: string;
  stage: "in_loop" | "final";
  loop: number;
  verdict: VerdictValue;
  score?: number;
  slopScore?: number;
  judge: JudgeKind;
  borderline?: boolean;
  counts?: { blocker: number; major: number; minor: number; info: number };
  route?: "copywriter" | "art_director" | "copywriter_post" | "best_candidate";
};

export type LoopIterationData = {
  loop: number;
  cap: number;
  reason: "guardian_regenerate" | "content_filter_retry";
  ruleIds?: string[];
};

export type CopyRegister = "santai_umkm" | "gaul_muda";

export type CopyReadyData = {
  copyId: string;
  languages: BriefLanguage[];
  register: CopyRegister;
  flagged: boolean;
  rewrites?: number;
  disclaimers?: number;
};

export type StyleRefSelectedSource = "pinned" | "memory" | "library_fallback";

/** 011 `campaign.style_refs_selected`: style references picked for the run, in send order. */
export type StyleRefsSelectedData = {
  refs: Array<{
    assetId: string;
    campaignId?: string;
    source: StyleRefSelectedSource;
    rank: number;
  }>;
  styleMemory: boolean;
  via: "mcp" | "in_process";
};

/** Terminal events of kinds campaign and campaign_replay carry `data.result`. */
export type CampaignTerminalData = {
  state: "succeeded" | "failed" | "cancelled" | "blocked";
  reason?: string;
  code?: string;
  credits?: { reserved: number; actual: number; refunded: number };
  result?: CampaignResult;
};

/** Finding ids with their own short note under `findings.<ruleId>`. */
export const KNOWN_FINDING_IDS = ["PROD-01", "PROD-02", "SLP-C03", "GRD-JUDGE-01"] as const;
