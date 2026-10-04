"use client";

import { useTranslations } from "next-intl";

import { CandidateImage } from "@/components/campaign/candidate-image";
import { FindingOverlay } from "@/components/campaign/finding-overlay";
import type { CandidateModel } from "@/components/campaign/run-model";
import { Switch } from "@/components/ui/switch";
import { cn } from "@/lib/utils";

import type { DisplayFinding } from "./guardian-model";
import { RedPenOverlay } from "./red-pen-overlay";

/** Final first, then later tries (newest first), then the drafts. */
export function viewerOrder(candidates: CandidateModel[], finalId: string | null): CandidateModel[] {
  const rank = (c: CandidateModel) => (c.candidateId === finalId ? 0 : c.stage === "draft" ? 2 : 1);
  return [...candidates].sort(
    (a, b) => rank(a) - rank(b) || b.loop - a.loop || a.index - b.index,
  );
}

/**
 * Result image viewer (017 B5): the selected candidate large (natural aspect,
 * fitted to the viewport height from `lg`), the other candidates as a
 * filmstrip, and a "Show marks" switch. The final image carries the numbered
 * red-pen marks of the seller findings (BLOCKER marks always stay, FR-057);
 * earlier tries show their own finding outlines.
 */
export function CandidateViewer({
  runId,
  candidates,
  finalId,
  selectedId,
  onSelectCandidate,
  items,
  active,
  onSelectFinding,
  showMarks,
  onShowMarks,
}: {
  runId: string;
  /** Already in viewer order. */
  candidates: CandidateModel[];
  finalId: string | null;
  selectedId: string;
  onSelectCandidate: (id: string) => void;
  items: DisplayFinding[];
  active: number | null;
  onSelectFinding: (n: number) => void;
  showMarks: boolean;
  onShowMarks: (show: boolean) => void;
}) {
  const t = useTranslations("result.viewer");
  const tr = useTranslations("guardian.report");
  const selected = candidates.find((c) => c.candidateId === selectedId) ?? candidates[0];
  if (!selected) return null;
  const isFinal = selected.candidateId === finalId;
  const position = candidates.indexOf(selected);
  const labelOf = (c: CandidateModel, i: number) =>
    c.candidateId === finalId ? t("final") : t("option", { n: i + 1 });
  const hasMarks = isFinal
    ? items.some((item) => item.region !== null)
    : selected.findings.some((f) => Array.isArray(f.region));

  return (
    <section aria-label={t("label")} className="flex flex-col gap-3">
      <div className="rounded-lg border border-neutral-stroke2 bg-card p-2 sm:p-3">
        <CandidateImage
          key={selected.candidateId}
          runId={runId}
          candidateId={selected.candidateId}
          alt={isFinal ? t("finalAlt") : t("optionAlt", { n: position + 1 })}
          layout="pane"
          ratio="auto"
          className="animate-fade-in lg:max-h-[min(calc(100dvh-15rem),52rem)]"
        >
          {showMarks || isFinal ? (
            isFinal ? (
              <RedPenOverlay
                items={items}
                active={active}
                onSelect={onSelectFinding}
                hidden={!showMarks}
                label={tr("marksLabel")}
              />
            ) : (
              <FindingOverlay findings={selected.findings} />
            )
          ) : null}
        </CandidateImage>
      </div>

      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        {hasMarks ? (
          <Switch
            label={tr("showMarks")}
            checked={showMarks}
            onChange={(event) => onShowMarks(event.target.checked)}
            className="min-h-11"
          />
        ) : null}
        <p className="text-caption text-neutral-fg3">
          {isFinal ? t("finalHint") : t("optionHint")}
        </p>
      </div>

      {candidates.length > 1 ? (
        <ol aria-label={t("strip")} className="flex gap-2 overflow-x-auto pb-1 scrollbar-thin">
          {candidates.map((c, i) => {
            const on = c.candidateId === selected.candidateId;
            return (
              <li key={c.candidateId} className="shrink-0">
                <button
                  type="button"
                  aria-pressed={on}
                  aria-label={labelOf(c, i)}
                  onClick={() => onSelectCandidate(c.candidateId)}
                  className={cn(
                    "flex w-20 flex-col gap-1 rounded-md border-2 p-1 text-left outline-hidden focus-ring transition-colors duration-150 ease-jr motion-reduce:transition-none",
                    on ? "border-primary bg-brand-subtle" : "border-transparent hover:bg-subtle-hover",
                  )}
                >
                  <CandidateImage
                    runId={runId}
                    candidateId={c.candidateId}
                    alt=""
                    layout="timeline"
                    className="rounded-sm"
                  />
                  <span
                    className={cn(
                      "truncate px-0.5 text-caption",
                      on ? "font-semibold text-neutral-fg1" : "text-neutral-fg2",
                    )}
                  >
                    {labelOf(c, i)}
                  </span>
                </button>
              </li>
            );
          })}
        </ol>
      ) : null}
    </section>
  );
}
