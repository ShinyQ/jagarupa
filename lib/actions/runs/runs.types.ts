/** Hand-written mirrors of openapi.yaml and run-event.v1.schema.json. */

export const RUN_ID_PATTERN = /^r-[0-9A-Za-z]{10,40}$/;

export type RunState =
  "queued" | "running" | "succeeded" | "failed" | "blocked" | "cancelled";

export const TERMINAL_RUN_STATES: readonly RunState[] = [
  "succeeded",
  "failed",
  "blocked",
  "cancelled",
];

export type SelfTestInput = {
  durationSeconds?: number;
  intervalSeconds?: number;
  note?: string;
};

export type CreateRunRequest = { kind: "self_test"; input: SelfTestInput };

export type RunAccepted = {
  runId: string;
  state: "queued";
  estimatedCredits: number;
};

export type Run = {
  runId: string;
  kind: string;
  state: RunState;
  requestedBy: string;
  createdAt: string;
  startedAt?: string | null;
  endedAt?: string | null;
  lastSeq: number;
  outcome?: { reason?: string; code?: string } | null;
  credits?: { estimated?: number; reserved?: number; actual?: number };
  /** Signed read link (at most 15 minutes) of the run's hero image; null when none. */
  heroThumbUrl?: string | null;
  /** Product display name (campaign runs). */
  title?: string | null;
  /** Occasion id of the campaign brief. */
  occasion?: string | null;
  /** Channel ids of the campaign brief. */
  channels?: string[] | null;
  /** Final campaign outcome as a seller verdict. */
  verdictStatus?: "passed" | "review" | "blocked" | "approved" | null;
};

export type RunList = { items: Run[] };

export const RUN_EVENT_TYPES = [
  "run.accepted",
  "run.started",
  "run.progress",
  "status.waiting_quota",
  "guardrail.blocked",
  "run.succeeded",
  "run.failed",
  "run.cancelled",
  "library.asset_processed",
  "brandkit.section_ready",
  // 005 image engine providers (run-event.images.patch.json)
  "image.engine_switched",
  "image.partial",
  "image.generated",
  // 006 campaign engine (run-event.campaign.patch.json)
  "agent.step",
  "candidate.ready",
  "pick.requested",
  "pick.received",
  "guardian.finding",
  "guardian.verdict",
  "loop.iteration",
  "copy.ready",
  // 011 campaign library (run-event.v1 campaignStyleRefsSelected)
  "campaign.style_refs_selected",
  // 009 composer (run-event.composer.patch.json)
  "composer.asset_ready",
  "composer.completed",
] as const;

export type RunEventType = (typeof RUN_EVENT_TYPES)[number];

export const TERMINAL_EVENT_TYPES: readonly RunEventType[] = [
  "run.succeeded",
  "run.failed",
  "run.cancelled",
];

export type RunEvent = {
  v: 1;
  id: string;
  runId: string;
  seq: number;
  type: RunEventType;
  ts: string;
  data: Record<string, unknown>;
};

export type ProgressData = {
  step: string;
  messageKey: string;
  params?: Record<string, string | number | boolean>;
  percent?: number;
  ref?: string;
};

export type WaitingQuotaData = { position: number; resource?: string };

export type GuardrailBlockedData = {
  stage: string;
  reasonCode: string;
  category?: string;
};

export type TerminalData = {
  state: "succeeded" | "failed" | "cancelled" | "blocked";
  reason?: string;
  code?: string;
  credits: { reserved: number; actual: number; refunded: number };
  result?: Record<string, unknown>;
};

export function isTerminalState(state: RunState): boolean {
  return TERMINAL_RUN_STATES.includes(state);
}
