"use client";

import { type ReactNode, useMemo, useState, useTransition } from "react";

import { useTranslations } from "next-intl";
import Link from "next/link";

import {
  BookmarkPlus,
  CircleSlash,
  PackageOpen,
  RefreshCcw,
  Send,
  ShieldAlert,
  ShieldCheck,
  ShieldX,
} from "lucide-react";

import { GuardianResult } from "@/components/guardian/guardian-result";
import { pickShownVerdict } from "@/components/guardian/guardian-model";
import { useEngineText } from "@/components/images/use-engine-text";
import { PlaybookAskProvider } from "@/components/rules/playbook-ask-provider";
import { RunRulesSection } from "@/components/rules/run-rules-section";
import { Button, buttonVariants } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { pinCampaignReplay } from "@/lib/actions/campaign/replays.actions";
import { localizeError } from "@/lib/i18n/error-message";
import { formatRupiah } from "@/lib/i18n/format";
import { STUDIO_REPLAYS_HREF, studioRestoreHref, studioRunHref } from "@/lib/nav/seller-menu";
import type { CopyPack, ResultOutcome } from "@/lib/types/campaign";
import type { GuardianReport } from "@/lib/types/guardian";
import { cn } from "@/lib/utils";

import { CopyCard } from "./copy-card";
import { ReplayBadge } from "./replay-badge";
import type { CampaignModel } from "./run-model";
import { StyleRefsSelected } from "./style-refs-selected";
import { useCampaignText } from "./use-campaign-text";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

type VerdictTone = "pass" | "review" | "refused" | "neutral";

/** Color blocks keep their fills in dark mode (they never invert). */
const VERDICT_BLOCK: Record<VerdictTone, string> = {
  pass: "bg-teal-500 text-white",
  review: "bg-warning text-warning-foreground",
  refused: "bg-crimson text-white",
  neutral: "bg-neutral-bg3 text-neutral-fg1 border border-neutral-stroke2",
};

const VERDICT_ICON = {
  pass: ShieldCheck,
  review: ShieldAlert,
  refused: ShieldX,
  neutral: CircleSlash,
} as const;

/**
 * Final result (US1 scenario 5, US4, US5, T060; 007 T059; 017 result layout):
 * a full-width Guardian verdict block (teal ready, amber to check, crimson
 * refused) in plain words, then the final image with the red-pen marks and
 * finding groups, the candidates (`candidates` slot), the copy card and the
 * rules section. Actions ("Bagikan ke WhatsApp", "Unduh paket listing",
 * "Buat ulang dari brief ini" (FR-007), "Simpan sebagai putar ulang"
 * (FR-067)) sit in a right column card on desktop and a sticky bottom bar on
 * phones. Cost, credits and refunds ("Kredit dikembalikan") sit under the
 * actions. 008 adds "Perlu konfirmasi" for open MAJOR rule findings (T048).
 */
export function ResultView({
  runId,
  model,
  copy,
  replay,
  canPin,
  demo = false,
  candidates,
  aside,
}: {
  runId: string;
  model: CampaignModel;
  copy: CopyPack | null;
  replay: boolean;
  /** Owner outside demo: also allows the standalone MAJOR confirmation (FR-066). */
  canPin: boolean;
  demo?: boolean;
  /** Candidate grid (contact sheet) shown under the final image. */
  candidates?: ReactNode;
  /** Extra right-column content (approval panel). */
  aside?: ReactNode;
}) {
  const t = useTranslations("result");
  const tp = useTranslations("listingPack");
  const te = useTranslations("errors");
  const { errorText } = useCampaignText();
  const { engineLabel } = useEngineText();
  const [pinned, setPinned] = useState(false);
  const [pinError, setPinError] = useState<ActionErrorPayload | null>(null);
  const [pinning, startPinning] = useTransition();
  const [report, setReport] = useState<GuardianReport | null>(null);

  const result = model.result;
  const terminal = model.terminalData;
  const credits = terminal?.credits;
  const refunded = credits?.refunded ?? 0;
  const final = result?.candidateId
    ? (model.candidates.find((c) => c.candidateId === result.candidateId) ?? null)
    : null;
  const blocked = model.state === "blocked";
  const failed = model.state === "failed" || blocked;
  const cancelled = model.state === "cancelled";
  const outcome: ResultOutcome = result?.outcome ?? "none";
  const hasPack = !!result && result.composition !== "not_applicable";
  const reason = failed || cancelled ? errorText(terminal?.code) : null;

  // Plain "N of M checks" from the hard gates of the shown verdict (already loaded by the report).
  const checks = useMemo(() => {
    if (!report) return null;
    const gates = pickShownVerdict(report, final?.candidateId ?? null)?.hardGates ?? [];
    const evaluated = gates.filter((g) => g.result === "pass" || g.result === "fail");
    if (evaluated.length === 0) return null;
    return { passed: evaluated.filter((g) => g.result === "pass").length, total: evaluated.length };
  }, [report, final?.candidateId]);

  const tone: VerdictTone = failed
    ? "refused"
    : cancelled
      ? "neutral"
      : outcome === "passed"
        ? "pass"
        : outcome === "needs_review" || outcome === "partial"
          ? "review"
          : "neutral";
  const VerdictIcon = VERDICT_ICON[tone];
  const title = blocked
    ? t("verdict.blockedTitle")
    : failed
      ? t("failedTitle")
      : cancelled
        ? t("cancelledTitle")
        : outcome === "passed"
          ? t("verdict.passedTitle")
          : outcome === "needs_review"
            ? t("verdict.reviewTitle")
            : outcome === "partial"
              ? t("verdict.partialTitle")
              : t("title");
  const summary = blocked
    ? (reason ?? t("verdict.blockedBody"))
    : failed || cancelled
      ? reason
      : result
        ? t(`outcomeHint.${outcome}`)
        : null;

  function pin() {
    setPinError(null);
    startPinning(async () => {
      const res = await pinCampaignReplay({ runId });
      if (res.ok) setPinned(true);
      else setPinError(res.error);
    });
  }

  const packHref = `${studioRunHref(runId)}/pack`;
  const shareLink = (className?: string) => (
    <Link href={packHref} className={buttonVariants({ variant: "dark", size: "lg", className: cn("w-full", className) })}>
      <Send aria-hidden />
      {tp("export.share")}
    </Link>
  );
  const downloadLink = (className?: string) => (
    <Link href={packHref} className={buttonVariants({ variant: "secondary", size: "lg", className: cn("w-full", className) })}>
      <PackageOpen aria-hidden />
      {t("downloadPack")}
    </Link>
  );
  // Two buttons side by side on a 360px phone: let long Bahasa labels wrap.
  // The bar sits on the bottom nav; pb-6 keeps both buttons clear of the raised Create button.
  const barButton = "h-auto min-h-12 whitespace-normal px-3 py-2 text-center text-body leading-5";
  const moreActions = (
    <>
      <Link href={studioRestoreHref(runId)} className={buttonVariants({ variant: "outline", className: "w-full" })}>
        <RefreshCcw aria-hidden />
        {t("restore")}
      </Link>
      {canPin && !replay && model.state === "succeeded" ? (
        pinned ? (
          <Link href={STUDIO_REPLAYS_HREF} className={buttonVariants({ variant: "subtle", className: "w-full" })}>
            {t("openReplays")}
          </Link>
        ) : (
          <Button type="button" variant="subtle" className="w-full" disabled={pinning} onClick={pin}>
            <BookmarkPlus aria-hidden />
            {pinning ? t("pinning") : t("pin")}
          </Button>
        )
      ) : null}
    </>
  );

  const facts: string[] = [];
  if (result?.cost) {
    facts.push(
      t("costVsEstimate", {
        estimate: formatRupiah(result.cost.estimateIdr),
        actual: formatRupiah(result.cost.idr),
      }),
    );
  }
  if (credits) facts.push(t("creditsSummary", credits));
  if (result) facts.push(t("loops", { used: result.loopsUsed, cap: result.loopCap }));
  if (result?.engineServed) facts.push(t("engine", { engine: engineLabel(result.engineServed) }));
  if (result) facts.push(t(`composition.${result.composition}`));
  if (result) facts.push(t(`approval.${result.approval}`));
  if (result?.findings) facts.push(t("findingsSummary", result.findings));
  if (result?.autoPick) facts.push(t("autoPick"));
  if (result?.missing && result.missing.length > 0) facts.push(t("missing", { parts: result.missing.join(", ") }));

  return (
    <section aria-label={t("title")} className="flex flex-col gap-4">
      <div
        className={cn("flex flex-col gap-3 rounded-lg p-5 sm:p-6", VERDICT_BLOCK[tone])}
        data-testid="result-verdict"
      >
        <div className="flex flex-wrap items-center gap-2">
          <span className="inline-flex items-center gap-1.5 text-caption font-semibold uppercase tracking-wide opacity-90">
            <VerdictIcon aria-hidden strokeWidth={ICON_STROKE} className="size-4" />
            {t("verdict.label")}
          </span>
          {replay ? <ReplayBadge className="ml-auto" /> : null}
        </div>
        <div className="flex flex-col gap-1">
          <h2 className="text-title2 sm:text-title1">{title}</h2>
          {result ? (
            <p className="flex flex-wrap items-center gap-x-3 gap-y-1">
              <span className="rounded-full bg-white/20 px-2.5 py-0.5 text-caption font-semibold">
                {t(`outcome.${outcome}`)}
              </span>
              {checks ? (
                <span className="font-display text-subtitle font-bold metric">
                  {t("verdict.checks", checks)}
                </span>
              ) : null}
            </p>
          ) : null}
        </div>
        {summary ? <p className="max-w-prose text-body">{summary}</p> : null}
      </div>

      <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_20rem] lg:items-start">
        <div className="flex min-w-0 flex-col gap-4">
          {final ? (
            <div className="rounded-lg border border-neutral-stroke2 bg-card p-3 sm:p-4">
              <GuardianResult
                runId={runId}
                candidateId={final.candidateId}
                imageAlt={t("imageAlt")}
                refreshKey={model.state}
                onReport={setReport}
              />
            </div>
          ) : null}
          {candidates}
          {copy ? <CopyCard copy={copy} /> : null}
          {model.terminal ? (
            <PlaybookAskProvider>
              <RunRulesSection runId={runId} canConfirm={canPin} demo={demo} />
            </PlaybookAskProvider>
          ) : null}
          {model.styleRefs ? (
            <div className="rounded-lg border border-neutral-stroke2 bg-card p-4">
              <StyleRefsSelected data={model.styleRefs} showTitle />
            </div>
          ) : null}
          <div className="flex flex-col gap-2 lg:hidden">{moreActions}</div>
        </div>

        <aside className="flex min-w-0 flex-col gap-4 lg:sticky lg:top-4">
          <div className="hidden flex-col gap-2 rounded-lg border border-neutral-stroke2 bg-card p-4 lg:flex">
            <h3 className="text-subtitle font-semibold text-neutral-fg1">{t("actionsTitle")}</h3>
            {hasPack ? (
              <>
                {shareLink()}
                {downloadLink()}
              </>
            ) : null}
            {moreActions}
          </div>
          {pinned ? (
            <p className="text-caption text-status-success-fg" role="status">
              {t("pinned")}
            </p>
          ) : null}
          {pinError ? <MessageBar intent="error">{localizeError(te, pinError)}</MessageBar> : null}
          {refunded > 0 ? (
            <MessageBar intent="info" title={t("refundTitle")}>
              {t("refundBody", { credits: refunded })}
            </MessageBar>
          ) : null}
          {facts.length > 0 || result?.degraded ? (
            <div className="flex flex-col gap-2 rounded-lg border border-neutral-stroke2 bg-card p-4">
              <h3 className="text-body font-semibold text-neutral-fg1">{t("detailsTitle")}</h3>
              <ul className="flex flex-col gap-1.5 text-caption text-neutral-fg2 tabular-nums">
                {facts.map((fact) => (
                  <li key={fact}>{fact}</li>
                ))}
              </ul>
              {result?.degraded ? <p className="text-caption text-neutral-fg3">{t("degraded")}</p> : null}
            </div>
          ) : null}
          {aside}
        </aside>
      </div>

      {hasPack ? (
        <div className="sticky bottom-[calc(3.5rem+env(safe-area-inset-bottom))] z-20 -mx-4 grid grid-cols-2 gap-2 border-t border-neutral-stroke2 bg-card px-4 pt-3 pb-6 md:bottom-0 md:mx-0 md:rounded-lg md:border md:pb-3 lg:hidden">
          {shareLink(barButton)}
          {downloadLink(barButton)}
        </div>
      ) : null}
    </section>
  );
}
