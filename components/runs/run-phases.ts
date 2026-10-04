import type { RunEvent, RunState } from "@/lib/actions/runs/runs.types";

import { isCampaignKind } from "./run-kind-label";

/*
  Groups a run's raw event log into a handful of named phases for the seller
  (017 polish B6). Promos: prepare, images, pick, check, compose, done. Other
  runs: prepare, work, done. Phases only move forward: an event that maps to
  an earlier phase (for example a fix round that briefs the art director
  again) stays in the phase the run has already reached.
*/

export type PhaseId = "prepare" | "images" | "pick" | "check" | "compose" | "work" | "done";
export type PhaseStatus = "done" | "active" | "pending" | "stopped";

export type RunPhase = {
  id: PhaseId;
  status: PhaseStatus;
  events: RunEvent[];
  /** Milliseconds from this phase's first event to the next phase's first event. */
  durationMs: number | null;
  startTs: string | null;
};

const CAMPAIGN_PHASES: PhaseId[] = ["prepare", "images", "pick", "check", "compose", "done"];
const SYSTEM_PHASES: PhaseId[] = ["prepare", "work", "done"];

const PROGRESS_STEP: Record<string, PhaseId> = {
  "campaign.admitted": "prepare",
  "campaign.draft_stage": "images",
  "campaign.awaiting_pick": "pick",
  "campaign.refine": "check",
  "campaign.copy": "compose",
  "campaign.compose": "compose",
  "campaign.save": "compose",
};

const AGENT_PHASE: Record<string, PhaseId> = {
  brief: "prepare",
  brand_knowledge: "prepare",
  references: "prepare",
  art_director: "prepare",
  image: "images",
  composite: "images",
  pick: "pick",
  refine_final: "check",
  guardian: "check",
  copywriter: "compose",
  composer: "compose",
  final_gate: "compose",
  save: "compose",
};

const TERMINAL = new Set(["run.succeeded", "run.failed", "run.cancelled"]);

function campaignPhase(event: RunEvent): PhaseId | null {
  const type = event.type;
  if (TERMINAL.has(type)) return "done";
  if (type === "run.accepted" || type === "run.started" || type === "campaign.style_refs_selected") {
    return "prepare";
  }
  if (type === "run.progress") return PROGRESS_STEP[String(event.data.step ?? "")] ?? null;
  if (type === "agent.step") return AGENT_PHASE[String(event.data.agent ?? "")] ?? null;
  if (type.startsWith("image.") || type === "candidate.ready") return "images";
  if (type.startsWith("pick.")) return "pick";
  if (type.startsWith("guardian.") || type === "loop.iteration") return "check";
  if (type === "copy.ready" || type.startsWith("composer.")) return "compose";
  return null;
}

function systemPhase(event: RunEvent): PhaseId | null {
  const type = event.type;
  if (TERMINAL.has(type)) return "done";
  if (type === "run.accepted" || type === "run.started") return "prepare";
  if (type === "status.waiting_quota") return null;
  return "work";
}

function ms(ts: string): number {
  const value = Date.parse(ts);
  return Number.isNaN(value) ? 0 : value;
}

export function groupRunPhases(kind: string, events: RunEvent[], state: RunState): RunPhase[] {
  const campaign = isCampaignKind(kind);
  const order = campaign ? CAMPAIGN_PHASES : SYSTEM_PHASES;
  const mapOf = campaign ? campaignPhase : systemPhase;
  const buckets = new Map<PhaseId, RunEvent[]>(order.map((id) => [id, []]));

  let current = 0;
  for (const event of events) {
    const mapped = mapOf(event);
    const index = mapped ? order.indexOf(mapped) : -1;
    if (index > current) current = index;
    buckets.get(order[current])?.push(event);
  }

  const terminal = state === "succeeded" || state === "failed" || state === "blocked" || state === "cancelled";
  const reached = order.filter((id) => (buckets.get(id)?.length ?? 0) > 0);
  const lastWork = [...reached].reverse().find((id) => id !== "done") ?? null;

  const phases: RunPhase[] = [];
  order.forEach((id, index) => {
    const bucket = buckets.get(id) ?? [];
    const has = bucket.length > 0;
    if (!has && id !== "done") {
      // Never reached (finished runs) or passed over (the engine picked on its own).
      if (terminal || order.slice(index + 1).some((later) => (buckets.get(later)?.length ?? 0) > 0)) return;
    }
    let status: PhaseStatus;
    if (id === "done") {
      status = terminal ? (state === "succeeded" ? "done" : "stopped") : "pending";
    } else if (!has) {
      status = "pending";
    } else if (id === lastWork && !terminal) {
      status = "active";
    } else if (id === lastWork && terminal && state !== "succeeded") {
      status = "stopped";
    } else {
      status = "done";
    }
    phases.push({ id, status, events: bucket, durationMs: null, startTs: bucket[0]?.ts ?? null });
  });

  const started = phases.filter((p) => p.startTs);
  for (let i = 0; i < started.length; i += 1) {
    const phase = started[i];
    if (phase.id === "done" || !phase.startTs) continue;
    const next = started[i + 1]?.startTs;
    if (next) phase.durationMs = Math.max(0, ms(next) - ms(phase.startTs));
    else if (phase.events.length > 1) {
      phase.durationMs = Math.max(0, ms(phase.events.at(-1)?.ts ?? phase.startTs) - ms(phase.startTs));
    }
  }
  return phases;
}

/** Whole-run duration from the first to the last event, or null before anything happened. */
export function runDurationMs(events: RunEvent[]): number | null {
  if (events.length < 2) return null;
  return Math.max(0, ms(events.at(-1)?.ts ?? "") - ms(events[0].ts));
}

/** Minutes and seconds parts of a duration, for `runs.phases.duration*` messages. */
export function durationParts(durationMs: number): { h: number; m: number; s: number } {
  const total = Math.round(durationMs / 1000);
  return { h: Math.floor(total / 3600), m: Math.floor((total % 3600) / 60), s: total % 60 };
}
