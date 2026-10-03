import { useTranslations } from "next-intl";

import { BookOpen, ChevronDown } from "lucide-react";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

const DEFINITION_KEYS = [
  "firstPass",
  "final",
  "avgLoops",
  "rubric",
  "slop",
  "fidelity",
  "refusals",
  "safety",
  "cost",
  "estimate",
  "credits",
  "latency",
  "value",
  "smallN",
  "period",
] as const;

/**
 * "Definisi metrik" on demand (FR-052): plain-language definitions from
 * `health.definitions.*` with the configuration versions the snapshot used.
 */
export function MetricDefinitionsSheet({
  definitionsVersion,
  valueModelVersion,
}: {
  definitionsVersion: string;
  valueModelVersion?: string | null;
}) {
  const t = useTranslations("health.definitions");
  return (
    <details className="group rounded-lg border border-neutral-stroke2 bg-card">
      <summary className="flex min-h-11 cursor-pointer list-none items-center gap-2 rounded-lg px-4 py-2 text-body font-semibold text-neutral-fg1 outline-hidden focus-ring hover:bg-neutral-bg2 [&::-webkit-details-marker]:hidden">
        <BookOpen
          aria-hidden
          strokeWidth={ICON_STROKE}
          className="size-4 shrink-0 text-brand-foreground"
        />
        <span className="flex-1">{t("title")}</span>
        <ChevronDown
          aria-hidden
          strokeWidth={ICON_STROKE}
          className="size-4 shrink-0 text-neutral-fg3 transition-transform group-open:rotate-180 motion-reduce:transition-none"
        />
      </summary>
      <div className="border-t border-neutral-stroke2 px-4 py-3">
        <dl className="grid gap-x-8 gap-y-4 md:grid-cols-2">
          {DEFINITION_KEYS.map((key) => (
            <div key={key} className="min-w-0 max-w-[70ch]">
              <dt className="text-body font-semibold text-neutral-fg1">
                {t(`${key}.term`)}
              </dt>
              <dd className="mt-0.5 max-w-[60ch] text-body text-neutral-fg2">
                {t(`${key}.body`)}
              </dd>
            </div>
          ))}
        </dl>
        <p className="mt-3 text-caption text-neutral-fg3">
          {t("versions", {
            definitions: definitionsVersion,
            value: valueModelVersion ?? "-",
          })}
        </p>
      </div>
    </details>
  );
}
