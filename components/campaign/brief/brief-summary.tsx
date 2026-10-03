"use client";

import { ChevronRight, ImageIcon } from "lucide-react";
import { useTranslations } from "next-intl";

import { useEngineText } from "@/components/images/use-engine-text";
import type { BriefStep } from "@/lib/campaign/brief-steps";
import { formatRupiah } from "@/lib/i18n/format";
import { cn } from "@/lib/utils";

import { useCampaignText } from "../use-campaign-text";
import type { BriefForm } from "./use-brief-form";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

type Row = {
  key: string;
  step: BriefStep;
  label: string;
  value: string;
  empty: boolean;
  thumb?: string | null;
};

/**
 * Desktop summary of the brief (017): product, occasion, channels, style and
 * the credit estimate. Each row opens the step that owns it.
 */
export function BriefSummary({
  form,
  thumbs,
  step,
  onJump,
  className,
}: {
  form: BriefForm;
  thumbs: Record<string, string | null>;
  step: BriefStep;
  onJump: (step: BriefStep) => void;
  className?: string;
}) {
  const t = useTranslations("studio");
  const { labelFor, presetLabel } = useCampaignText();
  const { creditsText } = useEngineText();
  const { options, state, product } = form;
  const empty = t("steps.summary.empty");

  const goal = options.goals.find((g) => g.id === state.goal);
  const occasion =
    state.occasion !== "none"
      ? options.occasions.find((o) => o.id === state.occasion)
      : null;
  const occasionText = [
    goal ? labelFor(goal.labelKey, goal.id) : null,
    occasion ? labelFor(occasion.labelKey, occasion.id) : null,
  ]
    .filter(Boolean)
    .join(" \u00b7 ");
  const channelText = options.channels
    .filter((c) => state.channels.includes(c.id))
    .map((c) => labelFor(c.labelKey, c.id))
    .join(", ");
  const preset = options.presets.find((p) => p.presetId === state.presetId);
  const presetText =
    state.presetId === "auto"
      ? t("presets.auto")
      : preset
        ? presetLabel(preset.presetId, preset.labelKey)
        : "";

  const rows: Row[] = [
    {
      key: "product",
      step: 1,
      label: t("steps.summary.product"),
      value: product?.name ?? empty,
      empty: !product,
      thumb: product ? (thumbs[product.skuClusterId] ?? null) : null,
    },
    {
      key: "occasion",
      step: 2,
      label: t("steps.summary.occasion"),
      value: occasionText || empty,
      empty: !occasionText,
    },
    {
      key: "channels",
      step: 2,
      label: t("steps.summary.channels"),
      value: channelText || empty,
      empty: !channelText,
    },
    {
      key: "style",
      step: 3,
      label: t("steps.summary.style"),
      value: presetText || empty,
      empty: !presetText,
    },
  ];

  const estimate = form.estimateReady ? form.shownEstimate : null;

  return (
    <aside
      aria-labelledby="brief-summary-title"
      className={cn(
        "flex flex-col rounded-lg border border-neutral-stroke2 bg-card",
        className,
      )}
    >
      <h2
        id="brief-summary-title"
        className="px-4 pt-4 pb-2 text-subtitle font-semibold text-neutral-fg1"
      >
        {t("steps.summary.title")}
      </h2>
      <ul className="flex flex-col px-2">
        {rows.map((row) => (
          <li key={row.key}>
            <button
              type="button"
              onClick={() => onJump(row.step)}
              aria-current={row.step === step ? "step" : undefined}
              className="flex min-h-11 w-full items-center gap-3 rounded-md px-2 py-2 text-left outline-hidden focus-ring transition-colors duration-150 ease-jr hover:bg-subtle-hover active:bg-subtle-pressed motion-reduce:transition-none"
            >
              {row.key === "product" ? (
                <span className="flex size-10 shrink-0 items-center justify-center overflow-hidden rounded-md bg-neutral-bg3 text-neutral-fg3">
                  {row.thumb ? (
                    // Short-lived read link; next/image would cache it.
                    <img
                      src={row.thumb}
                      alt=""
                      loading="lazy"
                      decoding="async"
                      referrerPolicy="no-referrer"
                      className="size-full object-cover"
                    />
                  ) : (
                    <ImageIcon
                      aria-hidden
                      strokeWidth={ICON_STROKE}
                      className="size-5"
                    />
                  )}
                </span>
              ) : null}
              <span className="flex min-w-0 flex-1 flex-col">
                <span className="text-caption text-neutral-fg3">
                  {row.label}
                </span>
                <span
                  className={cn(
                    "line-clamp-2 text-body",
                    row.empty
                      ? "text-neutral-fg3"
                      : "font-semibold text-neutral-fg1",
                  )}
                >
                  {row.value}
                </span>
                <span className="sr-only">
                  {t("steps.summary.edit", { section: row.label })}
                </span>
              </span>
              <ChevronRight
                aria-hidden
                strokeWidth={ICON_STROKE}
                className="size-4 shrink-0 text-neutral-fg3"
              />
            </button>
          </li>
        ))}
      </ul>
      <div className="mx-4 mt-2 mb-4 rounded-md bg-neutral-bg3 px-3 py-2">
        <p className="text-caption text-neutral-fg3">
          {t("steps.summary.credits")}
        </p>
        {estimate ? (
          <p className="flex flex-wrap items-baseline gap-x-2">
            <span className="font-display text-title3 text-neutral-fg1 tabular-nums">
              {creditsText(estimate.credits)}
            </span>
            <span className="text-caption text-neutral-fg2 tabular-nums">
              {formatRupiah(estimate.idr)}
            </span>
          </p>
        ) : (
          <p className="text-body text-neutral-fg2">
            {form.estimateIncomplete
              ? t("estimate.incomplete")
              : form.estimateLoading
                ? t("estimate.loading")
                : t("estimate.unavailable")}
          </p>
        )}
      </div>
    </aside>
  );
}
