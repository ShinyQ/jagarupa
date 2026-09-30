"use client";

import type { ReactNode } from "react";

import {
  CheckCircle2,
  Circle,
  CircleDot,
  MinusCircle,
  RotateCcw,
  ShieldAlert,
  XCircle,
} from "lucide-react";

import { EngineSwitchedEvent } from "@/components/images/timeline/engine-switched";
import { ImagePartialEvent } from "@/components/images/timeline/image-partial";
import { useEngineText } from "@/components/images/use-engine-text";
import type {
  GuardrailBlockedData,
  ProgressData,
  RunEvent,
  WaitingQuotaData,
} from "@/lib/actions/runs/runs.types";
import { formatRupiah } from "@/lib/i18n/format";
import type {
  AgentStatus,
  AgentStepData,
  CampaignTerminalData,
  CandidateReadyData,
  CopyReadyData,
  GuardianFindingData,
  GuardianVerdictData,
  LoopIterationData,
  PickReceivedData,
  PickRequestedData,
  StyleRefsSelectedData,
} from "@/lib/types/campaign";
import {
  ENGINE_LABEL_KEYS,
  type EngineSwitchedData,
  type ImageGeneratedData,
  type ImagePartialData,
} from "@/lib/types/images";
import { cn } from "@/lib/utils";

import { CandidateImage } from "../candidate-image";
import { ComposerAssetReadyEvent } from "../timeline/renderers/composer-asset-ready";
import { ComposerCompletedEvent } from "../timeline/renderers/composer-completed";
import { SEVERITY_TAG } from "../finding-overlay";
import { LoopIndicator } from "../loop-indicator";
import { ReferencesStep } from "../references-step";
import { StyleRefsSelected } from "../style-refs-selected";
import { useCampaignText } from "../use-campaign-text";

export type RendererContext = {
  runId: string;
  /** Generation ids whose composited candidate is already on screen. */
  shownGenerations: Set<string>;
  candidateNumber: (candidateId: string) => number;
  presetOf: (candidateId: string) => string | null;
  onSelectCandidate?: (candidateId: string) => void;
};

type Renderer = (props: { event: RunEvent; ctx: RendererContext }) => ReactNode;

const STATUS_ICON: Record<AgentStatus, { Icon: typeof Circle; className: string }> = {
  started: { Icon: CircleDot, className: "text-brand-foreground" },
  completed: { Icon: CheckCircle2, className: "text-status-success-fg" },
  skipped: { Icon: MinusCircle, className: "text-neutral-fg3" },
  retrying: { Icon: RotateCcw, className: "text-status-warning-fg" },
  failed: { Icon: XCircle, className: "text-status-danger-fg" },
};

function Line({ icon, children, className }: { icon?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <div className={cn("flex items-start gap-2", className)}>
      {icon ? <span className="mt-0.5 shrink-0 [&_svg]:size-4">{icon}</span> : null}
      <div className="min-w-0 flex-1">{children}</div>
    </div>
  );
}

function Meta({ children }: { children: ReactNode }) {
  return <p className="text-caption text-neutral-fg3">{children}</p>;
}

const AgentStep: Renderer = ({ event }) => {
  const { t, messageFor } = useCampaignText();
  const data = event.data as unknown as AgentStepData;
  const { Icon, className } = STATUS_ICON[data.status] ?? STATUS_ICON.started;
  const fallback = `timeline.agent.${data.agent}.${data.status}`;
  const text = messageFor(data.messageKey, data.params, t.has(fallback) ? fallback : "timeline.stepFallback");
  const meta: string[] = [];
  if (data.degraded) meta.push(t("timeline.degraded"));
  if (typeof data.durationMs === "number" && data.status !== "started") {
    meta.push(t("timeline.duration", { seconds: Math.max(1, Math.round(data.durationMs / 1000)) }));
  }
  const reason = data.reasonCode && t.has(`errors.${data.reasonCode}`) ? t(`errors.${data.reasonCode}`) : null;
  const phaseKey = data.agent === "guardian" && data.phase ? `guardian.phases.${data.phase}` : null;
  if (phaseKey && t.has(phaseKey)) meta.unshift(t(phaseKey));
  return (
    <Line icon={<Icon aria-hidden strokeWidth={1.5} className={className} />}>
      <p>{text}</p>
      {reason ? <Meta>{reason}</Meta> : null}
      {meta.length > 0 ? <Meta>{meta.join(" \u00b7 ")}</Meta> : null}
      {data.agent === "references" && data.status === "completed" ? (
        <ReferencesStep params={data.params} />
      ) : null}
    </Line>
  );
};

const Progress: Renderer = ({ event }) => {
  const { messageFor } = useCampaignText();
  const data = event.data as unknown as ProgressData;
  return (
    <p className="text-body font-semibold text-neutral-fg1">
      {messageFor(data.messageKey, data.params, "timeline.stepFallback")}
    </p>
  );
};

const Accepted: Renderer = ({ event }) => {
  const { t } = useCampaignText();
  return <p>{t("timeline.accepted", { credits: Number(event.data.estimatedCredits ?? 0) })}</p>;
};

const Started: Renderer = () => {
  const { t } = useCampaignText();
  return <p>{t("timeline.started")}</p>;
};

const WaitingQuota: Renderer = ({ event }) => {
  const { t } = useCampaignText();
  const { engineLabel } = useEngineText();
  const data = event.data as unknown as WaitingQuotaData;
  if (data.resource && ENGINE_LABEL_KEYS[data.resource]) {
    return <p>{t("images.waiting.engine", { engine: engineLabel(data.resource), position: data.position })}</p>;
  }
  return <p>{t("timeline.queued", { position: data.position })}</p>;
};

const Blocked: Renderer = ({ event }) => {
  const { t, errorText } = useCampaignText();
  const data = event.data as unknown as GuardrailBlockedData;
  if (data.stage === "G3") {
    return (
      <Line icon={<ShieldAlert aria-hidden strokeWidth={1.5} className="text-status-warning-fg" />}>
        <p>{t("timeline.g3Notice")}</p>
      </Line>
    );
  }
  const extra = errorText(data.reasonCode);
  return (
    <Line icon={<ShieldAlert aria-hidden strokeWidth={1.5} className="text-status-danger-fg" />}>
      <p>{t("timeline.blocked")}</p>
      {extra ? <Meta>{extra}</Meta> : null}
    </Line>
  );
};

const CandidateReady: Renderer = ({ event, ctx }) => {
  const { t, presetLabel } = useCampaignText();
  const data = event.data as unknown as CandidateReadyData;
  const preset = presetLabel(data.presetId);
  const n = data.index + 1;
  const key =
    data.stage === "final"
      ? "timeline.candidateFinal"
      : data.stage === "refine"
        ? "timeline.candidateRefine"
        : "timeline.candidateReady";
  const thumb = (
    <CandidateImage
      runId={ctx.runId}
      candidateId={data.candidateId}
      alt={t("contactSheet.imageAlt", { n, preset })}
      className="w-24"
      layout="timeline"
    />
  );
  return (
    <div className="flex flex-col gap-2">
      <p>{t(key, { n, preset })}</p>
      {data.safety === "needs_review" ? (
        <Meta>{t("timeline.candidateNeedsReview")}</Meta>
      ) : null}
      {ctx.onSelectCandidate ? (
        <button
          type="button"
          className="w-24 rounded-md outline-hidden focus-ring"
          aria-label={t("contactSheet.open", { n })}
          onClick={() => ctx.onSelectCandidate?.(data.candidateId)}
        >
          {thumb}
        </button>
      ) : (
        thumb
      )}
    </div>
  );
};

const PickRequested: Renderer = ({ event }) => {
  const { t } = useCampaignText();
  const data = event.data as unknown as PickRequestedData;
  const saving = data.n < 4 && data.nReason && data.nReason !== "default";
  return (
    <div>
      <p className="font-semibold">{t("timeline.pickRequested", { n: data.candidateIds.length })}</p>
      {saving ? <Meta>{t("contactSheet.savingQuota", { n: data.n })}</Meta> : null}
    </div>
  );
};

const PickReceived: Renderer = ({ event, ctx }) => {
  const { t } = useCampaignText();
  const data = event.data as unknown as PickReceivedData;
  const n = ctx.candidateNumber(data.candidateId);
  return <p>{data.auto ? t("timeline.pickAuto", { n }) : t("timeline.pickReceived", { n })}</p>;
};

const FindingEvent: Renderer = ({ event }) => {
  const { t, findingNote } = useCampaignText();
  const data = event.data as unknown as GuardianFindingData;
  return (
    <div className="flex items-start gap-2">
      <span
        className={cn(
          "mt-0.5 shrink-0 rounded-[2px] px-1 text-caption font-semibold",
          SEVERITY_TAG[data.severity],
        )}
      >
        {t(`findings.ui.severity.${data.severity}`)}
      </span>
      <div className="min-w-0">
        <p>{findingNote(data.ruleId, data.messageKey, data.params)}</p>
        <Meta>
          <span className="font-mono">{data.ruleId}</span>
          {" \u00b7 "}
          {t(`findings.ui.fix.${data.fix}`)}
        </Meta>
      </div>
    </div>
  );
};

const VerdictEvent: Renderer = ({ event }) => {
  const { t } = useCampaignText();
  const data = event.data as unknown as GuardianVerdictData;
  const tone =
    data.verdict === "pass"
      ? "text-status-success-fg"
      : data.verdict === "fail"
        ? "text-status-danger-fg"
        : "text-status-warning-fg";
  return (
    <div>
      <p className={cn("font-semibold", tone)}>{t(`timeline.verdict.${data.verdict}`)}</p>
      {typeof data.score === "number" ? <Meta>{t("timeline.score", { score: data.score })}</Meta> : null}
    </div>
  );
};

const LoopEvent: Renderer = ({ event }) => {
  const { t } = useCampaignText();
  const data = event.data as unknown as LoopIterationData;
  return (
    <div className="flex flex-col gap-1">
      <LoopIndicator loop={data.loop} cap={data.cap} />
      <Meta>
        {data.reason === "guardian_regenerate"
          ? t("timeline.loopReason.guardian_regenerate", { rules: (data.ruleIds ?? []).join(", ") || "-" })
          : t("timeline.loopReason.content_filter_retry")}
      </Meta>
    </div>
  );
};

const CopyReady: Renderer = ({ event }) => {
  const { t } = useCampaignText();
  const data = event.data as unknown as CopyReadyData;
  return <p>{data.flagged ? t("timeline.copyFlagged") : t("timeline.copyReady")}</p>;
};

const StyleRefsEvent: Renderer = ({ event }) => (
  <StyleRefsSelected data={event.data as unknown as StyleRefsSelectedData} showTitle />
);

const Partial: Renderer = ({ event, ctx }) => {
  const data = event.data as unknown as ImagePartialData;
  return <ImagePartialEvent data={data} showImage={!ctx.shownGenerations.has(data.generationId)} />;
};

const Generated: Renderer = ({ event }) => {
  const { t, engineLabel } = useEngineText();
  const data = event.data as unknown as ImageGeneratedData;
  const stageKey = `images.generated.stage.${data.stage}`;
  return (
    <div>
      <p>
        {t("images.generated.event", {
          stage: t.has(stageKey) ? t(stageKey) : data.stage,
          engine: engineLabel(data.engineId),
        })}
      </p>
      {typeof data.costIdr === "number" ? (
        <Meta>{t("images.generated.cost", { idr: formatRupiah(data.costIdr) })}</Meta>
      ) : null}
    </div>
  );
};

const Switched: Renderer = ({ event }) => (
  <EngineSwitchedEvent data={event.data as unknown as EngineSwitchedData} />
);

const Terminal: Renderer = ({ event }) => {
  const { t, errorText } = useCampaignText();
  const data = event.data as unknown as CampaignTerminalData;
  const title =
    event.type === "run.succeeded"
      ? t("timeline.succeeded")
      : event.type === "run.failed"
        ? t("timeline.failed")
        : t("timeline.cancelled");
  const cost = data.result?.cost;
  const refunded = data.credits?.refunded ?? 0;
  return (
    <div>
      <p className="font-semibold">{title}</p>
      {event.type !== "run.succeeded" ? (
        errorText(data.code) ? <Meta>{errorText(data.code)}</Meta> : null
      ) : null}
      {cost ? (
        <Meta>
          {t("timeline.estimateVsActual", {
            estimate: formatRupiah(cost.estimateIdr),
            actual: formatRupiah(cost.idr),
          })}
        </Meta>
      ) : null}
      {refunded > 0 ? <Meta>{t("timeline.refunded", { credits: refunded })}</Meta> : null}
    </div>
  );
};

const ComposerAssetReady: Renderer = ({ event, ctx }) => (
  <ComposerAssetReadyEvent event={event} runId={ctx.runId} />
);

const ComposerCompleted: Renderer = ({ event }) => <ComposerCompletedEvent event={event} />;

/** Renderer registry keyed by event type (R15). Unknown types use the fallback text. */
export const TIMELINE_RENDERERS: Partial<Record<RunEvent["type"], Renderer>> = {
  "run.accepted": Accepted,
  "run.started": Started,
  "run.progress": Progress,
  "status.waiting_quota": WaitingQuota,
  "guardrail.blocked": Blocked,
  "run.succeeded": Terminal,
  "run.failed": Terminal,
  "run.cancelled": Terminal,
  "image.engine_switched": Switched,
  "image.partial": Partial,
  "image.generated": Generated,
  "agent.step": AgentStep,
  "candidate.ready": CandidateReady,
  "pick.requested": PickRequested,
  "pick.received": PickReceived,
  "guardian.finding": FindingEvent,
  "guardian.verdict": VerdictEvent,
  "loop.iteration": LoopEvent,
  "copy.ready": CopyReady,
  "campaign.style_refs_selected": StyleRefsEvent,
  "composer.asset_ready": ComposerAssetReady,
  "composer.completed": ComposerCompleted,
};

export function Fallback() {
  const { t } = useCampaignText();
  return <p>{t("timeline.stepFallback")}</p>;
}
