"use client";

import { useRef, useState } from "react";

import dynamic from "next/dynamic";
import Link from "next/link";

import { Camera, Images, RotateCcw, Stamp, Upload } from "lucide-react";
import { useTranslations } from "next-intl";

import { Button, buttonVariants } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ICON_STROKE } from "@/components/ui/icon-stroke";
import { MessageBar } from "@/components/ui/message-bar";
import type { UploadSlot } from "@/lib/actions/library/library.types";
import { useLibraryUpload } from "@/lib/hooks/use-library-upload";
import { localizeError } from "@/lib/i18n/error-message";
import { cn } from "@/lib/utils";

import { AssetThumb } from "./asset-thumb";
import { CrossBorderNotice } from "./cross-border-notice";

// Loaded when first needed (after selection, commit or finish) to keep the
// seller first-load budget.
const IngestTimeline = dynamic(() =>
  import("./ingest-timeline").then((m) => m.IngestTimeline),
);
const RetakeOffer = dynamic(() => import("./retake-offer"));
const UploadFileList = dynamic(() => import("./upload-file-list"));
const RunEventsBridge = dynamic(
  () => import("./run-events-bridge").then((m) => m.RunEventsBridge),
  { ssr: false },
);
const BatchRunFollower = dynamic(() => import("./batch-run-follower"), {
  ssr: false,
});

const ACCEPT =
  "image/jpeg,image/png,image/webp,image/heic,image/heif,.heic,.heif,.jpg,.jpeg,.png,.webp";

export type RetakeSource = {
  id: string;
  thumb: string | null;
  name: string;
};

type PanelProps = {
  retake: RetakeSource | null;
  /** Sanitized Studio URL to go back to once the upload is done (017 T032). */
  returnTo?: string | null;
  demo: boolean;
  canUpload: boolean;
  /** Extra classes for the processing notice (the page may show it in a rail). */
  noticeClassName?: string;
};

/**
 * Upload screen body (FR-001 to FR-004, US1): camera, gallery, logo slot and
 * desktop drag and drop, per-file progress, then the live ingest timeline.
 * Remounted with a new key for "Unggah foto lain".
 */
export function UploadPanel(props: PanelProps) {
  const [round, setRound] = useState(0);
  return (
    <UploadRound
      key={round}
      {...props}
      onRestart={() => setRound((n) => n + 1)}
    />
  );
}

function UploadRound({
  retake,
  returnTo = null,
  demo,
  canUpload,
  noticeClassName,
  onRestart,
}: PanelProps & { onRestart: () => void }) {
  const t = useTranslations("library.upload");
  const tl = useTranslations("library");
  const te = useTranslations("errors");
  const upload = useLibraryUpload({ retakeOf: retake?.id ?? null });
  const cameraRef = useRef<HTMLInputElement>(null);
  const galleryRef = useRef<HTMLInputElement>(null);
  const logoRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);

  const idle = upload.stage === "idle";
  const readyCount = upload.items.filter((i) => i.phase === "ready").length;
  const canPick = canUpload && idle;
  const showTimeline =
    upload.stage === "processing" ||
    (upload.stage === "done" && upload.runId !== null);

  // Files that never reached ingest stay listed next to the timeline.
  const skipped = upload.items.filter(
    (item) =>
      item.phase === "exists" ||
      item.phase === "rejected" ||
      item.phase === "upload_failed",
  );

  function onPicked(
    event: React.ChangeEvent<HTMLInputElement>,
    slot: UploadSlot,
  ) {
    if (event.target.files) upload.addFiles(event.target.files, slot);
    event.target.value = "";
  }

  function onDrop(event: React.DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setDragging(false);
    if (!canPick) return;
    upload.addFiles(event.dataTransfer.files, "photo");
  }

  return (
    <div className="flex flex-col gap-4">
      {upload.runId ? (
        <BatchRunFollower runId={upload.runId} onState={upload.onRunState} />
      ) : null}
      {upload.reingestRunIds.map((runId) => (
        <RunEventsBridge
          key={runId}
          runId={runId}
          onProcessed={upload.applyProcessed}
        />
      ))}

      {retake ? (
        <Card className="flex items-center gap-4 p-3">
          <AssetThumb
            src={retake.thumb}
            alt={tl("detail.imageAlt", { name: retake.name })}
            hiddenLabel={tl("hiddenThumb")}
            missingLabel={tl("noThumb")}
            className="w-24 shrink-0 rounded-md"
          />
          <div className="min-w-0">
            <p className="text-caption text-neutral-fg3">{t("retakeOld")}</p>
            <p className="truncate text-subtitle text-neutral-fg1">
              {retake.name}
            </p>
          </div>
        </Card>
      ) : null}

      {canPick ? (
        <>
          <div
            onDragOver={(e) => {
              e.preventDefault();
              setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={onDrop}
            className={cn(
              "flex flex-col items-center gap-4 rounded-2xl border-2 border-dashed border-clay-500 px-5 py-8 text-center transition-colors duration-150 ease-jr motion-reduce:transition-none md:px-10 md:py-12",
              dragging ? "bg-brand-subtle" : "bg-card",
            )}
          >
            <span
              aria-hidden
              className="flex size-16 items-center justify-center rounded-lg bg-clay-500 text-white [&_svg]:size-8"
            >
              <Upload strokeWidth={ICON_STROKE} />
            </span>
            <div className="flex flex-col gap-1">
              <p className="hidden text-title3 text-neutral-fg1 md:block">
                {t("dropzone")}
              </p>
              <p className="text-body text-neutral-fg2">{t("dropzoneHint")}</p>
            </div>
            <div className="flex w-full flex-col gap-2 sm:w-auto sm:flex-row">
              <Button
                type="button"
                variant={upload.items.length > 0 ? "outline" : "primary"}
                size="lg"
                onClick={() => galleryRef.current?.click()}
              >
                <Images aria-hidden />
                <span className="md:hidden">{t("gallery")}</span>
                <span className="hidden md:inline">{t("browse")}</span>
              </Button>
              <Button
                type="button"
                variant="outline"
                size="lg"
                onClick={() => cameraRef.current?.click()}
              >
                <Camera aria-hidden />
                {t("camera")}
              </Button>
            </div>
            {!retake ? (
              <p className="max-w-md text-caption text-neutral-fg3">
                {t("guidance")}
              </p>
            ) : null}
          </div>
          <input
            ref={galleryRef}
            type="file"
            accept={ACCEPT}
            multiple={!retake}
            className="sr-only"
            tabIndex={-1}
            aria-hidden
            onChange={(e) => onPicked(e, "photo")}
          />
          <input
            ref={cameraRef}
            type="file"
            accept="image/*"
            capture="environment"
            className="sr-only"
            tabIndex={-1}
            aria-hidden
            onChange={(e) => onPicked(e, "photo")}
          />

          {!retake ? (
            <div className="flex items-center gap-3 rounded-lg bg-neutral-bg3 p-3 sm:p-4">
              <span
                aria-hidden
                className="flex size-11 shrink-0 items-center justify-center rounded-md bg-card text-neutral-fg2 [&_svg]:size-5"
              >
                <Stamp strokeWidth={ICON_STROKE} />
              </span>
              <div className="min-w-0 flex-1">
                <p className="text-subtitle text-neutral-fg1">
                  {t("logoTitle")}
                </p>
                <p className="text-caption text-neutral-fg2">{t("logoHint")}</p>
              </div>
              <Button
                type="button"
                variant="outline"
                className="shrink-0"
                onClick={() => logoRef.current?.click()}
              >
                {t("logoButton")}
              </Button>
              <input
                ref={logoRef}
                type="file"
                accept={ACCEPT}
                className="sr-only"
                tabIndex={-1}
                aria-hidden
                onChange={(e) => onPicked(e, "logo")}
              />
            </div>
          ) : null}
        </>
      ) : null}

      {upload.overflow > 0 ? (
        <MessageBar intent="warning" layout="multiline">
          {t("overflow", { count: upload.overflow })}
        </MessageBar>
      ) : null}

      {upload.items.length > 0 && !showTimeline ? (
        <UploadFileList
          items={upload.items}
          removable={idle}
          retryable={upload.stage === "attention"}
          onRemove={upload.removeItem}
          onRetry={upload.retryUpload}
        />
      ) : null}

      {canUpload && (idle || upload.stage === "declaring") ? (
        <>
          <CrossBorderNotice className={noticeClassName} />
          {upload.error ? (
            <MessageBar intent="error" layout="multiline">
              {localizeError(te, upload.error)}
            </MessageBar>
          ) : null}
          <Button
            type="button"
            variant="primary"
            size="lg"
            className="w-full sm:w-auto sm:self-start"
            disabled={readyCount === 0 || upload.preparing || !idle}
            onClick={() => void upload.start()}
          >
            <Upload aria-hidden />
            {upload.stage === "declaring" ? t("declaring") : t("start")}
            {readyCount > 0 && idle ? (
              <span className="tabular-nums">({readyCount})</span>
            ) : null}
          </Button>
        </>
      ) : null}

      {upload.stage === "attention" ? (
        <MessageBar
          intent="warning"
          layout="multiline"
          title={t("attention")}
          actions={
            <div className="flex flex-wrap gap-2">
              <Button
                type="button"
                variant="outline"
                onClick={upload.retryAllFailed}
              >
                <RotateCcw aria-hidden />
                {t("retryAll")}
              </Button>
              <Button
                type="button"
                variant="primary"
                onClick={() => void upload.commitNow()}
              >
                {t("continueWithout")}
              </Button>
            </div>
          }
        >
          {upload.error ? localizeError(te, upload.error) : null}
        </MessageBar>
      ) : null}

      {showTimeline && skipped.length > 0 ? (
        <UploadFileList
          items={skipped}
          removable={false}
          retryable={false}
          onRemove={upload.removeItem}
          onRetry={upload.retryUpload}
        />
      ) : null}

      {showTimeline ? (
        <IngestTimeline
          items={upload.items}
          processed={upload.processed}
          total={upload.total}
          running={upload.stage === "processing"}
          streamStatus={upload.streamStatus}
          lastProgress={upload.lastProgress}
          terminal={upload.terminal}
          runId={upload.runId}
          canReingest={canUpload}
          onReingest={upload.reingest}
        />
      ) : null}

      {retake && upload.stage === "done" ? (
        <RetakeOffer
          oldId={retake.id}
          newItem={upload.items.find((item) => item.assetId) ?? null}
          demo={demo}
        />
      ) : null}

      {upload.stage === "done" ? (
        <div className="flex flex-col gap-2 sm:flex-row sm:flex-wrap">
          {returnTo ? (
            <Link
              href={returnTo}
              className={buttonVariants({ variant: "primary", size: "lg" })}
            >
              {t("backToStudio")}
            </Link>
          ) : null}
          <Link
            href="/app/library"
            className={buttonVariants({
              variant: returnTo ? "outline" : "primary",
              size: "lg",
            })}
          >
            {t("viewLibrary")}
          </Link>
          {!retake ? (
            <Button
              type="button"
              variant="outline"
              size="lg"
              onClick={onRestart}
            >
              {t("uploadAgain")}
            </Button>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
