"use client";

import Link from "next/link";

import { CircleAlert, CircleCheck, RotateCcw, X } from "lucide-react";
import { useTranslations } from "next-intl";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ICON_STROKE } from "@/components/ui/icon-stroke";
import { ProgressBar } from "@/components/ui/progress-bar";
import type { UploadItem } from "@/lib/hooks/use-library-upload";
import { cn } from "@/lib/utils";

import { AssetThumb } from "./asset-thumb";

/** Selected files with per-file state and upload progress (FR-004). Loaded after the first selection. */
export default function UploadFileList({
  items,
  removable,
  retryable,
  onRemove,
  onRetry,
}: {
  items: UploadItem[];
  removable: boolean;
  retryable: boolean;
  onRemove: (clientId: string) => void;
  onRetry: (clientId: string) => void;
}) {
  const t = useTranslations("library.upload");
  return (
    <section aria-labelledby="upload-files" className="flex flex-col gap-2">
      <h2 id="upload-files" className="text-subtitle text-neutral-fg1">
        {t("selected", { count: items.length })}
      </h2>
      <ul className="flex flex-col gap-2">
        {items.map((item) => (
          <FileRow
            key={item.clientId}
            item={item}
            removable={removable}
            retryable={retryable}
            onRemove={() => onRemove(item.clientId)}
            onRetry={() => onRetry(item.clientId)}
          />
        ))}
      </ul>
    </section>
  );
}

function FileRow({
  item,
  removable,
  retryable,
  onRemove,
  onRetry,
}: {
  item: UploadItem;
  removable: boolean;
  retryable: boolean;
  onRemove: () => void;
  onRetry: () => void;
}) {
  const t = useTranslations("library.upload");
  const te = useTranslations("errors");
  const errorText =
    item.errorCode === "NETWORK"
      ? t("networkError")
      : item.errorCode
        ? te.has(item.errorCode)
          ? te(item.errorCode)
          : te("INTERNAL_ERROR")
        : null;
  const showBar =
    item.phase === "uploading" ||
    item.phase === "queued" ||
    item.phase === "uploaded";
  const failed = item.phase === "rejected" || item.phase === "upload_failed";
  const done = item.phase === "uploaded" || item.phase === "processed";

  return (
    <li
      className={cn(
        "flex items-start gap-3 rounded-lg border bg-card p-2.5 sm:p-3",
        failed ? "border-status-danger-border" : "border-neutral-stroke2",
      )}
    >
      <AssetThumb
        src={item.previewUrl}
        alt=""
        hiddenLabel=""
        className="w-14 shrink-0 rounded-md [&_span]:sr-only"
      />
      <div className="flex min-w-0 flex-1 flex-col gap-1.5">
        <div className="flex min-w-0 items-center gap-2">
          <p className="truncate text-body font-semibold text-neutral-fg1">
            {item.fileName}
          </p>
          {item.slot === "logo" ? (
            <Badge appearance="tint" color="brand" size="sm">
              {t("logoTag")}
            </Badge>
          ) : null}
        </div>
        <p
          className={cn(
            "flex flex-wrap items-center gap-x-1.5 gap-y-0.5 text-caption",
            failed
              ? "font-semibold text-status-danger-fg"
              : done
                ? "font-semibold text-status-success-fg"
                : "text-neutral-fg2",
          )}
        >
          {failed ? (
            <CircleAlert
              aria-hidden
              strokeWidth={ICON_STROKE}
              className="size-4"
            />
          ) : done ? (
            <CircleCheck
              aria-hidden
              strokeWidth={ICON_STROKE}
              className="size-4"
            />
          ) : null}
          {t(`phase.${item.phase}`)}
          {errorText ? (
            <span className="font-normal text-neutral-fg2">{errorText}</span>
          ) : null}
        </p>
        {showBar ? (
          <ProgressBar
            value={Math.round(item.progress * 100)}
            size="sm"
            variant={item.phase === "uploaded" ? "success" : "default"}
            aria-label={t("uploadProgress", { name: item.fileName })}
          />
        ) : null}
        {item.phase === "exists" && item.existingAssetId ? (
          <Link
            href={`/app/library/${item.existingAssetId}`}
            className="inline-flex min-h-11 items-center self-start rounded-md text-body font-semibold text-brand-foreground outline-hidden focus-ring hover:underline"
          >
            {t("openExisting")}
          </Link>
        ) : null}
      </div>
      {removable ? (
        <Button
          type="button"
          variant="subtle"
          size="icon"
          className="shrink-0"
          aria-label={t("remove", { name: item.fileName })}
          onClick={onRemove}
        >
          <X aria-hidden />
        </Button>
      ) : null}
      {retryable && item.phase === "upload_failed" ? (
        <Button
          type="button"
          variant="outline"
          className="shrink-0"
          onClick={onRetry}
        >
          <RotateCcw aria-hidden />
          {t("retry")}
        </Button>
      ) : null}
    </li>
  );
}
