"use client";

import { useEffect, useId, useMemo, useRef, useState } from "react";

import { useTranslations } from "next-intl";

import { MessageBar } from "@/components/ui/message-bar";
import { estimateRenderPlan } from "@/lib/actions/images/catalog.actions";
import type {
  CostEstimate,
  EngineSelection,
  ImageEngineList,
  RenderPlanInput,
} from "@/lib/types/images";
import { cn } from "@/lib/utils";

import { EngineOption } from "./engine-option";
import { FallbackToggle } from "./fallback-toggle";

const ESTIMATE_DEBOUNCE_MS = 300;

type PlanEstimates = { key: string; items: CostEstimate[] | null };

/**
 * Engine selector (FR-014, FR-015): one responsive radio card list (one
 * column on phones, two from `md`), pre-filled with the effective default,
 * only allowed and available engines, estimates refreshed 300 ms after the
 * render plan changes. Hosts read `canStart` from `onChange`. Hosts that price
 * their own plan (006 Studio: `POST /api/v1/campaigns/estimate`) pass
 * `estimates` instead of `plan`.
 */
export function EnginePicker({
  catalog,
  plan,
  estimates,
  estimatesLoading = false,
  onChange,
  disabled = false,
  className,
}: {
  catalog: ImageEngineList;
  /** Render plan to price; without it the catalog's default-plan estimates are shown. */
  plan?: RenderPlanInput | null;
  /** Estimates priced by the host; `null` means none could be computed. Overrides `plan`. */
  estimates?: CostEstimate[] | null;
  estimatesLoading?: boolean;
  onChange?: (selection: EngineSelection) => void;
  disabled?: boolean;
  className?: string;
}) {
  const t = useTranslations("images");
  const ids = useId();
  const selectable = useMemo(
    () =>
      catalog.items.filter(
        (engine) => engine.allowed && engine.availability === "available",
      ),
    [catalog.items],
  );
  const [engineId, setEngineId] = useState<string | null>(
    () =>
      selectable.find((engine) => engine.id === catalog.effectiveDefault)?.id ??
      selectable[0]?.id ??
      null,
  );
  const [allowFallback, setAllowFallback] = useState(catalog.autoFallback);
  const [planEstimates, setPlanEstimates] = useState<PlanEstimates | null>(
    null,
  );

  const external = estimates !== undefined;
  const planKey = !external && plan ? JSON.stringify(plan) : null;
  const loading = external
    ? estimatesLoading
    : planKey !== null && planEstimates?.key !== planKey;

  useEffect(() => {
    if (planKey === null) return;
    let cancelled = false;
    const timer = setTimeout(async () => {
      const result = await estimateRenderPlan(
        JSON.parse(planKey) as RenderPlanInput,
      );
      if (cancelled) return;
      setPlanEstimates({
        key: planKey,
        items: result.ok ? result.data.items : null,
      });
    }, ESTIMATE_DEBOUNCE_MS);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [planKey]);

  function estimateFor(id: string): CostEstimate | null {
    if (external) {
      return loading
        ? null
        : (estimates?.find((item) => item.engineId === id) ?? null);
    }
    if (planKey === null) {
      return catalog.items.find((engine) => engine.id === id)?.estimate ?? null;
    }
    if (loading) return null;
    return planEstimates?.items?.find((item) => item.engineId === id) ?? null;
  }

  const selectedEstimate = engineId ? estimateFor(engineId) : null;
  const canStart = engineId !== null && !loading && selectedEstimate !== null;

  const onChangeRef = useRef(onChange);
  useEffect(() => {
    onChangeRef.current = onChange;
  }, [onChange]);
  const effectiveFallback = catalog.autoFallbackPlatform && allowFallback;
  const selectionKey = JSON.stringify([
    engineId,
    effectiveFallback,
    selectedEstimate,
    canStart,
  ]);
  useEffect(() => {
    const [imageEngine, fallback, estimate, start] = JSON.parse(
      selectionKey,
    ) as [string | null, boolean, CostEstimate | null, boolean];
    onChangeRef.current?.({
      imageEngine,
      allowFallback: fallback,
      estimate,
      canStart: start,
    });
  }, [selectionKey]);

  if (selectable.length === 0) {
    return (
      <MessageBar intent="warning" layout="multiline" className={className}>
        {t("fallback.noEngine")}
      </MessageBar>
    );
  }

  return (
    <div className={cn("flex flex-col gap-4", className)}>
      <fieldset
        className="flex flex-col gap-2"
        aria-describedby={`${ids}-hint`}
      >
        <legend className="text-body font-semibold text-neutral-fg1">
          {t("picker.label")}
        </legend>
        <p id={`${ids}-hint`} className="text-caption text-neutral-fg3">
          {t("picker.hint")}
        </p>
        <div className="mt-1 grid gap-2 md:grid-cols-2">
          {selectable.map((engine) => (
            <EngineOption
              key={engine.id}
              engine={engine}
              name={`${ids}-engine`}
              checked={engineId === engine.id}
              onSelect={setEngineId}
              estimate={estimateFor(engine.id)}
              estimateLoading={loading}
              disabled={disabled}
            />
          ))}
        </div>
      </fieldset>
      {catalog.autoFallbackPlatform ? (
        <FallbackToggle
          checked={allowFallback}
          onCheckedChange={setAllowFallback}
          disabled={disabled}
        />
      ) : null}
      {!canStart && !loading ? (
        <p className="text-caption text-neutral-fg2" role="status">
          {t("picker.startBlocked")}
        </p>
      ) : null}
    </div>
  );
}
