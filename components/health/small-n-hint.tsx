import { useTranslations } from "next-intl";

import { Info } from "lucide-react";

import { cn } from "@/lib/utils";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/** "Data belum cukup" hint for rates with n below 5 (FR-013); shown instead of a trend delta. */
export function SmallNHint({
  n,
  className,
}: {
  n: number;
  className?: string;
}) {
  const t = useTranslations("health");
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 text-caption text-neutral-fg3",
        className,
      )}
    >
      <Info aria-hidden strokeWidth={ICON_STROKE} className="size-3.5 shrink-0" />
      {t("smallN", { n })}
    </span>
  );
}
