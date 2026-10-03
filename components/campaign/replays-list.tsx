"use client";

import { useState, useTransition } from "react";

import { useLocale, useTranslations } from "next-intl";
import Link from "next/link";
import { useRouter } from "next/navigation";

import { Play, Trash2 } from "lucide-react";

import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { unpinCampaignReplay } from "@/lib/actions/campaign/replays.actions";
import { startCampaignRun } from "@/lib/actions/campaign/start.actions";
import { localizeError } from "@/lib/i18n/error-message";
import { formatDateTime } from "@/lib/i18n/format";
import { DEFAULT_LOCALE, isLocale } from "@/lib/i18n/locale";
import { studioRunHref } from "@/lib/nav/seller-menu";
import type { Replay } from "@/lib/types/campaign";

import { ReplayBadge } from "./replay-badge";

function ReplayRow({
  replay,
  canPlay,
  canManage,
  onError,
}: {
  replay: Replay;
  canPlay: boolean;
  canManage: boolean;
  onError: (error: ActionErrorPayload | null) => void;
}) {
  const t = useTranslations("replays");
  const rawLocale = useLocale();
  const locale = isLocale(rawLocale) ? rawLocale : DEFAULT_LOCALE;
  const router = useRouter();
  const [playing, startPlaying] = useTransition();
  const [removing, startRemoving] = useTransition();

  function play() {
    onError(null);
    startPlaying(async () => {
      const result = await startCampaignRun({
        kind: "campaign_replay",
        input: { replayId: replay.replayId },
      });
      if (result.ok) router.push(studioRunHref(result.data.runId));
      else onError(result.error);
    });
  }

  function remove() {
    onError(null);
    startRemoving(async () => {
      const result = await unpinCampaignReplay(replay.replayId);
      if (!result.ok) onError(result.error);
      else router.refresh();
    });
  }

  return (
    <li className="flex flex-col gap-3 rounded-lg border border-neutral-stroke2 bg-card p-4">
      <div className="flex min-w-0 flex-1 flex-col gap-1">
        <p className="flex flex-wrap items-center gap-2">
          <span className="min-w-0 truncate text-subtitle font-semibold text-neutral-fg1">{replay.label}</span>
          <ReplayBadge />
        </p>
        <p className="text-caption text-neutral-fg3">
          {t("pinnedAt", { time: formatDateTime(replay.pinnedAt, locale) })}
          {" \u00b7 "}
          {t("duration", { seconds: replay.durationS })}
        </p>
        <Link
          href={studioRunHref(replay.sourceRunId)}
          className="inline-flex min-h-11 items-center self-start rounded-sm font-mono text-caption text-brand-foreground underline-offset-2 outline-hidden focus-ring hover:underline"
        >
          {t("source", { runId: replay.sourceRunId })}
        </Link>
      </div>
      <div className="mt-auto flex flex-wrap gap-2">
        {canPlay ? (
          <Button type="button" variant="dark" className="flex-1 sm:flex-none" disabled={playing} onClick={play}>
            <Play aria-hidden />
            {playing ? t("playing") : t("play")}
          </Button>
        ) : null}
        {canManage ? (
          <AlertDialog>
            <AlertDialogTrigger asChild>
              <Button type="button" variant="subtle" disabled={removing}>
                <Trash2 aria-hidden />
                {removing ? t("unpinning") : t("unpin")}
              </Button>
            </AlertDialogTrigger>
            <AlertDialogContent>
              <AlertDialogHeader>
                <AlertDialogTitle>{t("unpinTitle")}</AlertDialogTitle>
                <AlertDialogDescription>{t("unpinBody")}</AlertDialogDescription>
              </AlertDialogHeader>
              <AlertDialogFooter>
                <AlertDialogCancel className="min-h-11">{t("unpinKeep")}</AlertDialogCancel>
                <AlertDialogAction className="min-h-11" onClick={remove}>
                  {t("unpinConfirm")}
                </AlertDialogAction>
              </AlertDialogFooter>
            </AlertDialogContent>
          </AlertDialog>
        ) : null}
      </div>
    </li>
  );
}

/** Pinned replays with play (owner and demo) and unpin (owner only) (FR-067, FR-068). */
export function ReplaysList({
  items,
  canPlay,
  canManage,
}: {
  items: Replay[];
  canPlay: boolean;
  canManage: boolean;
}) {
  const te = useTranslations("errors");
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  return (
    <div className="flex flex-col gap-3">
      {error ? <MessageBar intent="error">{localizeError(te, error)}</MessageBar> : null}
      <ul className="grid gap-3 sm:grid-cols-2">
        {items.map((replay) => (
          <ReplayRow
            key={replay.replayId}
            replay={replay}
            canPlay={canPlay}
            canManage={canManage}
            onError={setError}
          />
        ))}
      </ul>
    </div>
  );
}
