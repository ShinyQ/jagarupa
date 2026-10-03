import { Globe } from "lucide-react";
import { useTranslations } from "next-intl";

import { cn } from "@/lib/utils";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/**
 * Short cross-border processing notice on upload screens (FR-044), with the
 * full notice expandable in place.
 */
export function CrossBorderNotice({ className }: { className?: string }) {
  const t = useTranslations("library.notice");
  return (
    <div
      className={cn(
        "rounded-md bg-status-info-bg p-3 text-body text-neutral-fg1",
        className,
      )}
    >
      <p className="flex items-start gap-2">
        <Globe
          aria-hidden
          strokeWidth={ICON_STROKE}
          className="mt-0.5 size-4 shrink-0 text-status-info-fg"
        />
        <span>
          <span className="block font-semibold">{t("title")}</span>
          <span className="block">{t("short")}</span>
        </span>
      </p>
      <details className="mt-2 pl-6">
        <summary className="inline-flex min-h-11 cursor-pointer items-center rounded-md font-semibold text-brand-foreground outline-hidden focus-ring hover:underline">
          {t("more")}
        </summary>
        <p className="mt-1 text-caption text-neutral-fg2">{t("full")}</p>
      </details>
    </div>
  );
}
