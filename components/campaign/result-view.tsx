"use client";

import { useState, useTransition } from "react";

import { useTranslations } from "next-intl";
import Link from "next/link";

import { BookmarkPlus, PackageOpen, RefreshCcw } from "lucide-react";

import { GuardianResult } from "@/components/guardian/guardian-result";
import { useEngineText } from "@/components/images/use-engine-text";
import { PlaybookAskProvider } from "@/components/rules/playbook-ask-provider";
import { RunRulesSection } from "@/components/rules/run-rules-section";
import { Badge, type BadgeColor } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { pinCampaignReplay } from "@/lib/actions/campaign/replays.actions";
import { localizeError } from "@/lib/i18n/error-message";
import { formatRupiah } from "@/lib/i18n/format";
import { STUDIO_REPLAYS_HREF, studioRestoreHref, studioRunHref } from "@/lib/nav/seller-menu";
import type { CopyPack, ResultOutcome } from "@/lib/types/campaign";

import { CopyCard } from "./copy-card";
import { ReplayBadge } from "./replay-badge";
import type { CampaignModel } from "./run-model";
import { StyleRefsSelected } from "./style-refs-selected";
import { useCampaignText } from "./use-campaign-text";

const OUTCOME_COLOR: Record<ResultOutcome, BadgeColor> = {
  passed: "success",
  needs_review: "warning",
  partial: "warning",
  none: "neutral",
};

/**
 * Final result (US1 scenario 5, US4, US5, T060; 007 T059): base image with
 * the Guardian red-pen marks, finding groups, "Cek produk" and "Detail",
 * outcome, loops, actual cost next to the estimate, refunds ("Kredit
 * dikembalikan"), the copy card, "Buat ulang dari brief ini" (FR-007) and
 * "Simpan sebagai putar ulang" (FR-067). 008 adds "Perlu konfirmasi" for open
 * MAJOR rule findings (T048).
 */
export function ResultView({
  runId,
  model,
  copy,
  replay,
  canPin,
  demo = false,
}: {
  runId: string;
  model: CampaignModel;
  copy: CopyPack | null;
  replay: boolean;
  /** Owner outside demo: also allows the standalone MAJOR confirmation (FR-066). */
  canPin: boolean;
  demo?: boolean;
}) {
  const t = useTranslations("result");
  const tp = useTranslations("listingPack");
  const te = useTranslations("errors");
  const { errorText } = useCampaignText();
  const { engineLabel } = useEngineText();
  const [pinned, setPinned] = useState(false);
  const [pinError, setPinError] = useState<ActionErrorPayload | null>(null);
  const [pinning, startPinning] = useTransition();

  const result = model.result;
  const terminal = model.terminalData;
  const credits = terminal?.credits;
  const refunded = credits?.refunded ?? 0;
  const final = result?.candidateId
    ? (model.candidates.find((c) => c.candidateId === result.candidateId) ?? null)
    : null;
  const failed = model.state === "failed" || model.state === "blocked";
  const cancelled = model.state === "cancelled";
  const outcome: ResultOutcome = result?.outcome ?? "none";

  function pin() {
    setPinError(null);
    startPinning(async () => {
      const res = await pinCampaignReplay({ runId });
      if (res.ok) setPinned(true);
      else setPinError(res.error);
    });
  }

  return (
    <section aria-label={t("title")} className="flex flex-col gap-4">
      <div className="flex flex-col gap-3 rounded-lg border border-neutral-stroke2 bg-card p-4">
        <div className="flex flex-wrap items-center gap-2">
          <h2 className="min-w-0 flex-1 text-subtitle font-semibold text-neutral-fg1">
            {failed ? t("failedTitle") : cancelled ? t("cancelledTitle") : t("title")}
          </h2>
          {replay ? <ReplayBadge /> : null}
          {result ? (
            <Badge appearance="tint" color={OUTCOME_COLOR[outcome]}>
              {t(`outcome.${outcome}`)}
            </Badge>
          ) : null}
        </div>
        {result ? <p className="text-body text-neutral-fg2">{t(`outcomeHint.${outcome}`)}</p> : null}
        {(failed || cancelled) && errorText(terminal?.code) ? (
          <p className="text-body text-neutral-fg2">{errorText(terminal?.code)}</p>
        ) : null}

        {final ? (
          <GuardianResult
            runId={runId}
            candidateId={final.candidateId}
            imageAlt={t("imageAlt")}
            refreshKey={model.state}
          />
        ) : null}

        {refunded > 0 ? (
          <MessageBar intent="info" title={t("refundTitle")}>
            {t("refundBody", { credits: refunded })}
          </MessageBar>
        ) : null}

        <ul className="grid grid-cols-1 gap-1 text-caption text-neutral-fg2 sm:grid-cols-2">
          {result?.cost ? (
            <li className="tabular-nums">
                {t("costVsEstimate", {
                  estimate: formatRupiah(result.cost.estimateIdr),
                  actual: formatRupiah(result.cost.idr),
                })}
              </li>
          ) : null}
          {credits ? (
            <li className="tabular-nums">{t("creditsSummary", credits)}</li>
          ) : null}
          {result ? (
            <li>{t("loops", { used: result.loopsUsed, cap: result.loopCap })}</li>
          ) : null}
          {result?.engineServed ? (
            <li>{t("engine", { engine: engineLabel(result.engineServed) })}</li>
          ) : null}
          {result ? (
            <li>{t(`composition.${result.composition}`)}</li>
          ) : null}
          {result ? (
            <li>{t(`approval.${result.approval}`)}</li>
          ) : null}
          {result?.findings ? (
            <li>{t("findingsSummary", result.findings)}</li>
          ) : null}
          {result?.autoPick ? (
            <li>{t("autoPick")}</li>
          ) : null}
          {result?.missing && result.missing.length > 0 ? (
            <li>{t("missing", { parts: result.missing.join(", ") })}</li>
          ) : null}
        </ul>
        {result?.degraded ? <p className="text-caption text-neutral-fg3">{t("degraded")}</p> : null}
        {model.styleRefs ? <StyleRefsSelected data={model.styleRefs} showTitle /> : null}

        <div className="flex flex-wrap gap-2">
          {result && result.composition !== "not_applicable" ? (
            <Link
              href={`${studioRunHref(runId)}/pack`}
              className={buttonVariants({ variant: "primary", className: "min-h-11" })}
            >
              <PackageOpen aria-hidden />
              {tp("entry")}
            </Link>
          ) : null}
          <Link href={studioRestoreHref(runId)} className={buttonVariants({ variant: "outline", className: "min-h-11" })}>
            <RefreshCcw aria-hidden />
            {t("restore")}
          </Link>
          {canPin && !replay && model.state === "succeeded" ? (
            pinned ? (
              <Link href={STUDIO_REPLAYS_HREF} className={buttonVariants({ variant: "outline", className: "min-h-11" })}>
                {t("openReplays")}
              </Link>
            ) : (
              <Button type="button" variant="outline" className="min-h-11" disabled={pinning} onClick={pin}>
                <BookmarkPlus aria-hidden />
                {pinning ? t("pinning") : t("pin")}
              </Button>
            )
          ) : null}
        </div>
        {pinned ? (
          <p className="text-caption text-status-success-fg" role="status">
            {t("pinned")}
          </p>
        ) : null}
        {pinError ? <MessageBar intent="error">{localizeError(te, pinError)}</MessageBar> : null}
      </div>

      {model.terminal ? (
        <PlaybookAskProvider>
          <RunRulesSection runId={runId} canConfirm={canPin} demo={demo} />
        </PlaybookAskProvider>
      ) : null}
      {copy ? <CopyCard copy={copy} /> : null}
    </section>
  );
}
