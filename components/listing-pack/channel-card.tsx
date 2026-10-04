"use client";

import { useState } from "react";

import { useTranslations } from "next-intl";

import { Download } from "lucide-react";

import { Badge, type BadgeColor } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { getAssetLink } from "@/lib/actions/listing-pack/listing-pack.actions";
import { localizeError } from "@/lib/i18n/error-message";
import {
  MANUAL_UPLOAD_ONLY_CHANNELS,
  type PackCard,
  type PackCardStatus,
} from "@/lib/types/listing-pack";

import { CheckStatus } from "./check-status";
import { useExportApproval } from "./export-approval";
import { FileFacts } from "./file-facts";
import { MissingCard } from "./missing-card";
import { PackPreview } from "./pack-preview";
import { SafeZoneOverlay } from "./safe-zone-overlay";
import { UploadGuideButton } from "./upload-guide-button";
import { usePackText } from "./use-pack-text";

const STATUS_COLOR: Record<PackCardStatus, BadgeColor> = {
  composed: "success",
  blocked: "danger",
  missing: "neutral",
  pending: "informative",
};

type DownloadState =
  | { kind: "idle" }
  | { kind: "working" }
  | { kind: "error"; error: ActionErrorPayload | null };

function PendingBox({ ratio }: { ratio?: string }) {
  const t = useTranslations("listingPack");
  return (
    <div
      className="flex w-full items-center justify-center rounded-md border border-neutral-stroke2 bg-neutral-bg3 p-4 text-center text-caption text-neutral-fg2"
      style={{ aspectRatio: ratio ?? "1 / 1" }}
    >
      {t("status.pending")}
    </div>
  );
}

/**
 * One channel of the listing pack (FR-047 to FR-049, FR-053): preview at the
 * true aspect with the optional safe-zone overlay, file facts, checks, the
 * per-file download (locked with its reason until exportable) and the upload
 * guide. Instagram 3:4 is offered only as a manual-upload download.
 */
export function ChannelCard({
  runId,
  card,
  showSafeZone,
  ratio,
}: {
  runId: string;
  card: PackCard;
  showSafeZone: boolean;
  /** Channel aspect ratio ("9 / 16") for placeholders before the file exists. */
  ratio?: string;
}) {
  const { channelLabel } = usePackText();
  const t = useTranslations("listingPack");
  const te = useTranslations("errors");
  const [download, setDownload] = useState<DownloadState>({ kind: "idle" });
  const ensureApproved = useExportApproval();

  if (card.status === "missing") return <MissingCard card={card} ratio={ratio} />;

  const label = channelLabel(card);
  const manualOnly = MANUAL_UPLOAD_ONLY_CHANNELS.includes(card.channelId);
  const hasFile = Boolean(card.composedAssetId && card.width && card.height);

  async function downloadFile() {
    if (!card.composedAssetId) return;
    setDownload({ kind: "working" });
    const approval = await ensureApproved("download", [card.composedAssetId]);
    if (!approval.ok) {
      setDownload(approval.cancelled ? { kind: "idle" } : { kind: "error", error: approval.error });
      return;
    }
    const link = await getAssetLink(runId, card.composedAssetId, "download");
    if (!link.ok) {
      setDownload({ kind: "error", error: link.error });
      return;
    }
    const { downloadFromLink } = await import("@/lib/share/web-share");
    const ok = await downloadFromLink({ url: link.data.url, fileName: link.data.fileName });
    setDownload(ok ? { kind: "idle" } : { kind: "error", error: null });
  }

  return (
    <article
      aria-label={label}
      data-channel-id={card.channelId}
      className="flex flex-col gap-3 rounded-lg border border-neutral-stroke2 bg-card p-4"
    >
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="min-w-0 flex-1 text-subtitle font-semibold text-neutral-fg1">{label}</h3>
        <Badge appearance="tint" color={STATUS_COLOR[card.status]}>
          {t(`status.${card.status}`)}
        </Badge>
      </div>

      {hasFile && card.composedAssetId ? (
        <PackPreview
          runId={runId}
          composedAssetId={card.composedAssetId}
          width={card.width ?? 1}
          height={card.height ?? 1}
          alt={t("card.previewAlt", { channel: label })}
        >
          {showSafeZone ? (
            <SafeZoneOverlay
              width={card.width ?? 0}
              height={card.height ?? 0}
              safeZone={card.safeZone}
              platformCrops={card.platformCrops}
            />
          ) : null}
        </PackPreview>
      ) : (
        <PendingBox ratio={ratio} />
      )}

      <FileFacts card={card} />
      {manualOnly ? (
        <p className="rounded-md bg-neutral-bg3 p-3 text-caption text-neutral-fg2">
          {t("card.manualOnly")}
        </p>
      ) : null}

      <CheckStatus checks={card.checks} packVerified={card.packVerified} />

      {!card.exportable && card.lockReason ? (
        <p className="text-caption text-neutral-fg3">
          {t("card.notExportable", { reason: t(`lock.${card.lockReason}`) })}
        </p>
      ) : null}

      <div className="mt-auto flex flex-wrap gap-2">
        {card.composedAssetId ? (
          <Button
            type="button"
            variant="secondary"
            disabled={!card.exportable || download.kind === "working"}
            onClick={() => void downloadFile()}
          >
            <Download aria-hidden />
            {manualOnly ? t("card.downloadManual") : t("card.download")}
          </Button>
        ) : null}
        <UploadGuideButton card={card} />
      </div>
      {download.kind === "error" ? (
        <p role="alert" className="text-caption text-status-danger-fg">
          {download.error ? localizeError(te, download.error) : t("card.downloadFailed")}
        </p>
      ) : null}
    </article>
  );
}
