"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";

import { CircleAlert, RotateCcw, X } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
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
      <h2 id="upload-files" className="text-body font-semibold text-neutral-fg1">
        {t("selected", { count: items.length })}
      </h2>
      <ul className="divide-y divide-neutral-stroke2 overflow-hidden rounded-lg border border-neutral-stroke2 bg-card">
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

  return (
    <li className="flex items-start gap-3 px-3 py-2.5">
      <AssetThumb
        src={item.previewUrl}
        alt=""
        hiddenLabel=""
        className="w-12 shrink-0 rounded-sm"
      />
      <div className="flex min-w-0 flex-1 flex-col gap-1">
        <div className="flex min-w-0 items-center gap-2">
          <p className="truncate text-body text-neutral-fg1">{item.fileName}</p>
          {item.slot === "logo" ? (
            <Badge appearance="tint" color="brand" size="sm">
              {t("logoTag")}
            </Badge>
          ) : null}
        </div>
        <p
          className={cn(
            "flex items-center gap-1 text-caption",
            item.phase === "rejected" || item.phase === "upload_failed"
              ? "text-status-danger-fg"
              : "text-neutral-fg3",
          )}
        >
          {item.phase === "rejected" || item.phase === "upload_failed" ? (
            <CircleAlert aria-hidden strokeWidth={1.5} className="size-3.5" />
          ) : null}
          {t(`phase.${item.phase}`)}
          {errorText ? <span>{errorText}</span> : null}
        </p>
        {showBar ? (
          <ProgressBar
            value={Math.round(item.progress * 100)}
            size="sm"
            aria-label={t("uploadProgress", { name: item.fileName })}
          />
        ) : null}
        {item.phase === "exists" && item.existingAssetId ? (
          <Link
            href={`/app/library/${item.existingAssetId}`}
            className="inline-flex min-h-11 items-center self-start rounded-sm text-body text-brand-foreground outline-hidden focus-ring hover:underline"
          >
            {t("openExisting")}
          </Link>
        ) : null}
      </div>
      {removable ? (
        <Button
          type="button"
          variant="subtle"
          size="icon-lg"
          className="size-11 shrink-0"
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
          className="min-h-11 shrink-0"
          onClick={onRetry}
        >
          <RotateCcw aria-hidden />
          {t("retry")}
        </Button>
      ) : null}
    </li>
  );
}
