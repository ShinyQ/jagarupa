"use client";

import { useTranslations } from "next-intl";

import { ShieldCheck } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import type { Rubric, RulesPackRef } from "@/lib/actions/brand/brand.types";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

const DEFAULT_PASS = 75;
const DEFAULT_LOOPS = 2;

/** Rubric in plain Bahasa: pass mark, loop cap, gates and rule packs (FR-031, US3). */
export function RulesSummary({
  rubric,
  rulesPacks,
}: {
  rubric: Rubric | null;
  rulesPacks: RulesPackRef[];
}) {
  const t = useTranslations("brand.rules");
  const pass = rubric?.scoring?.pass_threshold ?? DEFAULT_PASS;
  const loops = rubric?.refine?.max_loops ?? DEFAULT_LOOPS;
  const gates = rubric?.hard_gates ?? [];

  return (
    <div className="flex flex-col gap-4">
      <ul className="grid gap-2 sm:grid-cols-2">
        <li className="rounded-lg bg-neutral-bg3 px-4 py-3 text-body text-neutral-fg1">
          {t("pass", { pass })}
        </li>
        <li className="rounded-lg bg-neutral-bg3 px-4 py-3 text-body text-neutral-fg1">
          {t("loops", { loops })}
        </li>
      </ul>
      {gates.length > 0 ? (
        <div>
          <h3 className="text-subtitle text-neutral-fg1">{t("gates")}</h3>
          <ul className="mt-2 grid gap-x-6 gap-y-1.5 md:grid-cols-2">
            {gates.map((gate) => {
              const key = `gate.${gate.id.replace(/-/g, "_")}`;
              return (
                <li key={gate.id} className="flex items-start gap-2 text-body text-neutral-fg2">
                  <ShieldCheck
                    aria-hidden
                    strokeWidth={ICON_STROKE}
                    className="mt-0.5 size-4 shrink-0 text-status-success-fg"
                  />
                  <span>{t.has(key) ? t(key) : t("gateFallback", { id: gate.id })}</span>
                </li>
              );
            })}
          </ul>
        </div>
      ) : null}
      {rulesPacks.length > 0 ? (
        <div>
          <h3 className="text-subtitle text-neutral-fg1">{t("packs")}</h3>
          <ul className="mt-1 flex flex-wrap gap-2">
            {rulesPacks.map((pack) => (
              <li
                key={`${pack.packId}@${pack.version}`}
                className="inline-flex min-h-9 items-center gap-2 rounded-full bg-neutral-bg3 py-1 pr-1.5 pl-3"
              >
                <span className="font-mono text-caption text-neutral-fg1">
                  {`${pack.packId}@${pack.version}`}
                </span>
                <Badge
                  appearance="tint"
                  color={pack.resolved ? "success" : "neutral"}
                  size="sm"
                >
                  {pack.resolved ? t("packActive") : t("packPending")}
                </Badge>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </div>
  );
}
