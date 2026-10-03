"use client";

import { useId, useState } from "react";

import { Info } from "lucide-react";

import {
  compositesInCode,
  ENGINE_REGION_NOTE_IDS,
  type CostEstimate as Estimate,
  type ImageEngine,
} from "@/lib/types/images";
import { cn } from "@/lib/utils";

import { CostEstimate } from "./cost-estimate";
import { EngineBadges } from "./engine-badges";
import { useEngineText } from "./use-engine-text";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/**
 * One engine as a radio card: label, speed and capability badges and the
 * estimate are all part of the accessible name and description (FR-015).
 */
export function EngineOption({
  engine,
  name,
  checked,
  onSelect,
  estimate,
  estimateLoading,
  disabled = false,
}: {
  engine: ImageEngine;
  name: string;
  checked: boolean;
  onSelect: (engineId: string) => void;
  estimate: Estimate | null;
  estimateLoading: boolean;
  disabled?: boolean;
}) {
  const { t, engineLabel } = useEngineText();
  const ids = useId();
  const [infoOpen, setInfoOpen] = useState(false);
  const label = engineLabel(engine.id, engine.labelKey);
  const notes = [
    compositesInCode(engine.capabilityBadges)
      ? t("images.tooltip.compositeInCode")
      : null,
    ENGINE_REGION_NOTE_IDS.includes(engine.id)
      ? t("images.tooltip.maiRegion")
      : null,
  ].filter((note): note is string => note !== null);

  return (
    <div
      className={cn(
        "flex flex-col rounded-lg border bg-card transition-colors duration-150 ease-jr",
        checked
          ? "border-primary bg-brand-subtle"
          : "border-neutral-stroke2 hover:bg-subtle-hover",
        disabled && "opacity-60",
      )}
    >
      <label
        htmlFor={`${ids}-input`}
        className={cn(
          "flex min-h-11 items-start gap-3 p-3",
          disabled ? "cursor-not-allowed" : "cursor-pointer",
        )}
      >
        <input
          id={`${ids}-input`}
          type="radio"
          name={name}
          value={engine.id}
          checked={checked}
          disabled={disabled}
          onChange={() => onSelect(engine.id)}
          aria-describedby={`${ids}-badges ${ids}-estimate`}
          className="mt-0.5 size-5 shrink-0 accent-primary focus-ring"
        />
        <span className="flex min-w-0 flex-1 flex-col gap-2">
          <span className="text-body font-semibold text-neutral-fg1">
            {label}
          </span>
          <EngineBadges
            id={`${ids}-badges`}
            speed={engine.speedBadge}
            badges={engine.capabilityBadges}
          />
        </span>
        <CostEstimate
          id={`${ids}-estimate`}
          estimate={estimate}
          loading={estimateLoading}
          className="shrink-0 items-end text-right"
        />
      </label>
      {notes.length > 0 ? (
        <div className="border-t border-neutral-stroke2 px-3 py-1">
          <button
            type="button"
            aria-expanded={infoOpen}
            aria-controls={`${ids}-info`}
            onClick={() => setInfoOpen((open) => !open)}
            className="-ml-1 inline-flex min-h-11 items-center gap-1.5 rounded-md px-1 text-caption font-semibold text-brand-foreground outline-hidden focus-ring hover:underline"
          >
            <Info aria-hidden strokeWidth={ICON_STROKE} className="size-4" />
            {t("images.tooltip.open", { engine: label })}
          </button>
          {infoOpen ? (
            <div id={`${ids}-info`} className="flex flex-col gap-1 pb-2">
              {notes.map((note) => (
                <p key={note} className="text-caption text-neutral-fg2">
                  {note}
                </p>
              ))}
            </div>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
