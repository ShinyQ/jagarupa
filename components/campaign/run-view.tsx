"use client";

import { useEffect, useId, useMemo, useState } from "react";

import dynamic from "next/dynamic";
import { useLocale, useTranslations } from "next-intl";
import Link from "next/link";

import { Hourglass } from "lucide-react";

import { useEngineText } from "@/components/images/use-engine-text";
import { RunStatusBadge } from "@/components/runs/run-status-badge";
import { MessageBar } from "@/components/ui/message-bar";
import { getCampaignRun } from "@/lib/actions/campaign/detail.actions";
import type { Run, RunEvent } from "@/lib/actions/runs/runs.types";
import type { ApprovalRequest } from "@/lib/types/approval";
import { useRunEvents } from "@/lib/hooks/use-run-events";
import { DEFAULT_LOCALE, isLocale } from "@/lib/i18n/locale";
import type { CampaignRunDetail } from "@/lib/types/campaign";
import { ENGINE_LABEL_KEYS } from "@/lib/types/images";

import { FindingOverlay } from "./finding-overlay";
import { FindingsList } from "./findings-list";
import { CandidateImage } from "./candidate-image";
import { LoopIndicator } from "./loop-indicator";
import { ReplayBadge } from "./replay-badge";
import { buildCampaignModel, sheetCandidates } from "./run-model";
import { CampaignTimeline } from "./run-timeline";
import { ConnectionStatus } from "./run-timeline/connection-status";
import type { RendererContext } from "./run-timeline/renderers";
import { useCampaignText } from "./use-campaign-text";

// Heavy parts load on demand to keep the seller first-load JS budget (FR-032).
const ContactSheet = dynamic(() => import("./contact-sheet").then((m) => m.ContactSheet));
const ResultView = dynamic(() => import("./result-view").then((m) => m.ResultView));
const CancelDialog = dynamic(() => import("./cancel-dialog").then((m) => m.CancelDialog));
const ApprovalPanel = dynamic(() =>
  import("@/components/approval/approval-panel").then((m) => m.ApprovalPanel),
);

const NO_EVENTS: RunEvent[] = [];

/**
 * Seller campaign run (T039, T057, T058, T061): one column on phones, two
 * panes from `md` (timeline left; contact sheet, candidate with findings and
 * the result right). Events stream through `use-run-events`; after the terminal
 * event, or when events expired, the stored detail fills the summary.
 */
export function CampaignRunView({
  run,
  initialDetail,
  canCancel,
  canPin,
  demo,
  initialApproval = null,
}: {
  run: Run;
  initialDetail: CampaignRunDetail | null;
  /** 010: approval view of the result, loaded by the page. */
  initialApproval?: ApprovalRequest | null;
  canCancel: boolean;
  canPin: boolean;
  demo: boolean;
}) {
  const t = useTranslations();
  const { presetLabel } = useCampaignText();
  const { engineLabel } = useEngineText();
  const rawLocale = useLocale();
  const locale = isLocale(rawLocale) ? rawLocale : DEFAULT_LOCALE;
  const headingId = useId();
  const eventsEnabled = initialDetail?.eventsAvailable !== false;
  const stream = useRunEvents(run.runId, { enabled: eventsEnabled });
  const events = eventsEnabled ? stream.events : NO_EVENTS;
  const [detail, setDetail] = useState<CampaignRunDetail | null>(initialDetail);
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const model = useMemo(() => buildCampaignModel(run, detail, events), [run, detail, events]);
  const replay = (detail?.kind ?? run.kind) === "campaign_replay";
  const expired = !eventsEnabled || stream.errorCode === "RUN_HISTORY_EXPIRED";

  // Refresh the stored detail (copy, result, verdicts) once the run ends.
  const terminalSeq = model.terminal ? (events.at(-1)?.seq ?? 0) : null;
  useEffect(() => {
    if (terminalSeq === null) return;
    let cancelled = false;
    void getCampaignRun(run.runId).then((result) => {
      if (!cancelled && result.ok) setDetail(result.data);
    });
    return () => {
      cancelled = true;
    };
  }, [terminalSeq, run.runId]);

  const shownGenerations = useMemo(() => {
    const ids = new Set<string>();
    for (const event of events) {
      if (event.type === "candidate.ready" && typeof event.data.generationId === "string") {
        ids.add(event.data.generationId);
      }
    }
    return ids;
  }, [events]);

  const ctx: RendererContext = {
    runId: run.runId,
    shownGenerations,
    candidateNumber: (id) => (model.candidates.find((c) => c.candidateId === id)?.index ?? 0) + 1,
    presetOf: (id) => model.candidates.find((c) => c.candidateId === id)?.presetId ?? null,
    onSelectCandidate: model.awaitingPick ? undefined : setSelectedId,
  };

  const sheet = sheetCandidates(model);
  const showSheet = sheet.length > 1 && (model.awaitingPick || (model.terminal && !replay && !demo) || replay);
  const focusId = selectedId ?? model.focusCandidateId;
  const focus = focusId ? (model.candidates.find((c) => c.candidateId === focusId) ?? null) : null;
  const showResult = model.terminal || (expired && !!detail);
  const waitingEngine =
    model.waiting?.resource && ENGINE_LABEL_KEYS[model.waiting.resource] ? model.waiting.resource : null;

  const rightPane = (
    <div className="flex flex-col gap-4">
      {showResult ? (
        <ResultView
          runId={run.runId}
          model={model}
          copy={detail?.copy ?? null}
          replay={replay}
          canPin={canPin}
          demo={demo}
        />
      ) : null}
      {showResult ? (
        <ApprovalPanel runId={run.runId} initial={initialApproval} refreshKey={terminalSeq} />
      ) : null}
      {showSheet ? (
        <ContactSheet
          runId={run.runId}
          candidates={sheet}
          awaiting={model.awaitingPick}
          pickRequested={model.pickRequested}
          expiresAt={model.pickExpiresAt}
          pickedId={model.pickReceived?.candidateId ?? detail?.pick?.candidateId ?? null}
          replay={replay}
          demo={demo}
          finished={model.terminal}
        />
      ) : null}
      {!showResult && focus && !model.awaitingPick ? (
        <section className="flex flex-col gap-3 rounded-lg border border-neutral-stroke2 bg-card p-4" aria-label={t("studio.run.imagePane")}>
          <h2 className="text-subtitle font-semibold text-neutral-fg1">
            {t("contactSheet.candidate", { n: focus.index + 1 })}
            <span className="ml-2 text-body font-normal text-neutral-fg2">{presetLabel(focus.presetId)}</span>
          </h2>
          <CandidateImage
            layout="pane"
            runId={run.runId}
            candidateId={focus.candidateId}
            alt={t("contactSheet.imageAlt", { n: focus.index + 1, preset: presetLabel(focus.presetId) })}
          >
            <FindingOverlay findings={focus.findings} />
          </CandidateImage>
          <FindingsList findings={focus.findings} />
        </section>
      ) : null}
      {!showResult && !showSheet && !focus ? (
        <p className="hidden rounded-lg border border-neutral-stroke2 bg-card p-4 text-body text-neutral-fg2 md:block">
          {t("studio.run.imagePaneEmpty")}
        </p>
      ) : null}
    </div>
  );

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col gap-2 rounded-lg border border-neutral-stroke2 bg-card p-4">
        <div className="flex flex-wrap items-center gap-2">
          <RunStatusBadge state={model.state} />
          {replay ? <ReplayBadge /> : null}
          {model.loop ? <LoopIndicator loop={model.loop.loop} cap={model.loopCap} /> : null}
          {eventsEnabled && !expired ? <ConnectionStatus status={stream.status} className="ml-auto" /> : null}
        </div>
        <p className="truncate font-mono text-caption text-neutral-fg3">{run.runId}</p>
        {model.waiting ? (
          <MessageBar intent="warning" icon={<Hourglass />}>
            {waitingEngine
              ? t("images.waiting.engine", { engine: engineLabel(waitingEngine), position: model.waiting.position })
              : t("timeline.queued", { position: model.waiting.position })}
          </MessageBar>
        ) : null}
        {stream.errorCode === "NOT_FOUND" ? (
          <MessageBar intent="error">{t("timeline.notFound")}</MessageBar>
        ) : null}
        {canCancel && !model.terminal && !expired ? <CancelDialog runId={run.runId} /> : null}
      </div>

      <div className="grid gap-4 md:grid-cols-2 md:items-start">
        <div className="order-2 flex flex-col gap-2 md:order-1">
          <h2 id={headingId} className="text-body font-semibold text-neutral-fg1">
            {t("timeline.title")}
          </h2>
          {expired ? (
            <p className="rounded-lg border border-neutral-stroke2 bg-card p-4 text-body text-neutral-fg2">
              {t("timeline.expired")}
            </p>
          ) : (
            <CampaignTimeline events={events} ctx={ctx} locale={locale} headingId={headingId} />
          )}
          <Link
            href={`/app/runs/${encodeURIComponent(run.runId)}`}
            className="inline-flex min-h-11 items-center self-start rounded-sm text-caption text-brand-foreground underline-offset-2 outline-hidden focus-ring hover:underline"
          >
            {t("studio.run.openGeneric")}
          </Link>
        </div>
        <div className="order-1 md:sticky md:top-4 md:order-2">{rightPane}</div>
      </div>
    </div>
  );
}
