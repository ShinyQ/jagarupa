"use client";

import dynamic from "next/dynamic";

import type { ChannelOption, PresetOption, ProductOption } from "@/lib/types/campaign";
import type { ImageEngineList } from "@/lib/types/images";
import type { Plan, PlannerTimeZone } from "@/lib/types/planner";

// Draft review and plan progress are separate graphs; load only the one shown (FR-032).
const PlanReview = dynamic(() => import("./plan-review").then((m) => m.PlanReview));
const PlanView = dynamic(() => import("./plan-view").then((m) => m.PlanView));

/** Plan page body: review for a draft, progress for a confirmed plan. */
export function PlanDetail({
  plan,
  products,
  thumbs,
  customNames,
  channels,
  presets,
  canStart,
  canCancel,
  timeZone,
  productOptions,
  engineCatalog,
  today,
}: {
  plan: Plan;
  products: Record<string, string>;
  thumbs?: Record<string, string | null>;
  customNames: Record<string, string>;
  channels: ChannelOption[];
  presets: PresetOption[];
  canStart: boolean;
  canCancel: boolean;
  timeZone?: PlannerTimeZone;
  productOptions: ProductOption[];
  engineCatalog: ImageEngineList | null;
  today: string;
}) {
  if (plan.state === "draft") {
    return (
      <PlanReview
        initialPlan={plan}
        products={products}
        thumbs={thumbs}
        customNames={customNames}
        channels={channels}
        presets={presets}
        canEdit={canStart}
        productOptions={productOptions}
        engineCatalog={engineCatalog}
        today={today}
      />
    );
  }
  return (
    <PlanView
      initialPlan={plan}
      products={products}
      thumbs={thumbs}
      customNames={customNames}
      presets={presets}
      canStart={canStart}
      canCancel={canCancel}
      timeZone={timeZone}
      channels={channels}
      productOptions={productOptions}
      engineCatalog={engineCatalog}
      today={today}
    />
  );
}
