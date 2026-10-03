"use client";

import { useEffect, useState, useTransition } from "react";

import { useTranslations } from "next-intl";

import { Check, ChevronLeft, ChevronRight, Clock } from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
} from "@/components/ui/dialog";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { addReasonChips } from "@/lib/actions/campaign/chips.actions";
import { pickCandidate } from "@/lib/actions/campaign/pick.actions";
import { localizeError } from "@/lib/i18n/error-message";
import type { ChipId, ChipItem, PickRequestedData } from "@/lib/types/campaign";
import { cn } from "@/lib/utils";

import { CandidateImage } from "./candidate-image";
import { FindingOverlay } from "./finding-overlay";
import { ReasonChips } from "./reason-chips";
import { ReplayBadge } from "./replay-badge";
import type { CandidateModel } from "./run-model";
import { useCampaignText } from "./use-campaign-text";
import { ICON_STROKE, ICON_STROKE_BOLD } from "@/components/ui/icon-stroke";

function useSecondsLeft(expiresAt: string | null, active: boolean): number | null {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!active || !expiresAt) return;
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [active, expiresAt]);
  if (!expiresAt) return null;
  const end = Date.parse(expiresAt);
  if (Number.isNaN(end)) return null;
  return Math.max(0, Math.round((end - now) / 1000));
}

function mmss(seconds: number): string {
  const m = Math.floor(seconds / 60);
  const s = seconds % 60;
  return `${m}:${String(s).padStart(2, "0")}`;
}

/**
 * Pick 1 of N (US6, T065): thumbnails, full-screen view with preset label,
 * reason chips on any candidate, "Pilih ini", "Hemat kuota" notice, countdown
 * to the automatic pick and the duplicate pick conflict. Replays are view only.
 */
export function ContactSheet({
  runId,
  candidates,
  awaiting,
  pickRequested,
  expiresAt,
  pickedId,
  replay,
  demo,
  finished,
}: {
  runId: string;
  candidates: CandidateModel[];
  awaiting: boolean;
  pickRequested: PickRequestedData | null;
  expiresAt: string | null;
  pickedId: string | null;
  replay: boolean;
  demo: boolean;
  /** Run finished: chips can still be added (not for demo or replays). */
  finished: boolean;
}) {
  const t = useTranslations("contactSheet");
  const te = useTranslations("errors");
  const { presetLabel } = useCampaignText();
  const [openId, setOpenId] = useState<string | null>(null);
  const [chips, setChips] = useState<Record<string, ChipId[]>>({});
  const [localPick, setLocalPick] = useState<string | null>(null);
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [savedChips, setSavedChips] = useState(false);
  const [picking, startPicking] = useTransition();
  const [saving, startSaving] = useTransition();
  const secondsLeft = useSecondsLeft(expiresAt, awaiting);

  const picked = pickedId ?? localPick;
  const canPick = awaiting && !replay && !picked && secondsLeft !== 0;
  const canSaveChips = finished && !replay && !demo;
  const openIndex = candidates.findIndex((c) => c.candidateId === openId);
  const open = openIndex >= 0 ? candidates[openIndex] : null;
  const n = pickRequested?.n ?? candidates.length;
  const savingQuota = !!pickRequested && pickRequested.n < 4 && pickRequested.nReason && pickRequested.nReason !== "default";

  function chipItems(): ChipItem[] {
    return Object.entries(chips).flatMap(([candidateId, list]) =>
      list.map((chip) => ({ candidateId, chip })),
    );
  }

  function pick(candidateId: string) {
    setError(null);
    startPicking(async () => {
      const items = chipItems();
      const result = await pickCandidate(runId, {
        candidateId,
        ...(items.length > 0 ? { chips: items } : {}),
      });
      if (result.ok) {
        setLocalPick(candidateId);
        setOpenId(null);
      } else {
        setError(result.error);
      }
    });
  }

  function saveChips() {
    const items = chipItems();
    if (items.length === 0) return;
    setError(null);
    startSaving(async () => {
      const result = await addReasonChips(runId, items);
      if (result.ok) setSavedChips(true);
      else setError(result.error);
    });
  }

  function label(c: CandidateModel) {
    return t("imageAlt", { n: c.index + 1, preset: presetLabel(c.presetId) });
  }

  return (
    <section
      aria-label={t("sheetLabel")}
      className="@container flex flex-col gap-3 rounded-lg border border-neutral-stroke2 bg-card p-3 sm:p-4"
    >
      <div className="flex flex-wrap items-center gap-2">
        <h2 className="min-w-0 flex-1 text-title3 text-neutral-fg1">{t("title")}</h2>
        {replay ? <ReplayBadge /> : null}
      </div>
      {replay ? (
        <p className="text-caption text-neutral-fg2">{t("replayNote")}</p>
      ) : awaiting ? (
        <p className="text-caption text-neutral-fg2">{t("hint")}</p>
      ) : null}
      {savingQuota ? (
        <p className="text-caption font-semibold text-status-warning-fg">{t("savingQuota", { n })}</p>
      ) : null}
      {awaiting && secondsLeft !== null ? (
        <p className="inline-flex items-center gap-1 text-caption text-neutral-fg2" role="timer" aria-live="off">
          <Clock aria-hidden strokeWidth={ICON_STROKE} className="size-3.5" />
          {secondsLeft > 0 ? t("expires", { time: mmss(secondsLeft) }) : t("expired")}
        </p>
      ) : null}
      {awaiting ? <p className="text-caption text-neutral-fg3">{t("autoPickNote")}</p> : null}

      <ul className="grid grid-cols-1 gap-4 @sm:grid-cols-2 @3xl:grid-cols-3">
        {candidates.map((c) => {
          const isPicked = picked === c.candidateId;
          const count = chips[c.candidateId]?.length ?? 0;
          return (
            <li key={c.candidateId}>
              <button
                type="button"
                onClick={() => setOpenId(c.candidateId)}
                aria-label={t("open", { n: c.index + 1 })}
                className="group flex w-full flex-col gap-2 rounded-lg text-left outline-hidden focus-ring"
              >
                <CandidateImage
                  runId={runId}
                  candidateId={c.candidateId}
                  alt={label(c)}
                  layout="grid"
                  className={cn(
                    "transition-[outline-color] duration-150 ease-jr motion-reduce:transition-none",
                    isPicked
                      ? "outline-[3px] outline-offset-2 outline-primary"
                      : "outline-[3px] outline-offset-2 outline-transparent group-hover:outline-neutral-stroke1",
                  )}
                />
                <span className="flex min-h-6 items-center gap-1.5 px-0.5 text-body">
                  <span className="font-semibold text-neutral-fg1">{t("candidate", { n: c.index + 1 })}</span>
                  <span className="truncate text-caption text-neutral-fg3">{presetLabel(c.presetId)}</span>
                  {isPicked ? (
                    <span className="ml-auto inline-flex shrink-0 items-center gap-1 rounded-full bg-brand-subtle px-2 py-0.5 text-caption font-semibold text-brand-subtle-foreground">
                      <Check aria-hidden strokeWidth={ICON_STROKE_BOLD} className="size-3.5" />
                      {t("picked")}
                    </span>
                  ) : count > 0 ? (
                    <span className="ml-auto font-mono text-caption text-neutral-fg3">{`+${count}`}</span>
                  ) : null}
                </span>
              </button>
            </li>
          );
        })}
      </ul>

      {canSaveChips && chipItems().length > 0 ? (
        <Button type="button" variant="secondary" className="self-start" disabled={saving || savedChips} onClick={saveChips}>
          {savedChips ? t("chipsSaved") : t("chipsSave")}
        </Button>
      ) : null}
      {error ? <MessageBar intent="error">{localizeError(te, error)}</MessageBar> : null}

      <Dialog open={open !== null} onOpenChange={(value) => !value && setOpenId(null)}>
        {open ? (
          <DialogContent className="flex h-[100dvh] max-h-none w-full max-w-none flex-col gap-3 rounded-none p-4 sm:h-auto sm:max-h-[calc(100dvh-2rem)] sm:max-w-2xl sm:rounded-2xl sm:p-6">
            <DialogTitle>
              {t("candidate", { n: open.index + 1 })}
              <span className="ml-2 font-sans text-body font-normal text-neutral-fg2">{presetLabel(open.presetId)}</span>
            </DialogTitle>
            <DialogDescription className="sr-only">{label(open)}</DialogDescription>
            <CandidateImage
              runId={runId}
              candidateId={open.candidateId}
              alt={label(open)}
              className="mx-auto w-full max-w-[55dvh]"
              layout="full"
            >
              <FindingOverlay findings={open.findings} />
            </CandidateImage>
            {!replay && (awaiting || canSaveChips) ? (
              <div className="flex flex-col gap-1">
                <p className="text-body font-semibold text-neutral-fg1">{t("chipsLabel")}</p>
                <ReasonChips
                  label={t("chipsLabel")}
                  value={chips[open.candidateId] ?? []}
                  disabled={savedChips}
                  onChange={(next) => setChips((s) => ({ ...s, [open.candidateId]: next }))}
                />
                {demo ? <p className="text-caption text-neutral-fg3">{t("chipsDemo")}</p> : null}
              </div>
            ) : null}
            <div className="mt-auto flex flex-wrap items-center gap-2">
              <Button
                type="button"
                variant="outline"
                size="icon"
                disabled={openIndex <= 0}
                onClick={() => setOpenId(candidates[openIndex - 1]?.candidateId ?? null)}
                aria-label={t("previous")}
              >
                <ChevronLeft aria-hidden />
              </Button>
              <Button
                type="button"
                variant="outline"
                size="icon"
                disabled={openIndex >= candidates.length - 1}
                onClick={() => setOpenId(candidates[openIndex + 1]?.candidateId ?? null)}
                aria-label={t("next")}
              >
                <ChevronRight aria-hidden />
              </Button>
              {canPick ? (
                <Button
                  type="button"
                  size="lg"
                  className="ml-auto"
                  disabled={picking}
                  onClick={() => pick(open.candidateId)}
                >
                  <Check aria-hidden />
                  {picking ? t("picking") : t("pick")}
                </Button>
              ) : null}
            </div>
            {error ? <MessageBar intent="error">{localizeError(te, error)}</MessageBar> : null}
          </DialogContent>
        ) : null}
      </Dialog>
    </section>
  );
}
