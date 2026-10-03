import { useTranslations } from "next-intl";

import { useHealthLabels } from "@/lib/hooks/use-health-labels";
import { formatCount, formatIdr } from "@/lib/health/format";
import type { ValueSection } from "@/lib/types/health";

import { InfoCard } from "./info-card";

/** Money saved estimate labelled "perkiraan" with the method on demand (FR-030). */
export function ValueTile({ value }: { value: ValueSection }) {
  const { locale } = useHealthLabels();
  const t = useTranslations("health.value");
  return (
    <InfoCard
      title={
        <span className="flex items-center gap-2">
          {t("title")}
          <span className="inline-flex h-5 items-center rounded-full bg-status-warning-bg px-2 text-caption font-semibold text-status-warning-fg">
            {t("estimate")}
          </span>
        </span>
      }
      value={value.idr === null ? "-" : t("saved", { amount: formatIdr(value.idr) })}
      caption={t("assetsMade", { count: formatCount(value.assetsMade, locale) })}
    >
      <MethodDisclosure modelVersion={value.modelVersion} />
    </InfoCard>
  );
}

/** Tap-to-read estimate method (FR-030), shared with the seller home card. */
export function MethodDisclosure({ modelVersion }: { modelVersion: string }) {
  const t = useTranslations("health.value");
  return (
    <details className="group">
      <summary className="inline-flex min-h-11 cursor-pointer list-none items-center rounded-sm text-body text-brand-foreground outline-hidden focus-ring hover:underline [&::-webkit-details-marker]:hidden">
        {t("methodToggle")}
      </summary>
      <p className="text-caption text-neutral-fg2">
        {t("method", { version: modelVersion })}
      </p>
    </details>
  );
}
