"use client";

import { useState } from "react";

import dynamic from "next/dynamic";

import { ChevronRight } from "lucide-react";

import { type PackView, RULE_TOPICS, type RuleView } from "@/lib/types/rules";
import { cn } from "@/lib/utils";

import { AdviceLabel } from "./advice-label";
import { SEVERITY_TEXT } from "./finding-card";
import { useRulesText } from "./use-rules-text";

const RuleDetail = dynamic(() =>
  import("./rule-detail").then((m) => m.RuleDetail),
);

type TopicGroup = { topic: string; rules: RuleView[] };

/** Effective rules by topic; a later pack (tenant, brand) wins for the same rule id. */
function byTopic(packs: PackView[]): TopicGroup[] {
  const rules = new Map<string, RuleView>();
  for (const pack of packs)
    for (const rule of pack.rules) rules.set(rule.ruleId, rule);
  const known = new Set<string>(RULE_TOPICS);
  const groups = new Map<string, RuleView[]>();
  for (const rule of rules.values()) {
    const topic = rule.topic && known.has(rule.topic) ? rule.topic : "other";
    groups.set(topic, [...(groups.get(topic) ?? []), rule]);
  }
  return [...RULE_TOPICS, "other"]
    .filter((topic) => groups.has(topic))
    .map((topic) => ({
      topic,
      rules: (groups.get(topic) ?? []).sort((a, b) =>
        a.ruleId.localeCompare(b.ruleId),
      ),
    }));
}

/**
 * Seller "Aturan yang dicek" list (008 US7, T056): plain titles grouped by
 * topic with severity, pack version and the advice label; read only.
 */
export function RulesList({ packs }: { packs: PackView[] }) {
  const { t, pick } = useRulesText();
  const [selected, setSelected] = useState<RuleView | null>(null);
  const [open, setOpen] = useState(false);
  const groups = byTopic(packs);

  if (groups.length === 0) {
    return (
      <p className="rounded-lg border border-neutral-stroke2 bg-card p-4 text-body text-neutral-fg2">
        {t("views.empty")}
      </p>
    );
  }

  return (
    <div className="flex flex-col gap-4">
      {groups.map((group) => (
        <section
          key={group.topic}
          aria-labelledby={`topic-${group.topic}`}
          className="flex flex-col rounded-lg border border-neutral-stroke2 bg-card"
        >
          <h2
            id={`topic-${group.topic}`}
            className="flex items-baseline gap-2 border-b border-neutral-stroke2 px-4 py-3 text-subtitle font-semibold text-neutral-fg1"
          >
            {t(`views.topics.${group.topic}`)}
            <span className="text-caption font-normal text-neutral-fg3">
              {t("views.ruleCount", { count: group.rules.length })}
            </span>
          </h2>
          <ul className="flex flex-col divide-y divide-neutral-stroke2">
            {group.rules.map((rule) => (
              <li key={rule.ruleId}>
                <button
                  type="button"
                  aria-label={t("views.openRule", { ruleId: rule.ruleId })}
                  className="flex min-h-14 w-full items-center gap-3 px-4 py-3 text-left outline-hidden focus-ring transition-colors duration-100 hover:bg-subtle-hover active:bg-subtle-pressed"
                  onClick={() => {
                    setSelected(rule);
                    setOpen(true);
                  }}
                >
                  <span className="flex min-w-0 flex-1 flex-col gap-1">
                    <span className="text-body text-neutral-fg1">
                      {pick(rule.title)}
                    </span>
                    <span className="flex flex-wrap items-center gap-x-2 gap-y-1 text-caption">
                      <span
                        className={cn(
                          "font-semibold",
                          SEVERITY_TEXT[rule.severity],
                        )}
                      >
                        {t(`severity.${rule.severity}`)}
                      </span>
                      <span className="font-mono text-neutral-fg3">
                        {rule.ruleId}
                      </span>
                      <span className="text-neutral-fg3">
                        {t("views.packVersion", { version: rule.packVersion })}
                      </span>
                      {rule.status !== "active" ? (
                        <span className="text-neutral-fg2">
                          {t(`views.status.${rule.status}`)}
                        </span>
                      ) : null}
                    </span>
                    {!rule.verified ? <AdviceLabel /> : null}
                  </span>
                  <ChevronRight
                    aria-hidden
                    strokeWidth={1.5}
                    className="size-4 shrink-0 text-neutral-fg3"
                  />
                </button>
              </li>
            ))}
          </ul>
        </section>
      ))}
      {selected ? (
        <RuleDetail rule={selected} open={open} onOpenChange={setOpen} />
      ) : null}
    </div>
  );
}
