/**
 * Approval and notification types (010). Hand-written from the frozen
 * contracts in `contracts/approval/` (approval-request.v1,
 * approval-decision.request.v1, approval-clearance.request.v1,
 * notification.v1) and `specs/010-approval-and-audit/contracts/openapi.approval.yaml`.
 */
import type { CampaignBrief } from "@/lib/types/campaign";

export const APPROVAL_ID_PATTERN = /^ap-[0-9A-Za-z]{10,40}$/;
export const NOTIFICATION_ID_PATTERN = /^n-[0-9A-Za-z]{10,40}$/;
export const FINDING_FINGERPRINT_PATTERN = /^[a-f0-9]{16,64}$/;
export const CLEARANCE_RULE_ID_PATTERN = /^[A-Z][A-Z0-9]{1,9}(-[A-Z0-9]{1,10}){1,3}$/;
export const REASON_ID_PATTERN = /^[a-z][a-z0-9_]{2,40}$/;

export const APPROVAL_LIMITS = {
  note: { maxLength: 200 },
  comment: { maxLength: 200 },
  reasonChips: { maxItems: 10 },
  acknowledgements: { maxItems: 20 },
  reasonText: { minLength: 10, maxLength: 300 },
  notificationIds: { maxItems: 50 },
} as const;

export const APPROVAL_STATES = [
  "pending_approval",
  "changes_requested",
  "approved",
  "withdrawn",
  "not_applicable",
] as const;
export type ApprovalState = (typeof APPROVAL_STATES)[number];

export type DecisionState = Exclude<ApprovalState, "not_applicable">;

export type NotApplicableReason = "replay" | "no_composed_assets" | "run_not_succeeded";

export type ApprovalAllowedAction =
  | "withdraw"
  | "approve_by_export"
  | "seller_revise"
  | "superseded"
  | "confirm";

export type DecisionAction = "withdraw" | "approve_by_export" | "seller_revise" | "superseded";

/**
 * Actions the owner can submit through `POST /approvals/{id}/decisions`.
 * There is no separate approve step (user, 2026-09-30): `approve_by_export`
 * is sent only by the export flow when she downloads, zips or shares.
 */
export const DECISION_REQUEST_ACTIONS = ["withdraw", "approve_by_export", "seller_revise"] as const;
export type DecisionRequestAction = (typeof DECISION_REQUEST_ACTIONS)[number];

/** The explicit export action that counted as the seller's approval. */
export const EXPORT_METHODS = ["download", "zip", "share"] as const;
export type ExportMethod = (typeof EXPORT_METHODS)[number];

export type BlockedReason = "open_items" | "no_eligible_assets" | "stale" | "terminal";

export type ExcludedReason = "blocked" | "missing" | "blocker_finding" | "final_gate_missing";

export type TitleParams = Record<string, string | number>;

export type EligibleAsset = {
  composedAssetId: string;
  channelId: string;
  contentHash: string;
  /** false when the content hash changed since the round froze it */
  current: boolean;
  approved?: boolean;
  auditRecordId?: string | null;
};

export type ExcludedAsset = {
  composedAssetId: string;
  channelId: string;
  reason: ExcludedReason;
  ruleIds?: string[];
};

export type OpenItemKind = "major_unconfirmed" | "safety_review";

export type OpenItem = {
  kind: OpenItemKind;
  composedAssetId: string | null;
  ruleId?: string;
  findingFingerprint?: string;
  confirmationId?: string;
  stage?: "copy" | "in_loop" | "final" | "precheck";
  messageKey?: string;
};

export type DecisionAcknowledgement = {
  composedAssetId: string;
  kind: "safety_review";
};

export type ApprovalDecision = {
  decisionId: string;
  action: DecisionAction;
  fromState: DecisionState;
  toState: DecisionState;
  round: number;
  actorId: string;
  actorName: string;
  actorRole: "owner" | "system";
  at: string;
  comment?: string | null;
  reasonChips?: string[];
  note?: string | null;
  /** approve_by_export only; null for workflowVersion 1 approvals. */
  method?: ExportMethod | null;
  exportTargets?: string[];
  acknowledgements?: DecisionAcknowledgement[];
  clearances?: string[];
};

/** approval-request.v1: `GET /runs/{runId}/approval` and `GET /approvals/{approvalId}`. */
export type ApprovalRequest = {
  schemaVersion: 1;
  /** null when state is `not_applicable` */
  approvalId?: string | null;
  state: ApprovalState;
  notApplicableReason?: NotApplicableReason | null;
  runId: string;
  resultId?: string;
  brandId?: string;
  titleKey?: string;
  titleParams?: TitleParams;
  round: number;
  etag?: string;
  runStartedBy?: string;
  createdAt?: string;
  decidedAt?: string | null;
  revisionOf?: string | null;
  supersededBy?: string | null;
  allowedActions: ApprovalAllowedAction[];
  blockedReason?: BlockedReason | null;
  eligibleAssets: EligibleAsset[];
  excludedAssets: ExcludedAsset[];
  openItems: OpenItem[];
  decisions: ApprovalDecision[];
  libraryIndexing?: "none" | "pending" | "done" | "failed";
  chainStatus?: "intact" | "broken" | "unverified" | null;
};

/** approval-decision.request.v1 */
export type ApprovalDecisionRequest = {
  action: DecisionRequestAction;
  etag: string;
  round: number;
  comment?: string;
  reasonChips?: string[];
  note?: string;
  acknowledgeSafetyReview?: string[];
  method?: ExportMethod;
  composedAssetIds?: string[];
};

/** approval-clearance.request.v1 (only `confirm` after the 2026-09-30 descope). */
export type ApprovalClearanceRequest = {
  kind: "confirm";
  findingFingerprint: string;
  ruleId: string;
  reasonId: string;
  reasonText?: string;
};

/** `GET /approvals/{approvalId}/revision-prefill` */
export type RevisionPrefill = {
  brief: CampaignBrief;
  feedback: { chips?: string[]; note?: string };
};

/* Notifications (notification.v1) */

export type NotificationKind =
  | "ready_for_approval"
  // 014 planner reminders (created by the planner through the 010 notifications port)
  | "moment_upcoming"
  | "plan_items_waiting"
  | "plan_item_attention";

export type AppNotification = {
  notificationId: string;
  kind: NotificationKind;
  approvalId?: string;
  runId?: string;
  planId?: string;
  momentId?: string;
  titleKey: string;
  params?: TitleParams;
  createdAt: string;
  read: boolean;
};

/** `GET /api/v1/notifications` (latest 50 plus the unread count). */
export type NotificationList = {
  unread: number;
  items: AppNotification[];
};

export type NotificationSummary = { unread: number };

export type MarkNotificationsRead = { ids: string[] } | { all: true };
