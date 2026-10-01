/**
 * Audit types (010). Hand-written from the frozen contracts in
 * `contracts/audit/` (asset-audit-record.v1, audit-record-summary.v1,
 * audit-chain-verify.v1, audit-export.v1).
 */
import type { TitleParams } from "@/lib/types/approval";

export const AUDIT_RECORD_ID_PATTERN = /^aar-[0-9A-Za-z]{10,40}$/;
export const AUDIT_PAGE_SIZE = 20;

export type AuditActorRole = "owner" | "system";

export type ChainStatus = "intact" | "broken";
export type ChainMode = "full" | "incremental";
export type ChainBreakKind = "content_changed" | "link_broken" | "sequence_gap" | "duplicate";

/* audit-record-summary.v1 */

export type AuditRecordSummary = {
  recordId: string;
  approvalId: string;
  runId: string;
  brandId?: string;
  brandName?: string;
  channelId: string;
  sealedAt: string;
  seq: number;
  approvers?: Array<{ name: string; role: AuditActorRole }>;
  majorCleared?: number;
  titleKey?: string;
  titleParams?: TitleParams;
};

/** `GET /api/v1/audit/records` */
export type AuditRecordPage = {
  items: AuditRecordSummary[];
  page: number;
  total: number;
};

export type AuditRecordFilters = {
  /** ISO date `YYYY-MM-DD` */
  from?: string;
  to?: string;
  brandId?: string;
  channelId?: string;
  ruleId?: string;
  page?: number;
};

/* asset-audit-record.v1 */

export type AuditDecision = {
  action: string;
  actorId: string;
  actorName: string;
  actorRole: AuditActorRole;
  at: string;
  round: number;
  comment?: string | null;
  reasonChips?: string[];
  note?: string | null;
  demo?: boolean;
};

export type AuditFinding = {
  ruleId: string;
  severity: string;
  stage: string;
  source?: string;
  messageKey?: string;
  evidence?: string | null;
  evidenceRef?: string | null;
  region?: unknown;
  verified?: boolean;
  packId?: string;
  packVersion?: number;
  fingerprint?: string;
};

export type AuditClearance = {
  confirmationId: string;
  kind: string;
  ruleId: string;
  packId: string;
  packVersion: number;
  severity: string;
  stage: string;
  fingerprint: string;
  reasonId: string;
  reasonText?: string | null;
  confirmedBy: string;
  confirmedByName?: string;
  confirmedRole: string;
  confirmedAt: string;
  status: string;
  verified?: boolean;
};

export type AuditLibraryAsset = {
  assetId: string;
  role: string;
  category?: string;
  contentHash: string;
  consentAtUse: string;
  deleted: boolean;
};

export type AssetAuditRecord = {
  schemaVersion: 1;
  recordId: string;
  sealedAt: string;
  tenant: { tenantId: string; name: string };
  brand: { brandId: string; name: string; kitVersion?: number };
  request: {
    approvalId: string;
    rounds: number;
    finalState: string;
    policySteps: string[];
    workflowVersion?: number;
    revisionOf?: string | null;
  };
  decisions: AuditDecision[];
  run: {
    runId: string;
    resultId: string;
    candidateId?: string | null;
    pickedCandidateId?: string | null;
    startedBy: string;
    startedAt: string;
    endedAt?: string | null;
    outcome: string;
    loopsUsed: number;
    loopCap: number;
    /** 016: run trace id (32 lowercase hex), present on records sealed after 016. */
    traceId?: string;
  };
  brief: {
    campaignBrief: Record<string, unknown>;
    structuredBrief: Record<string, unknown>;
  };
  libraryAssets: AuditLibraryAsset[];
  rules: {
    packs: Array<{ packId: string; version: number; verified?: boolean }>;
    rulesFingerprint: string;
    channelCatalogVersion?: string;
    packGroups?: Array<{ groupId: string; version: string }>;
    rubricId?: string;
    rubricVersion?: number;
    slopDefinitionVersion?: string;
    calibrationVersion?: string;
  };
  models: Array<{
    role: string;
    deployment: string;
    model: string;
    version?: string;
    reasoningEffort?: string;
  }>;
  imageEngine: {
    requested: string;
    served: string;
    modelVersion?: string;
    fallback: boolean;
    generationIds?: string[];
  };
  guardian: {
    inLoop?: Array<{ loop: number; verdict: string; score?: number; slopScore?: number }>;
    final: {
      verdict: string;
      judge?: string;
      score?: number;
      passMark?: number;
      slopScore?: number;
      slopBand?: string;
      gates?: Array<{ gateId: string; status: string }>;
      findings: AuditFinding[];
    };
    runFindings?: AuditFinding[];
  };
  clearances: AuditClearance[];
  safety: {
    worstSeverity: number;
    source?: string;
    acknowledgedBy?: string | null;
    acknowledgedAt?: string | null;
  };
  asset: {
    composedAssetId: string;
    channelId: string;
    width: number;
    height: number;
    format: string;
    bytes: number;
    contentHash: string;
    generationMode: string;
    approvedAt: string;
  };
  provenance: {
    rawGenerationRefs?: string[];
    c2paManifestPresent: boolean;
    iptcDigitalSourceType: string;
    xmpLineageWritten?: boolean;
    lineageRef?: string;
    composedContentHash: string;
    fontsUsed?: string[];
    logoVariant?: string;
    operations?: string[];
  };
  cost: { credits: number; idr: number; usdEstimate?: number };
  chain: { seq: number; prevHash: string; hash: string; retainUntil: string };
};

/* audit-chain-verify.v1 */

export type AuditChainVerify = {
  status: ChainStatus;
  mode: ChainMode;
  verifiedAt: string;
  headSeq: number;
  headHash: string;
  entriesChecked: number;
  startSeq?: number;
  startKind?: "genesis" | "checkpoint";
  firstBreakSeq?: number | null;
  breakKind?: ChainBreakKind | null;
};

/* audit-export.v1 */

export type AuditExportFormat = "json" | "pdf";

export type AuditExport = {
  schemaVersion: 1;
  exportId: string;
  generatedAt: string;
  generator: string;
  approvalId: string;
  locale?: "id" | "en";
  records: AssetAuditRecord[];
  chain: {
    status: ChainStatus;
    mode: ChainMode;
    verifiedAt: string;
    headSeq: number;
    headHash: string;
    entriesChecked?: number;
    fromSeq?: number;
    firstBreakSeq?: number | null;
    breakKind?: ChainBreakKind | null;
  };
  disclaimerKey?: string;
};
