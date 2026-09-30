"use client";

import { useTranslations } from "next-intl";

import { Check, TriangleAlert } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { formatRatio, passesAA } from "@/lib/brand/contrast";

/** WCAG contrast result for a text and background pair (FR-032). */
export function ContrastBadge({
  ratio,
  showHint = false,
}: {
  ratio: number | null;
  showHint?: boolean;
}) {
  const t = useTranslations("brand.contrast");
  if (ratio === null) return null;
  const pass = passesAA(ratio);
  const Icon = pass ? Check : TriangleAlert;
  return (
    <span className="inline-flex flex-col gap-1">
      <Badge appearance="tint" color={pass ? "success" : "warning"} size="default">
        <Icon aria-hidden strokeWidth={1.5} className="size-3" />
        <span className="tabular-nums">{t("ratio", { ratio: formatRatio(ratio) })}</span>
        <span>{pass ? t("pass") : t("fail")}</span>
      </Badge>
      {showHint && !pass ? (
        <span className="text-caption text-neutral-fg2">{t("failHint")}</span>
      ) : null}
    </span>
  );
}
