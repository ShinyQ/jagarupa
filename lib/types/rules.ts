/**
 * 008 rules packs and compliance types, mirroring the frozen schemas in
 * `contracts/rules/` (rule-finding, rule-confirmation, resolved-rules,
 * playbook-ask-request, playbook-ask-event) and the api views of
 * `specs/008-rules-packs-compliance/contracts/openapi.rules.yaml`.
 * No tenant ids anywhere (tenant comes only from the session).
 */

export const RULE_ID_PATTERN = /^[A-Z][A-Z0-9]{1,9}(-[A-Z0-9]{1,10}){1,3}$/;
export const FINGERPRINT_PATTERN = /^[a-f0-9]{16,64}$/;
export const REASON_ID_PATTERN = /^[a-z][a-z0-9_]{2,40}$/;
export const PACK_NAMESPACE_PATTERN = /^[a-z]+$/;
export const PACK_NAME_PATTERN = /^[a-z0-9-]{2,60}$/;
export const PACK_ID_PATTERN = /^[a-z]+\/[a-z0-9-]{2,60}$/;

/** "Lainnya": free text of 10 to 300 characters (FR-047). */
export const OTHER_REASON_ID = "other";
export const REASON_TEXT_LIMITS = { min: 10, max: 300 } as const;
export const ASK_QUESTION_MAX = 1000;
/** At most the last 6 turns are sent back (FR-083). */
export const ASK_HISTORY_MAX = 6;

export type RuleSeverity = "BLOCKER" | "MAJOR" | "MINOR" | "INFO";
export const SEVERITY_ORDER: readonly RuleSeverity[] = [
  "BLOCKER",
  "MAJOR",
  "MINOR",
  "INFO",
];

export type BilingualText = { id: string; en: string };

export type PlaybookCitation = {
  refId: string;
  sourceFile: string;
  section: string | null;
  ruleIds: string[];
  excerpt: string;
  playbookVersion: string;
};

export type RuleFindingEvidence = {
  quote?: string;
  start?: number;
  end?: number;
  expected?: string;
  found?: string;
  missingField?: string;
  region?: [number, number, number, number];
};

/** rule-finding.v1 */
export type RuleFinding = {
  ruleId: string;
  severity: RuleSeverity;
  ruleSeverity?: Exclude<RuleSeverity, "INFO">;
  field: string;
  messageKey: string;
  params?: Record<string, string | number | boolean>;
  checkType: "code" | "text" | "vision";
  detector: "deterministic" | "llm" | "vision" | "notice";
  evidence?: RuleFindingEvidence;
  suggestion?: string;
  fixHintKey?: string;
  fixHint?: string;
  fix: "input" | "rewrite" | "post" | "regenerate" | "none";
  target: "user" | "copywriter" | "composer" | "art_director" | "none";
  sourceCitations?: string[];
  packId: string;
  packVersion: number;
  verified: boolean;
  confirmable?: boolean;
  confirmReasonIds?: string[];
  /** Reason ids that need reasonText (10 to 300 chars): "other" plus pack reasons with requiresText. */
  confirmReasonsRequiringText?: string[];
  confirmation?: { confirmationId: string; status: "final" };
  fingerprint: string;
  explanation: { seller: BilingualText };
  playbookCitations?: PlaybookCitation[];
};

/**
 * What the web renders. Findings from older (006) shapes may miss the 008
 * fields, so everything beyond the 006 core is optional here.
 */
export type DisplayFinding = Pick<
  RuleFinding,
  "ruleId" | "severity" | "field" | "messageKey"
> &
  Partial<Omit<RuleFinding, "ruleId" | "severity" | "field" | "messageKey">>;

/** Brief entry for a MAJOR pre-check finding (campaign-brief.v1 patch, FR-051). */
export type MajorConfirmation = {
  ruleId: string;
  findingFingerprint: string;
  reasonId: string;
  reasonText?: string;
};

/** PrecheckResultV8 */
export type PrecheckResultV8 = {
  findings: DisplayFinding[];
  canStart: boolean;
  confirmRequired: string[];
  confirmRequiredFingerprints?: string[];
  packVersions?: Array<{ packId: string; version: number }>;
  rulesFingerprint?: string;
  adviceLabel?: boolean;
};

/** rule-confirmation.v1 */
export type RuleConfirmation = {
  schemaVersion: 1;
  confirmationId: string;
  runId: string;
  stage: RuleStage;
  ruleId: string;
  packId: string;
  packVersion: number;
  severity: "MAJOR";
  findingFingerprint: string;
  reasonId: string;
  reasonText?: string;
  confirmedBy: string;
  confirmedRole: "owner";
  confirmedAt: string;
  status: "final";
  verified?: boolean;
};

export type RuleStage = "precheck" | "copy" | "in_loop" | "final";

export type PackLayer = "global" | "category" | "channel" | "tenant" | "brand";

export type ResolvedWarningCode =
  | "pack_unresolved"
  | "reference_lagging"
  | "weakening_ignored"
  | "reference_ignored"
  | "severity_conflict";

/** resolved-rules.v1 */
export type ResolvedRules = {
  schemaVersion: 1;
  fingerprint: string;
  evaluationDate: string;
  packs: Array<{
    packId: string;
    version?: number;
    layer: PackLayer;
    resolved: boolean;
    verified?: boolean;
    fingerprint?: string;
    referencedVersion?: number;
    lagging?: boolean;
    reason?: string;
  }>;
  ruleCount: {
    total: number;
    unverified: number;
    blocker?: number;
    major?: number;
    minor?: number;
    delegated?: number;
    notices?: number;
  };
  warnings: Array<{
    code: ResolvedWarningCode;
    messageKey: string;
    packId?: string;
    ruleId?: string;
  }>;
};

/** RunRules (GET /api/v1/runs/{runId}/rules) */
export type RunRules = {
  resolved: ResolvedRules;
  findings: Array<{
    stage: RuleStage;
    subjectId?: string;
    finding: RuleFinding;
  }>;
  openMajor: RuleFinding[];
  confirmations: RuleConfirmation[];
  adviceLabel?: boolean;
};

export type ConfirmFindingRequest = {
  ruleId: string;
  findingFingerprint: string;
  reasonId: string;
  reasonText?: string;
};

/* Pack views (GET /api/v1/rules/packs/...) */

export type RuleTopic =
  | "claims"
  | "halal"
  | "registration"
  | "marketplace"
  | "promo"
  | "people"
  | "personal_data"
  | "ai_disclosure"
  | "safety"
  | "brand"
  | "process";

export const RULE_TOPICS: readonly RuleTopic[] = [
  "claims",
  "halal",
  "registration",
  "marketplace",
  "promo",
  "people",
  "personal_data",
  "ai_disclosure",
  "safety",
  "brand",
  "process",
];

export type SourceStatus =
  "verified" | "secondary" | "unverified" | "house_rule";

export type RuleView = {
  ruleId: string;
  title: BilingualText;
  topic?: string;
  severity: Exclude<RuleSeverity, "INFO">;
  checkType: "code" | "text" | "vision";
  evaluatorKind: "deterministic" | "llm_assisted" | "vision" | "delegated";
  delegatedTo?: "003" | "007" | "009";
  verified: boolean;
  packId: string;
  packVersion: number;
  sources: Array<{ citation: string; url?: string; status: SourceStatus }>;
  fixHint: BilingualText;
  effectiveFrom?: string;
  effectiveTo?: string;
  status: "active" | "notice" | "inactive";
  extendedBy?: string[];
  lexiconTermCount?: number;
};

export type PackView = {
  packId: string;
  version: number;
  layer: Exclude<PackLayer, "channel">;
  title: BilingualText;
  description?: Partial<BilingualText>;
  verified: boolean;
  checked: string;
  effectiveFrom: string;
  effectiveTo?: string;
  rules: RuleView[];
  disclaimers: Array<{
    id: string;
    text: Partial<BilingualText>;
    placement: string;
  }>;
};

export type PackVersionList = {
  packId: string;
  layer: Exclude<PackLayer, "channel">;
  activeVersion?: number;
  versions: Array<{
    version: number;
    publishedAt: string;
    changeNote?: string;
    effectiveFrom: string;
    effectiveTo?: string;
    verified: boolean;
    ruleCount: number;
    fingerprint?: string;
  }>;
};

/** Data of the seller "Aturan yang dicek" page: the resolved summary plus each pack's rules. */
export type ActiveRulesView = {
  resolved: ResolvedRules;
  packs: PackView[];
};

/* "Tanya aturan" (playbook-ask-request.v1, playbook-ask-event.v1) */

export type AskTurn = { role: "user" | "assistant"; text: string };

export type PlaybookAskRequest = {
  question: string;
  history: AskTurn[];
  locale: "id" | "en";
  ruleId: string | null;
};

export type AskEventType =
  | "ask.started"
  | "ask.delta"
  | "ask.citation"
  | "ask.tool"
  | "ask.notice"
  | "ask.completed"
  | "ask.error";

export type AskCitation = PlaybookCitation & {
  marker: number;
  playbookVersion: string | null;
};

export type AskNoticeCode =
  | "source_ignored_for_safety"
  | "answer_uncited"
  | "direct_mode"
  | "ga_minimal"
  | "history_truncated"
  | "tool_refused";

export type AskErrorCode =
  "ASK_TIMEOUT" | "ASK_UNAVAILABLE" | "ASK_INPUT_BLOCKED" | "ASK_RATE_LIMITED";

export type PlaybookAskEvent = {
  type: AskEventType;
  seq: number;
  data: {
    askId: string | null;
    text: string | null;
    citations: AskCitation[];
    tool: "knowledge_base_retrieve" | "jagarupa_campaigns" | null;
    toolStatus: "started" | "completed" | "failed" | "refused" | null;
    noticeCode: AskNoticeCode | null;
    mode: "agent" | "direct" | null;
    model: "chat" | "kb-model" | null;
    latencyMs: number | null;
    citationCount: number | null;
    uncited: boolean | null;
    errorCode: AskErrorCode | null;
    retryable: boolean | null;
  };
};
