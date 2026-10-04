"use client";

import { useEffect, useId, useState } from "react";

import { useTranslations } from "next-intl";

import { ChevronDown, ImageIcon } from "lucide-react";

import { Button } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";
import { RangeSlider } from "@/components/ui/range-slider";
import { getEvidenceLink } from "@/lib/actions/guardian/get-evidence-link";
import type { FidelityEntry, FidelityOutcome } from "@/lib/types/guardian";
import { cn } from "@/lib/utils";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

type Links = { before: string; after: string };
type LoadState =
  | { status: "loading" }
  | { status: "ready"; links: Links }
  | { status: "failed" };

const OUTCOME_TONE: Record<FidelityOutcome, string> = {
  same: "text-status-success-fg",
  fixed_in_post: "text-neutral-fg1",
  different: "text-status-danger-fg",
  not_applicable: "text-neutral-fg2",
};

/** Loads both crops through the evidence link action (15-minute read links); never uses a ref as URL. */
function useEvidencePair(runId: string, entry: FidelityEntry, attempt: number): LoadState {
  const key = `${entry.verdictId}:${entry.origRef}:${entry.candRef}:${attempt}`;
  const [state, setState] = useState<{ key: string; value: LoadState } | null>(null);
  useEffect(() => {
    if (!entry.origRef || !entry.candRef) return;
    let cancelled = false;
    void Promise.all([
      getEvidenceLink(runId, entry.verdictId, entry.origRef),
      getEvidenceLink(runId, entry.verdictId, entry.candRef),
    ]).then(([orig, cand]) => {
      if (cancelled) return;
      setState({
        key,
        value:
          orig.ok && cand.ok
            ? { status: "ready", links: { before: orig.data.url, after: cand.data.url } }
            : { status: "failed" },
      });
    });
    return () => {
      cancelled = true;
    };
  }, [runId, entry.verdictId, entry.origRef, entry.candRef, key]);
  return state?.key === key ? state.value : { status: "loading" };
}

function Compare({ runId, entry }: { runId: string; entry: FidelityEntry }) {
  const t = useTranslations("guardian.slider");
  const [attempt, setAttempt] = useState(0);
  const [imageFailed, setImageFailed] = useState(false);
  const [position, setPosition] = useState(50);
  const state = useEvidencePair(runId, entry, attempt);

  function retry() {
    setImageFailed(false);
    setAttempt((n) => n + 1);
  }

  if (state.status === "failed" || imageFailed) {
    return (
      <MessageBar intent="warning">
        <span className="flex flex-wrap items-center gap-2">
          {t("linkFailed")}
          <Button type="button" variant="outline" className="min-h-11" onClick={retry}>
            {t("retry")}
          </Button>
        </span>
      </MessageBar>
    );
  }

  return (
    <div className="flex flex-col gap-2">
      <div className="relative mx-auto aspect-square w-full max-w-sm overflow-hidden rounded-lg bg-neutral-bg3">
        {state.status === "loading" ? (
          <div className="flex size-full flex-col items-center justify-center gap-1 text-neutral-fg3" role="status">
            <ImageIcon aria-hidden strokeWidth={ICON_STROKE} className="size-6" />
            <span className="text-caption">{t("loading")}</span>
          </div>
        ) : (
          <>
            {/* Evidence crops are short-lived blob links at the same size; next/image would cache them. */}
            <img
              src={state.links.after}
              alt={t("afterAlt")}
              loading="lazy"
              decoding="async"
              referrerPolicy="no-referrer"
              onError={() => setImageFailed(true)}
              className="absolute inset-0 size-full object-contain"
            />
            <img
              src={state.links.before}
              alt={t("beforeAlt")}
              loading="lazy"
              decoding="async"
              referrerPolicy="no-referrer"
              onError={() => setImageFailed(true)}
              className="absolute inset-0 size-full object-contain"
              style={{ clipPath: `inset(0 ${100 - position}% 0 0)` }}
            />
            <span
              aria-hidden
              className="absolute inset-y-0 w-px bg-white"
              style={{ left: `${position}%` }}
            />
            <span aria-hidden className="absolute top-2 left-2 rounded-full bg-neutral-bg1 px-2 py-0.5 text-caption font-semibold text-neutral-fg1">
              {t("before")}
            </span>
            <span aria-hidden className="absolute top-2 right-2 rounded-full bg-neutral-bg1 px-2 py-0.5 text-caption font-semibold text-neutral-fg1">
              {t("after")}
            </span>
          </>
        )}
      </div>
      <RangeSlider
        className="mx-auto w-full max-w-sm"
        min={0}
        max={100}
        step={1}
        value={position}
        disabled={state.status !== "ready"}
        onChange={(e) => setPosition(Number(e.target.value))}
        aria-label={t("sliderLabel")}
        aria-valuetext={t("valueText", { percent: position })}
      />
    </div>
  );
}

/**
 * "Cek produk" (FR-055, US5 scenario 3): before/after slider of the original
 * cutout crop and the result crop (same size), with the plain fidelity
 * outcome. Crops load only once the seller opens it (4G budget). A keyboard
 * operable native range input drives the split.
 */
export function FidelitySlider({ runId, entries }: { runId: string; entries: FidelityEntry[] }) {
  const t = useTranslations("guardian.slider");
  const [open, setOpen] = useState(false);
  const panelId = useId();
  if (entries.length === 0) return null;

  return (
    <section aria-label={t("title")} className="flex flex-col gap-3">
      <Button
        type="button"
        variant="outline"
        className="min-h-11 self-start"
        aria-expanded={open}
        aria-controls={panelId}
        onClick={() => setOpen((v) => !v)}
      >
        {t("title")}
        <ChevronDown
          aria-hidden
          strokeWidth={ICON_STROKE}
          className={cn("transition-transform duration-150 ease-jr motion-reduce:transition-none", open && "rotate-180")}
        />
      </Button>
      {open ? (
        <div id={panelId} className="flex flex-col gap-4">
          <p className="text-caption text-neutral-fg3">{t("hint")}</p>
          {entries.map((entry, index) => {
            const comparable = entry.outcome !== "not_applicable" && !!entry.origRef && !!entry.candRef;
            return (
              <div key={`${entry.verdictId}-${entry.skuClusterId ?? index}`} className="flex flex-col gap-2">
                {entries.length > 1 ? (
                  <h4 className="text-caption font-semibold text-neutral-fg2">{t("product", { n: index + 1 })}</h4>
                ) : null}
                <p className={cn("text-body", OUTCOME_TONE[entry.outcome])}>
                  {t(`outcome.${entry.outcome}`)}
                </p>
                {comparable ? <Compare runId={runId} entry={entry} /> : null}
              </div>
            );
          })}
        </div>
      ) : null}
    </section>
  );
}
