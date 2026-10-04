"use client";

import { useState } from "react";

import { useTranslations } from "next-intl";

import { Send } from "lucide-react";

import { Button } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { getAssetLink } from "@/lib/actions/listing-pack/listing-pack.actions";
import { localizeError } from "@/lib/i18n/error-message";
import type { PackCard } from "@/lib/types/listing-pack";
import type { ShareOutcome } from "@/lib/share/web-share";

import { useExportApproval } from "./export-approval";

type Status =
  | { kind: "idle" }
  | { kind: "working" }
  | { kind: "gesture"; files: File[] }
  | { kind: "done"; outcome: ShareOutcome }
  | { kind: "error"; error: ActionErrorPayload | null };

/**
 * "Bagikan ke WhatsApp" (FR-051): records the seller's approval first when
 * the result is not yet approved (010 `approve_by_export`, method `share`),
 * then share links (audited by the api as
 * `share_started`) for the selected files, then the device share sheet with
 * files and caption, or downloads plus a `wa.me` text link. Closing the share
 * sheet records nothing more and never retries on its own.
 */
export function ShareToWhatsApp({
  runId,
  cards,
  text,
  disabled,
  describedBy,
}: {
  runId: string;
  cards: PackCard[];
  text: string;
  disabled: boolean;
  describedBy?: string;
}) {
  const t = useTranslations("listingPack.export");
  const te = useTranslations("errors");
  const [status, setStatus] = useState<Status>({ kind: "idle" });
  const ensureApproved = useExportApproval();

  async function finish(files: File[], lastTry: boolean) {
    const { shareToWhatsApp } = await import("@/lib/share/web-share");
    const outcome = await shareToWhatsApp({ files, text, lastTry });
    if (outcome.kind === "needs_gesture") setStatus({ kind: "gesture", files });
    else if (outcome.kind === "cancelled") setStatus({ kind: "idle" });
    else setStatus({ kind: "done", outcome });
  }

  async function start() {
    setStatus({ kind: "working" });
    const approval = await ensureApproved(
      "share",
      cards.flatMap((card) => (card.composedAssetId ? [card.composedAssetId] : [])),
    );
    if (!approval.ok) {
      setStatus(approval.cancelled ? { kind: "idle" } : { kind: "error", error: approval.error });
      return;
    }
    const links = await Promise.all(
      cards.map((card) => getAssetLink(runId, card.composedAssetId ?? "", "share")),
    );
    const failed = links.find((link) => !link.ok);
    if (failed && !failed.ok) {
      setStatus({ kind: "error", error: failed.error });
      return;
    }
    const { fetchFiles } = await import("@/lib/share/web-share");
    let files: File[];
    try {
      files = await fetchFiles(
        links.flatMap((link) => (link.ok ? [{ url: link.data.url, fileName: link.data.fileName }] : [])),
      );
    } catch {
      setStatus({ kind: "error", error: null });
      return;
    }
    await finish(files, false);
  }

  const working = status.kind === "working";

  return (
    <div className="flex flex-col gap-2">
      {status.kind === "gesture" ? (
        <Button
          type="button"
          variant="dark"
          size="lg"
          className="w-full"
          onClick={() => void finish(status.files, true)}
        >
          <Send aria-hidden />
          {t("share")}
        </Button>
      ) : (
        <Button
          type="button"
          variant="dark"
          size="lg"
          className="w-full"
          disabled={disabled || working || cards.length === 0}
          aria-describedby={describedBy}
          onClick={() => void start()}
        >
          <Send aria-hidden />
          {working ? t("preparing") : t("share")}
        </Button>
      )}
      <div role="status" className="text-caption text-neutral-fg2">
        {status.kind === "done" && status.outcome.kind === "shared" ? t("shared") : null}
        {status.kind === "done" && status.outcome.kind === "fallback" ? (
          <span className="flex flex-wrap items-center gap-2">
            {t("fallback")}
            <a
              href={status.outcome.waUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="rounded-md font-semibold text-brand-foreground underline-offset-2 outline-hidden focus-ring hover:underline"
            >
              {t("openWhatsApp")}
            </a>
          </span>
        ) : null}
      </div>
      {status.kind === "error" ? (
        <MessageBar intent="error">
          {status.error ? localizeError(te, status.error) : t("failed")}
        </MessageBar>
      ) : null}
    </div>
  );
}
