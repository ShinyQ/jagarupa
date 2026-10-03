"use client";

import { useId, useState } from "react";

import { useLocale, useTranslations } from "next-intl";

import { FileArchive, Info, Lock } from "lucide-react";

import { Button } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { getZipLink } from "@/lib/actions/listing-pack/listing-pack.actions";
import { localizeError } from "@/lib/i18n/error-message";
import {
  type ListingPack,
  type LockReason,
  MANUAL_UPLOAD_ONLY_CHANNELS,
  type PackCard,
} from "@/lib/types/listing-pack";

import { captionText } from "./caption-panel";
import { useExportApproval } from "./export-approval";
import { ShareToWhatsApp } from "./share-to-whatsapp";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/** Why exports are locked for the whole pack (FR-049). */
export function packLockReason(pack: ListingPack): LockReason | null {
  if (pack.cards.some((card) => card.exportable)) return null;
  if (pack.approval === "withdrawn") return "approval_withdrawn";
  if (pack.approval === "not_available") return "approval_not_available";
  return pack.cards.find((card) => card.lockReason)?.lockReason ?? "missing";
}

/** Files that go into the share sheet: exportable, composed and not manual-upload only. */
export function shareableCards(pack: ListingPack): PackCard[] {
  return pack.cards.filter(
    (card) =>
      card.exportable &&
      card.status === "composed" &&
      Boolean(card.composedAssetId) &&
      !MANUAL_UPLOAD_ONLY_CHANNELS.includes(card.channelId),
  );
}

type ZipStatus =
  | { kind: "idle" }
  | { kind: "working" }
  | { kind: "done" }
  | { kind: "error"; error: ActionErrorPayload | null };

/**
 * Share to WhatsApp and ZIP download at the top of the pack, so either is
 * one tap away (two with the share sheet). There is no separate approve
 * step: while the result is not yet approved the tap records the seller's
 * approval first (010 `approve_by_export`). Disabled with the lock reason
 * when no file is exportable.
 */
export function ExportBar({ pack }: { pack: ListingPack }) {
  const t = useTranslations("listingPack");
  const te = useTranslations("errors");
  const locale = useLocale();
  const reasonId = useId();
  const [zip, setZip] = useState<ZipStatus>({ kind: "idle" });
  const ensureApproved = useExportApproval();

  const lock = packLockReason(pack);
  const locked = lock !== null;
  const cards = shareableCards(pack);
  const caption = pack.captions.find((c) => c.lang === locale) ?? pack.captions[0];
  const text = caption ? captionText(caption) : "";

  async function downloadZip() {
    setZip({ kind: "working" });
    const ids = pack.cards.flatMap((card) =>
      card.exportable && card.composedAssetId ? [card.composedAssetId] : [],
    );
    const approval = await ensureApproved("zip", ids);
    if (!approval.ok) {
      setZip(approval.cancelled ? { kind: "idle" } : { kind: "error", error: approval.error });
      return;
    }
    const link = await getZipLink(pack.runId, "download");
    if (!link.ok) {
      setZip({ kind: "error", error: link.error });
      return;
    }
    const { downloadFromLink } = await import("@/lib/share/web-share");
    const ok = await downloadFromLink({ url: link.data.url, fileName: link.data.fileName });
    setZip(ok ? { kind: "done" } : { kind: "error", error: null });
  }

  return (
    <section
      aria-label={t("export.title")}
      data-testid="pack-export-bar"
      className="flex flex-col gap-3 rounded-lg border border-neutral-stroke2 bg-card p-4"
    >
      {locked ? (
        <p id={reasonId} className="flex items-start gap-2 text-body text-neutral-fg1">
          <Lock aria-hidden strokeWidth={ICON_STROKE} className="mt-0.5 size-5 shrink-0 text-neutral-fg2" />
          <span>
            <span className="font-semibold">{t("export.locked", { reason: t(`lock.${lock}`) })}</span>
            <span className="block text-caption text-neutral-fg2">{t("lockedNotice")}</span>
          </span>
        </p>
      ) : (
        <div className="flex flex-col gap-1">
          <p className="text-caption text-neutral-fg2">{t("export.fileCount", { count: cards.length })}</p>
          {pack.approval !== "approved" ? (
            <p data-testid="approve-on-export-note" className="flex items-start gap-2 text-caption text-neutral-fg1">
              <Info aria-hidden strokeWidth={ICON_STROKE} className="mt-0.5 size-4 shrink-0 text-brand-foreground" />
              {t("export.approvesNote")}
            </p>
          ) : null}
        </div>
      )}
      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
        <ShareToWhatsApp
          runId={pack.runId}
          cards={cards}
          text={text}
          disabled={locked}
          describedBy={locked ? reasonId : undefined}
        />
        <div className="flex flex-col gap-2">
          <Button
            type="button"
            variant="secondary"
            size="lg"
            className="w-full"
            disabled={locked || zip.kind === "working"}
            aria-describedby={locked ? reasonId : undefined}
            onClick={() => void downloadZip()}
          >
            <FileArchive aria-hidden />
            {zip.kind === "working" ? t("export.preparing") : t("export.downloadAll")}
          </Button>
          <p role="status" className="text-caption text-neutral-fg2">
            {zip.kind === "done" ? t("export.zipReady") : null}
          </p>
        </div>
      </div>
      {zip.kind === "error" ? (
        <MessageBar intent="error">{zip.error ? localizeError(te, zip.error) : t("export.failed")}</MessageBar>
      ) : null}
    </section>
  );
}
