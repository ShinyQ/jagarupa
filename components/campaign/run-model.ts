import {
  isTerminalState,
  type Run,
  type RunEvent,
  type RunState,
  type WaitingQuotaData,
} from "@/lib/actions/runs/runs.types";
import type {
  CampaignResult,
  CampaignRunDetail,
  CampaignTerminalData,
  CandidateReadyData,
  CandidateStage,
  CandidateStatus,
  CopyReadyData,
  Finding,
  GuardianFindingData,
  GuardianVerdictData,
  LoopIterationData,
  PickRequestedData,
  PickReceivedData,
  StyleRefsSelectedData,
} from "@/lib/types/campaign";

import type { ListedFinding } from "./findings-list";

export type CandidateModel = {
  candidateId: string;
  index: number;
  loop: number;
  stage: CandidateStage;
  presetId: string;
  composited: boolean;
  safety?: "pass" | "needs_review";
  status?: CandidateStatus;
  findings: ListedFinding[];
  verdict: GuardianVerdictData | null;
  chips: string[];
};

export type CampaignModel = {
  state: RunState;
  terminal: boolean;
  candidates: CandidateModel[];
  pickRequested: PickRequestedData | null;
  pickReceived: PickReceivedData | null;
  awaitingPick: boolean;
  pickExpiresAt: string | null;
  loop: LoopIterationData | null;
  loopCap: number;
  copyReady: CopyReadyData | null;
  terminalData: CampaignTerminalData | null;
  result: CampaignResult | null;
  waiting: WaitingQuotaData | null;
  focusCandidateId: string | null;
  /** 011 style references used by the run (latest `campaign.style_refs_selected`). */
  styleRefs: StyleRefsSelectedData | null;
};

const STATE_BY_EVENT: Partial<Record<RunEvent["type"], RunState>> = {
  "run.accepted": "queued",
  "status.waiting_quota": "queued",
  "run.started": "running",
  "run.succeeded": "succeeded",
  "run.failed": "failed",
  "run.cancelled": "cancelled",
};

const TERMINAL_TYPES = new Set<RunEvent["type"]>(["run.succeeded", "run.failed", "run.cancelled"]);

function deriveState(initial: RunState, events: RunEvent[]): RunState {
  let state = initial;
  for (const event of events) {
    if (TERMINAL_TYPES.has(event.type)) {
      const data = event.data as Partial<CampaignTerminalData>;
      state = data.state ?? STATE_BY_EVENT[event.type] ?? state;
    } else if (event.type === "guardrail.blocked") {
      // G3 drops a source and continues; only G1 or G2 blocks end a run.
      if ((event.data as { stage?: string }).stage !== "G3") state = "blocked";
    } else if (event.type === "status.waiting_quota") {
      if (((event.data as { resource?: string }).resource ?? "runs") === "runs") state = "queued";
    } else if (STATE_BY_EVENT[event.type]) {
      state = STATE_BY_EVENT[event.type] ?? state;
    } else if (state === "queued") {
      state = "running";
    }
  }
  return isTerminalState(initial) && !isTerminalState(state) ? initial : state;
}

function findingKey(f: { ruleId: string; region?: unknown; messageKey?: string }): string {
  return `${f.ruleId}|${JSON.stringify(f.region ?? null)}|${f.messageKey ?? ""}`;
}

function fromDetail(detail: CampaignRunDetail | null): Map<string, CandidateModel> {
  const map = new Map<string, CandidateModel>();
  for (const c of detail?.candidates ?? []) {
    const verdicts = c.verdicts ?? [];
    const last = verdicts.at(-1);
    const findings: ListedFinding[] = [];
    const seen = new Set<string>();
    for (const verdict of verdicts) {
      for (const f of verdict.findings ?? ([] as Finding[])) {
        const key = findingKey(f);
        if (seen.has(key)) continue;
        seen.add(key);
        findings.push(f);
      }
    }
    map.set(c.candidateId, {
      candidateId: c.candidateId,
      index: c.index,
      loop: c.loop,
      stage: c.stage,
      presetId: c.presetId,
      composited: c.composited,
      status: c.status,
      findings,
      verdict: last
        ? {
            candidateId: c.candidateId,
            stage: c.stage === "draft" ? "in_loop" : "final",
            loop: c.loop,
            verdict: last.verdict,
            score: last.score,
            judge: last.judge,
          }
        : null,
      chips: c.chips ?? [],
    });
  }
  return map;
}

/**
 * Folds the stored campaign detail and the live events into one view model.
 * Events are applied in seq order on top of the detail, so a reload or a
 * resumed stream rebuilds the same state (FR-061).
 */
export function buildCampaignModel(
  run: Run,
  detail: CampaignRunDetail | null,
  events: RunEvent[],
): CampaignModel {
  const candidates = fromDetail(detail);
  let pickRequested: PickRequestedData | null = null;
  let pickReceived: PickReceivedData | null = null;
  let loop: LoopIterationData | null = null;
  let copyReady: CopyReadyData | null = null;
  let terminalData: CampaignTerminalData | null = null;
  let waiting: WaitingQuotaData | null = null;
  let styleRefs: StyleRefsSelectedData | null = null;

  for (const event of events) {
    switch (event.type) {
      case "candidate.ready": {
        const data = event.data as unknown as CandidateReadyData;
        const prev = candidates.get(data.candidateId);
        candidates.set(data.candidateId, {
          candidateId: data.candidateId,
          index: data.index,
          loop: data.loop,
          stage: data.stage,
          presetId: data.presetId,
          composited: data.composited,
          safety: data.safety,
          status: prev?.status ?? "ready",
          findings: prev?.findings ?? [],
          verdict: prev?.verdict ?? null,
          chips: prev?.chips ?? [],
        });
        break;
      }
      case "guardian.finding": {
        const data = event.data as unknown as GuardianFindingData;
        const target = candidates.get(data.candidateId);
        if (target && !target.findings.some((f) => findingKey(f) === findingKey(data))) {
          target.findings = [...target.findings, data];
        }
        break;
      }
      case "guardian.verdict": {
        const data = event.data as unknown as GuardianVerdictData;
        const target = candidates.get(data.candidateId);
        if (target) target.verdict = data;
        break;
      }
      case "pick.requested":
        pickRequested = event.data as unknown as PickRequestedData;
        pickReceived = null;
        break;
      case "pick.received": {
        pickReceived = event.data as unknown as PickReceivedData;
        const picked = candidates.get(pickReceived.candidateId);
        if (picked) picked.status = "picked";
        break;
      }
      case "loop.iteration":
        loop = event.data as unknown as LoopIterationData;
        break;
      case "copy.ready":
        copyReady = event.data as unknown as CopyReadyData;
        break;
      case "status.waiting_quota":
        waiting = event.data as unknown as WaitingQuotaData;
        break;
      case "campaign.style_refs_selected":
        styleRefs = event.data as unknown as StyleRefsSelectedData;
        break;
      case "run.succeeded":
      case "run.failed":
      case "run.cancelled":
        terminalData = event.data as unknown as CampaignTerminalData;
        break;
      default:
        break;
    }
    if (event.type !== "status.waiting_quota") waiting = null;
  }

  const state = deriveState(run.state, events);
  const terminal = isTerminalState(state);
  const result = terminalData?.result ?? detail?.result ?? null;
  const detailAwaiting = events.length === 0 && detail?.pick?.state === "awaiting";
  const awaitingPick = !terminal && ((pickRequested !== null && pickReceived === null) || detailAwaiting);
  const pickExpiresAt = pickRequested?.expiresAt ?? detail?.pick?.expiresAt ?? null;
  const loopCap = loop?.cap ?? result?.loopCap ?? detail?.profile?.loopCap ?? 2;

  const ordered = [...candidates.values()].sort((a, b) =>
    a.loop !== b.loop ? a.loop - b.loop : a.index - b.index,
  );
  if (result?.candidateId) {
    const best = candidates.get(result.candidateId);
    if (best && best.status !== "picked") best.status = best.stage === "final" ? "final" : "best";
  }

  let focusCandidateId: string | null = result?.candidateId ?? null;
  if (!focusCandidateId) {
    const later = ordered.filter((c) => c.stage !== "draft");
    focusCandidateId =
      later.at(-1)?.candidateId ?? pickReceived?.candidateId ?? detail?.pick?.candidateId ?? null;
  }

  return {
    state,
    terminal,
    candidates: ordered,
    pickRequested,
    pickReceived,
    awaitingPick,
    pickExpiresAt,
    loop,
    loopCap,
    copyReady,
    terminalData,
    result,
    waiting: terminal ? null : waiting,
    focusCandidateId,
    styleRefs,
  };
}

/** Draft candidates offered in the contact sheet, in the order of `pick.requested`. */
export function sheetCandidates(model: CampaignModel): CandidateModel[] {
  const ids = model.pickRequested?.candidateIds;
  if (ids && ids.length > 0) {
    return ids
      .map((id) => model.candidates.find((c) => c.candidateId === id))
      .filter((c): c is CandidateModel => !!c);
  }
  return model.candidates.filter((c) => c.stage === "draft");
}
