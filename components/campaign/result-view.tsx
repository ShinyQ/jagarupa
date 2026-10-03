"use client";

import { type ReactNode, useMemo, useState, useTransition } from "react";

import { useTranslations } from "next-intl";
import Link from "next/link";

import {
  BookmarkPlus,
  ChevronDown,
  CircleSlash,
  PackageOpen,
  PencilLine,
  RefreshCcw,
  Send,
  ShieldAlert,
  ShieldX,
} from "lucide-react";

import { CandidateViewer, viewerOrder } from "@/components/guardian/candidate-viewer";
import { FidelitySlider } from "@/components/guardian/fidelity-slider";
import { FindingDetail } from "@/components/guardian/finding-detail";
import { useGuardianText } from "@/components/guardian/finding-note";
import { fixHref, fixStepOf, fixSummary } from "@/components/guardian/guardian-model";
import { SellerFindings } from "@/components/guardian/seller-findings";
import { useGuardianReport } from "@/components/guardian/use-guardian-report";
import { useEngineText } from "@/components/images/use-engine-text";
import { PageGrid, PageGridAside, PageGridMain } from "@/components/layout/page-grid";
import { PlaybookAskProvider } from "@/components/rules/playbook-ask-provider";
import { RunRulesSection } from "@/components/rules/run-rules-section";
import { Button, buttonVariants } from "@/components/ui/button";
import { ICON_STROKE, ICON_STROKE_BOLD } from "@/components/ui/icon-stroke";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { pinCampaignReplay } from "@/lib/actions/campaign/replays.actions";
import { useCountUp } from "@/lib/hooks/use-count-up";
import { localizeError } from "@/lib/i18n/error-message";
import { formatRupiah } from "@/lib/i18n/format";
import { STUDIO_REPLAYS_HREF, studioRestoreHref, studioRunHref } from "@/lib/nav/seller-menu";
import type { CopyPack, ResultOutcome } from "@/lib/types/campaign";
import { cn } from "@/lib/utils";

import { CopyCard } from "./copy-card";
import { ReplayBadge } from "./replay-badge";
import type { CampaignModel } from "./run-model";
import { StyleRefsSelected } from "./style-refs-selected";
import { useCampaignText } from "./use-campaign-text";

type VerdictTone = "pass" | "review" | "refused" | "neutral";

/** Color blocks keep their fills in dark mode (they never invert). */
const VERDICT_BLOCK: Record<VerdictTone, string> = {
  pass: "bg-teal-500 text-white",
  review: "bg-warning text-warning-foreground",
  refused: "bg-crimson text-white",
  neutral: "bg-neutral-bg3 text-neutral-fg1 border border-neutral-stroke2",
};

/** White-on-block buttons for the verdict block (teal, amber, crimson). */
const ON_BLOCK_PRIMARY = "border-transparent bg-white text-espresso hover:bg-white/90 active:bg-white/80";
const ON_BLOCK_SECONDARY =
  "border-white/60 bg-transparent text-current hover:border-white hover:bg-white/15 active:bg-white/25";

/** Drawn check for the pass moment (animate-check-draw; static under reduced motion). */
function DrawnCheck() {
  return (
    <svg
      aria-hidden
      viewBox="0 0 48 48"
      fill="none"
      className="animate-check-draw size-12 shrink-0 sm:size-14"
    >
      <circle cx="24" cy="24" r="22" stroke="currentColor" strokeOpacity="0.45" strokeWidth="2.5" />
      <path
        className="check-path"
        pathLength={1}
        d="M14 25 L21 32 L34 17"
        stroke="currentColor"
        strokeWidth="4"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

/** "All 8 checks passed" with the passed count counting up. */
function CheckCount({ passed, total }: { passed: number; total: number }) {
  const t = useTranslations("result.verdict");
  const shown = useCountUp(passed, { duration: 700 });
  return (
    <span className="font-display text-subtitle font-bold metric" aria-live="off">
      {passed === total ? t("checksAll", { total: shown }) : t("checks", { passed: shown, total })}
    </span>
  );
}

/**
 * Final result (US1 scenario 5, US4, US5, T060; 007 T059; 017 B5): a
 * full-width Guardian verdict block that changes with the outcome (teal
 * "Ready to share" with a drawn check and counting checks, amber "Check
 * before you share" with up to three fix chips, crimson "Stopped" with
 * "Change the brief"), then a 7/5 grid: the image viewer (final image with
 * red-pen marks, other tries as a filmstrip) and a working rail with the
 * state-aware actions, the findings in plain words, the copy, approval and
 * the run details behind a disclosure. On phones the main actions sit in a
 * sticky bar above the bottom nav.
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
  /** Contact sheet (reason chips on drafts), shown under the grid. */
  candidates?: ReactNode;
  /** Extra rail content (approval panel). */
  aside?: ReactNode;
}) {
  const t = useTranslations("result");
  const tp = useTranslations("listingPack");
  const te = useTranslations("errors");
  const { errorText } = useCampaignText();
  const { engineLabel } = useEngineText();
  const { note } = useGuardianText();
  const [pinned, setPinned] = useState(false);
  const [pinError, setPinError] = useState<ActionErrorPayload | null>(null);
  const [pinning, startPinning] = useTransition();
  const [active, setActive] = useState<number | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [showMarks, setShowMarks] = useState(true);

  const result = model.result;
  const terminal = model.terminalData;
  const credits = terminal?.credits;
  const refunded = credits?.refunded ?? 0;
  const final = result?.candidateId
    ? (model.candidates.find((c) => c.candidateId === result.candidateId) ?? null)
    : null;
  const finalId = final?.candidateId ?? null;
  const blocked = model.state === "blocked";
  const failed = model.state === "failed" || blocked;
  const cancelled = model.state === "cancelled";
  const outcome: ResultOutcome = result?.outcome ?? "none";
  const hasPack = !!result && result.composition !== "not_applicable";
  const reason = failed || cancelled ? errorText(terminal?.code) : null;

  const guardian = useGuardianReport(runId, finalId, model.state);
  const fix = useMemo(() => fixSummary(guardian.items), [guardian.items]);
  const fallbackCount = result?.findings ? result.findings.blocker + result.findings.major : 0;
  const fixCount = guardian.report ? fix.count : fallbackCount;
  const fixLink = fixHref(runId, fix.step);

  const ordered = useMemo(() => viewerOrder(model.candidates, finalId), [model.candidates, finalId]);
  const viewing = selectedId ?? finalId ?? ordered[0]?.candidateId ?? null;

  const tone: VerdictTone = failed
    ? "refused"
    : cancelled
      ? "neutral"
      : outcome === "passed"
        ? "pass"
        : outcome === "needs_review" || outcome === "partial"
          ? "review"
          : "neutral";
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
      : tone === "review" && fixCount > 0
        ? t("verdict.reviewBody", { count: fixCount })
        : result
          ? t(`outcomeHint.${outcome}`)
          : null;

  function selectFinding(n: number) {
    setActive((prev) => (prev === n ? null : n));
    if (finalId) setSelectedId(finalId);
  }

  function pin() {
    setPinError(null);
    startPinning(async () => {
      const res = await pinCampaignReplay({ runId });
      if (res.ok) setPinned(true);
      else setPinError(res.error);
    });
  }

  const packHref = `${studioRunHref(runId)}/pack`;
  const restoreHref = studioRestoreHref(runId);
  const fixLabel = fixCount > 0 ? t("actions.fix", { count: fixCount }) : t("actions.changeBrief");

  // Phone bar: two buttons side by side on a 360px phone, so long Bahasa labels wrap.
  const barButton = "h-auto min-h-12 whitespace-normal px-3 py-2 text-center text-body leading-5";

  const shareLink = (variant: "dark" | "outline", className?: string) => (
    <Link href={packHref} className={buttonVariants({ variant, size: "lg", className: cn("w-full", className) })}>
      <Send aria-hidden />
      {tp("export.share")}
    </Link>
  );
  const downloadLink = (variant: "secondary" | "outline", className?: string) => (
    <Link href={packHref} className={buttonVariants({ variant, size: "lg", className: cn("w-full", className) })}>
      <PackageOpen aria-hidden />
      {t("downloadPack")}
    </Link>
  );
  const fixButton = (className?: string) => (
    <Link href={fixLink} className={buttonVariants({ variant: "primary", size: "lg", className: cn("w-full", className) })}>
      <PencilLine aria-hidden />
      {fixLabel}
    </Link>
  );
  const changeBrief = (className?: string) => (
    <Link href={restoreHref} className={buttonVariants({ variant: "primary", size: "lg", className: cn("w-full", className) })}>
      <PencilLine aria-hidden />
      {failed && !blocked ? t("actions.tryAgain") : t("actions.changeBrief")}
    </Link>
  );
  const pinButton =
    canPin && !replay && model.state === "succeeded" ? (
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
    ) : null;
  const remakeLink = (
    <Link href={restoreHref} className={buttonVariants({ variant: "outline", className: "w-full" })}>
      <RefreshCcw aria-hidden />
      {t("restore")}
    </Link>
  );

  // State-aware actions (017): the phone bar repeats the first two, so the card hides them below lg.
  const onBar = "max-lg:hidden";
  let actions: ReactNode;
  let bar: ReactNode = null;
  if (tone === "refused") {
    actions = changeBrief(onBar);
    bar = changeBrief(barButton);
  } else if (tone === "review") {
    actions = (
      <>
        {fixButton(onBar)}
        <p className="text-caption text-neutral-fg2 max-lg:hidden">{t("actions.fixHint", { step: fix.step })}</p>
        {hasPack ? (
          <div className="grid gap-2 sm:grid-cols-2">
            {shareLink("outline", onBar)}
            {downloadLink("outline")}
          </div>
        ) : null}
      </>
    );
    bar = (
      <>
        {fixButton(barButton)}
        {hasPack ? shareLink("outline", barButton) : null}
      </>
    );
  } else if (hasPack) {
    actions = (
      <>
        {shareLink("dark", onBar)}
        {downloadLink("secondary", onBar)}
        {remakeLink}
      </>
    );
    bar = (
      <>
        {shareLink("dark", barButton)}
        {downloadLink("secondary", barButton)}
      </>
    );
  } else {
    actions = remakeLink;
  }

  const facts: string[] = [];
  if (result?.cost) {
    facts.push(
      t("details.cost", {
        estimate: formatRupiah(result.cost.estimateIdr),
        actual: formatRupiah(result.cost.idr),
      }),
    );
  }
  if (credits) facts.push(t("details.credits", credits));
  if (result) facts.push(t("details.loops", { used: result.loopsUsed, cap: result.loopCap }));
  if (result?.engineServed) facts.push(t("engine", { engine: engineLabel(result.engineServed) }));
  if (result) facts.push(t(`composition.${result.composition}`));
  if (result) facts.push(t(`approval.${result.approval}`));
  if (result?.autoPick) facts.push(t("autoPick"));
  if (result?.missing && result.missing.length > 0) facts.push(t("missing", { parts: result.missing.join(", ") }));
  if (result?.degraded) facts.push(t("details.degraded"));

  const VerdictIcon = tone === "refused" ? ShieldX : tone === "review" ? ShieldAlert : CircleSlash;
  const chips = tone === "review" ? fix.top : [];

  const verdict = (
    <div
      className={cn(
        "animate-reveal flex flex-col gap-5 rounded-lg p-5 sm:p-6 lg:flex-row lg:items-center lg:gap-8",
        VERDICT_BLOCK[tone],
      )}
      data-testid="result-verdict"
      data-tone={tone}
    >
      <div className="flex min-w-0 flex-1 flex-col gap-3">
        <div className="flex flex-wrap items-center gap-2">
          {tone === "pass" ? null : (
            <span className="inline-flex items-center gap-1.5 text-caption font-semibold uppercase tracking-wide opacity-90">
              <VerdictIcon aria-hidden strokeWidth={ICON_STROKE} className="size-4" />
              {t("verdict.label")}
            </span>
          )}
          {replay ? <ReplayBadge className="ml-auto" /> : null}
        </div>
        <div className="flex items-start gap-4">
          {tone === "pass" ? <DrawnCheck /> : null}
          <div className="flex min-w-0 flex-col gap-1">
            <h2 className={tone === "pass" ? "text-title1 sm:text-large-title" : "text-title2 sm:text-title1"}>
              {title}
            </h2>
            {result ? (
              <p className="flex flex-wrap items-center gap-x-3 gap-y-1">
                {tone === "pass" ? null : (
                  <span className="rounded-full bg-white/20 px-2.5 py-0.5 text-caption font-semibold">
                    {t(`outcome.${outcome}`)}
                  </span>
                )}
                {guardian.checks ? (
                  <CheckCount passed={guardian.checks.passed} total={guardian.checks.total} />
                ) : null}
              </p>
            ) : null}
          </div>
        </div>
        {summary ? <p className="max-w-prose text-body">{summary}</p> : null}
      </div>

      {/* Phones get these from the sticky bar. */}
      {tone === "pass" && hasPack ? (
        <div className="hidden lg:flex lg:w-auto lg:flex-col lg:gap-2">
          <Link
            href={packHref}
            className={buttonVariants({ size: "lg", className: cn("min-w-60", ON_BLOCK_PRIMARY) })}
          >
            <Send aria-hidden />
            {tp("export.share")}
          </Link>
          <Link href={packHref} className={buttonVariants({ variant: "outline", size: "lg", className: ON_BLOCK_SECONDARY })}>
            <PackageOpen aria-hidden />
            {t("downloadPack")}
          </Link>
        </div>
      ) : null}

      {tone === "refused" ? (
        <Link
          href={restoreHref}
          className={buttonVariants({ size: "lg", className: cn("hidden lg:inline-flex", ON_BLOCK_PRIMARY) })}
        >
          <PencilLine aria-hidden />
          {failed && !blocked ? t("actions.tryAgain") : t("actions.changeBrief")}
        </Link>
      ) : null}

      {chips.length > 0 ? (
        <div className="flex w-full flex-col gap-2 lg:w-[22rem] lg:shrink-0">
          <p className="text-caption font-semibold uppercase tracking-wide opacity-90">{t("verdict.chipsTitle")}</p>
          <ul className="flex flex-col gap-2">
            {chips.map((item) => (
              <li key={item.n}>
                <Link
                  href={fixHref(runId, fixStepOf(item.finding))}
                  className="flex min-h-11 items-center gap-2.5 rounded-md border border-white/40 bg-white/10 px-3 py-2 text-body outline-hidden focus-ring-inverse transition-colors duration-150 ease-jr hover:bg-white/20 active:bg-white/30 motion-reduce:transition-none"
                >
                  <span
                    aria-hidden
                    className="flex size-6 shrink-0 items-center justify-center rounded-full bg-white font-mono text-caption font-semibold text-espresso"
                  >
                    {item.n}
                  </span>
                  <span className="min-w-0 flex-1 line-clamp-2">{note(item.finding)}</span>
                  <span className="shrink-0 text-caption font-semibold underline underline-offset-2">
                    {t("verdict.chipAction")}
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </div>
  );

  const runDetails =
    facts.length > 0 || guardian.report ? (
      <details className="group/run rounded-lg border border-neutral-stroke2 bg-card">
        <summary className="flex min-h-12 cursor-pointer list-none items-center gap-2 rounded-lg px-4 text-body font-semibold text-neutral-fg1 outline-hidden focus-ring hover:bg-subtle-hover [&::-webkit-details-marker]:hidden">
          <span className="min-w-0 flex-1">{t("detailsTitle")}</span>
          <ChevronDown
            aria-hidden
            strokeWidth={ICON_STROKE_BOLD}
            className="size-4 shrink-0 text-neutral-fg2 transition-transform duration-150 ease-jr group-open/run:rotate-180 motion-reduce:transition-none"
          />
        </summary>
        <div className="flex flex-col gap-3 px-4 pb-4">
          <p className="text-caption text-neutral-fg3">{t("details.hint")}</p>
          {facts.length > 0 ? (
            <ul className="flex flex-col gap-1.5 text-body text-neutral-fg2 tabular-nums">
              {facts.map((fact) => (
                <li key={fact}>{fact}</li>
              ))}
            </ul>
          ) : null}
          {guardian.report ? (
            <FindingDetail report={guardian.report} shown={guardian.shown} items={guardian.items} />
          ) : null}
        </div>
      </details>
    ) : null;

  const viewer =
    ordered.length > 0 && viewing ? (
      <CandidateViewer
        runId={runId}
        candidates={ordered}
        finalId={finalId}
        selectedId={viewing}
        onSelectCandidate={setSelectedId}
        items={guardian.items}
        active={active}
        onSelectFinding={selectFinding}
        showMarks={showMarks}
        onShowMarks={setShowMarks}
      />
    ) : null;

  const rail = (
    <>
      <div className="flex flex-col gap-2 rounded-lg border border-neutral-stroke2 bg-card p-4">
        <h2 className="text-subtitle font-semibold text-neutral-fg1">{t("actionsTitle")}</h2>
        {actions}
        {pinButton}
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
      {final ? (
        <SellerFindings
          state={guardian.state}
          items={guardian.items}
          active={active}
          onSelect={selectFinding}
          onRetry={guardian.retry}
          footer={
            guardian.report && guardian.report.fidelity.length > 0 ? (
              <FidelitySlider runId={runId} entries={guardian.report.fidelity} />
            ) : null
          }
        />
      ) : null}
      {copy ? <CopyCard copy={copy} /> : null}
      {aside}
      {runDetails}
    </>
  );

  return (
    <section aria-label={t("title")} className="flex flex-col gap-6">
      {verdict}

      {viewer ? (
        <PageGrid variant="7-5">
          <PageGridMain className="lg:sticky lg:top-6">{viewer}</PageGridMain>
          <PageGridAside sticky>{rail}</PageGridAside>
        </PageGrid>
      ) : (
        <div className="flex max-w-3xl flex-col gap-4">{rail}</div>
      )}

      {candidates}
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

      {bar ? (
        <div
          className={cn(
            "sticky bottom-above-nav z-20 -mx-4 grid gap-2 border-t border-neutral-stroke2 bg-card px-4 pt-3 pb-6 md:mx-0 md:pb-3 md:rounded-lg md:border lg:hidden",
            tone === "refused" ? "grid-cols-1" : "grid-cols-2",
          )}
        >
          {bar}
        </div>
      ) : null}
    </section>
  );
}
