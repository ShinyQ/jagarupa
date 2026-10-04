"use client";

import { Scale } from "lucide-react";
import { useTranslations } from "next-intl";

import { cn } from "@/lib/utils";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/**
 * "Saran, bukan kepastian hukum" (FR-034): shown next to every finding, rule
 * or pack with `verified: false`, and once at the top of compliance summaries.
 */
export function AdviceLabel({
  className,
  withHint = false,
}: {
  className?: string;
  withHint?: boolean;
}) {
  const t = useTranslations("rules");
  return (
    <span className={cn("inline-flex flex-col gap-0.5", className)}>
      <span
        className="inline-flex w-fit items-center gap-1 rounded-full bg-neutral-bg3 px-2.5 py-0.5 text-caption font-semibold text-neutral-fg2"
        title={withHint ? undefined : t("adviceHint")}
      >
        <Scale aria-hidden strokeWidth={ICON_STROKE} className="size-3.5 shrink-0" />
        {t("advice")}
      </span>
      {withHint ? (
        <span className="text-caption text-neutral-fg3">{t("adviceHint")}</span>
      ) : null}
    </span>
  );
}
