"use client";

import { useState } from "react";

import { useTranslations } from "next-intl";
import Link from "next/link";

import { RotateCcw } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { MessageBar } from "@/components/ui/message-bar";
import { ProgressBar } from "@/components/ui/progress-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import {
  isLibraryCategory,
  LIBRARY_CATEGORIES,
  type LibraryCategory,
} from "@/lib/actions/library/library.types";
import {
  type ProgressData,
  RUN_ID_PATTERN,
  type TerminalData,
} from "@/lib/actions/runs/runs.types";
import type { RunStreamStatus } from "@/lib/hooks/use-run-events";
import type { UploadItem } from "@/lib/hooks/use-library-upload";
import { localizeError } from "@/lib/i18n/error-message";

import { AssetThumb } from "./asset-thumb";
import { QualityBadge } from "./quality-badge";

type Props = {
  items: UploadItem[];
  processed: number;
  total: number;
  running: boolean;
  streamStatus: RunStreamStatus;
  lastProgress: ProgressData | null;
  terminal: TerminalData | null;
  runId: string | null;
  canReingest: boolean;
  onReingest: (assetId: string) => Promise<ActionErrorPayload | null>;
};

/**
 * Live ingest timeline (FR-010, US1-2, US1-3): cards appear under their
 * category as `library.asset_processed` events arrive, with a batch counter.
 * Replays after reconnects are de-duplicated by `useRunEvents`.
 */
export function IngestTimeline({
  items,
  processed,
  total,
  running,
  streamStatus,
  lastProgress,
  terminal,
  runId,
  canReingest,
  onReingest,
}: Props) {
  const t = useTranslations("library");
  const tRoot = useTranslations();
  const te = useTranslations("errors");
  const [pendingIds, setPendingIds] = useState<string[]>([]);
  const [error, setError] = useState<ActionErrorPayload | null>(null);

  const results = items.filter((item) => item.assetId && item.result);
  const failedCount = results.filter(
    (item) => item.result?.status === "failed",
  ).length;
  const groups = new Map<LibraryCategory | "failed", UploadItem[]>();
  for (const item of results) {
    const key =
      item.result?.status === "failed" || item.result?.status === "quarantined"
        ? "failed"
        : isLibraryCategory(item.result?.category)
          ? item.result.category
          : "other";
    groups.set(key, [...(groups.get(key) ?? []), item]);
  }
  const order: Array<LibraryCategory | "failed"> = [
    ...LIBRARY_CATEGORIES,
    "failed",
  ];

  const progressText =
    lastProgress?.messageKey && tRoot.has(lastProgress.messageKey)
      ? tRoot(
          lastProgress.messageKey,
          lastProgress.params as Record<string, string | number>,
        )
      : null;

  const streamLabel =
    streamStatus === "live"
      ? t("timeline.live")
      : streamStatus === "reconnecting" || streamStatus === "connecting"
        ? t("timeline.reconnecting")
        : streamStatus === "closed"
          ? t("timeline.closed")
          : null;

  async function reingest(assetId: string) {
    setError(null);
    setPendingIds((current) => [...current, assetId]);
    const failure = await onReingest(assetId);
    setPendingIds((current) => current.filter((id) => id !== assetId));
    if (failure) setError(failure);
  }

  // 004: the first ingest may auto-start a brand kit run (FR-007).
  const followUpRunId = terminal?.result?.followUpRunId;
  const brandKitRunId =
    typeof followUpRunId === "string" && RUN_ID_PATTERN.test(followUpRunId)
      ? followUpRunId
      : null;

  const summary = !terminal
    ? null
    : terminal.state === "succeeded" && failedCount === 0
      ? { intent: "success" as const, text: t("timeline.done") }
      : terminal.state === "succeeded"
        ? { intent: "warning" as const, text: t("timeline.partial") }
        : { intent: "warning" as const, text: t("timeline.stopped") };

  return (
    <section aria-labelledby="ingest-timeline" className="flex flex-col gap-4">
      <Card className="p-4">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h2
            id="ingest-timeline"
            className="text-subtitle font-semibold text-neutral-fg1"
          >
            {t("timeline.title")}
          </h2>
          {streamLabel ? (
            <span className="text-caption text-neutral-fg3">{streamLabel}</span>
          ) : null}
        </div>
        <p
          className="mt-2 text-body text-neutral-fg1 tabular-nums"
          role="status"
          aria-live="polite"
        >
          {t("timeline.counter", { processed, total })}
        </p>
        <ProgressBar
          className="mt-2"
          value={total > 0 ? processed : 0}
          max={Math.max(total, 1)}
          aria-label={t("timeline.counter", { processed, total })}
        />
        {running && progressText ? (
          <p className="mt-2 text-caption text-neutral-fg2">{progressText}</p>
        ) : null}
        {running && processed === 0 && !progressText ? (
          <p className="mt-2 text-caption text-neutral-fg2">
            {t("timeline.waiting")}
          </p>
        ) : null}
        {summary ? (
          <MessageBar className="mt-3" intent={summary.intent}>
            {summary.text}
          </MessageBar>
        ) : null}
        {brandKitRunId ? (
          <MessageBar
            className="mt-3"
            intent="info"
            layout="multiline"
            actions={
              <Link
                href={`/app/brand/review?run=${brandKitRunId}`}
                className="inline-flex min-h-11 items-center rounded-sm px-2 text-body font-semibold text-brand-foreground outline-hidden focus-ring hover:underline"
              >
                {t("timeline.openBrandKit")}
              </Link>
            }
          >
            {t("timeline.brandKitStarted")}
          </MessageBar>
        ) : null}
        {runId ? (
          <Link
            href={`/app/runs/${runId}`}
            className="mt-2 inline-flex min-h-11 items-center rounded-sm text-body text-brand-foreground outline-hidden focus-ring hover:underline"
          >
            {t("timeline.openRun")}
          </Link>
        ) : null}
      </Card>

      {error ? (
        <MessageBar intent="error">{localizeError(te, error)}</MessageBar>
      ) : null}

      {order
        .filter((key) => groups.has(key))
        .map((key) => {
          const list = groups.get(key) ?? [];
          return (
            <div key={key} className="flex flex-col gap-2">
              <h3 className="flex items-baseline gap-2 text-body font-semibold text-neutral-fg1">
                {key === "failed" ? t("status.failed") : t(`category.${key}`)}
                <span className="text-caption font-normal text-neutral-fg3 tabular-nums">
                  {t("count", { count: list.length })}
                </span>
              </h3>
              <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
                {list.map((item) => (
                  <TimelineCard
                    key={item.clientId}
                    item={item}
                    canReingest={canReingest}
                    reingesting={pendingIds.includes(item.assetId ?? "")}
                    onReingest={reingest}
                  />
                ))}
              </ul>
            </div>
          );
        })}
    </section>
  );
}

function TimelineCard({
  item,
  canReingest,
  reingesting,
  onReingest,
}: {
  item: UploadItem;
  canReingest: boolean;
  reingesting: boolean;
  onReingest: (assetId: string) => void;
}) {
  const t = useTranslations("library");
  const result = item.result;
  if (!result || !item.assetId) return null;
  const category = isLibraryCategory(result.category) ? result.category : "other";
  const categoryLabel = t(`category.${category}`);
  const quarantined = result.status === "quarantined";
  const failed = result.status === "failed";
  const band = result.qualityBand;

  const body = (
    <>
      <AssetThumb
        src={item.previewUrl}
        alt={t("cardAlt", { category: categoryLabel, name: item.fileName })}
        hidden={quarantined}
        hiddenLabel={t("hiddenThumb")}
                    missingLabel={t("noThumb")}
        checkerboard={category === "logo"}
      />
      <div className="flex min-w-0 flex-col gap-1 p-2">
        <p className="truncate text-caption text-neutral-fg2">{item.fileName}</p>
        <div className="flex flex-wrap gap-1">
          {failed || quarantined || result.status === "needs_review" ? (
            <Badge
              appearance="tint"
              color={result.status === "needs_review" ? "warning" : "danger"}
              size="sm"
            >
              {t(`status.${result.status}`)}
            </Badge>
          ) : (
            <Badge appearance="tint" color="neutral" size="sm">
              {categoryLabel}
            </Badge>
          )}
          {band ? <QualityBadge band={band} /> : null}
          {result.status === "duplicate" ? (
            <Badge appearance="tint" color="neutral" size="sm">
              {t("status.duplicate")}
            </Badge>
          ) : null}
        </div>
        {quarantined ? (
          <p className="text-caption text-neutral-fg2">{t("timeline.quarantined")}</p>
        ) : null}
        {result.status === "duplicate" ? (
          <p className="text-caption text-neutral-fg2">{t("timeline.duplicateOf")}</p>
        ) : null}
      </div>
    </>
  );

  return (
    <li className="flex animate-enter flex-col overflow-hidden rounded-lg border border-neutral-stroke2 bg-card motion-reduce:animate-none">
      {failed ? (
        <>
          {body}
          {canReingest ? (
            <div className="px-2 pb-2">
              <Button
                type="button"
                variant="outline"
                className="min-h-11 w-full"
                disabled={reingesting}
                onClick={() => onReingest(item.assetId as string)}
              >
                <RotateCcw aria-hidden />
                {reingesting ? t("timeline.reprocessing") : t("timeline.reprocess")}
              </Button>
            </div>
          ) : null}
        </>
      ) : (
        <Link
          href={`/app/library/${item.assetId}`}
          className="flex flex-col outline-hidden focus-ring hover:bg-subtle-hover"
        >
          {body}
        </Link>
      )}
    </li>
  );
}
