"use client";

import { useState } from "react";

import dynamic from "next/dynamic";

import { ChevronDown, ChevronRight } from "lucide-react";

import { badgeVariants } from "@/components/ui/badge";
import { type PackView, RULE_TOPICS, type RuleView } from "@/lib/types/rules";
import { cn } from "@/lib/utils";

import { AdviceLabel } from "./advice-label";
import { SeverityPill } from "./finding-card";
import { useRulesText } from "./use-rules-text";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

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
 * topic in collapsible sections, with a severity pill, pack version and the
 * advice label; read only.
 */
export function RulesList({ packs }: { packs: PackView[] }) {
  const { t, pick } = useRulesText();
  const [selected, setSelected] = useState<RuleView | null>(null);
  const [open, setOpen] = useState(false);
  const groups = byTopic(packs);
  const [collapsed, setCollapsed] = useState<Set<string>>(
    () => new Set(groups.slice(1).map((group) => group.topic)),
  );

  function toggle(topic: string) {
    setCollapsed((current) => {
      const next = new Set(current);
      if (next.has(topic)) next.delete(topic);
      else next.add(topic);
      return next;
    });
  }

  if (groups.length === 0) {
    return (
      <p className="rounded-lg border border-neutral-stroke2 bg-card p-4 text-body text-neutral-fg2">
        {t("views.empty")}
      </p>
    );
  }

  return (
    <div className="flex flex-col gap-3">
      {groups.map((group) => {
        const expanded = !collapsed.has(group.topic);
        const panelId = `topic-${group.topic}-rules`;
        return (
          <section
            key={group.topic}
            aria-labelledby={`topic-${group.topic}`}
            className="flex flex-col overflow-hidden rounded-lg border border-neutral-stroke2 bg-card"
          >
            <h2 id={`topic-${group.topic}`}>
              <button
                type="button"
                aria-expanded={expanded}
                aria-controls={panelId}
                onClick={() => toggle(group.topic)}
                className="flex min-h-14 w-full items-center gap-3 px-4 py-2 text-left outline-hidden focus-ring transition-colors duration-150 ease-jr hover:bg-subtle-hover focus-visible:[outline-offset:-2px]! active:bg-subtle-pressed motion-reduce:transition-none"
              >
                <span className="min-w-0 flex-1 text-subtitle text-neutral-fg1">
                  {t(`views.topics.${group.topic}`)}
                </span>
                <span
                  className={badgeVariants({
                    appearance: "tint",
                    color: "neutral",
                  })}
                >
                  {t("views.ruleCount", { count: group.rules.length })}
                </span>
                <ChevronDown
                  aria-hidden
                  strokeWidth={ICON_STROKE}
                  className={cn(
                    "size-5 shrink-0 text-neutral-fg3 transition-transform duration-150 ease-jr motion-reduce:transition-none",
                    expanded && "rotate-180",
                  )}
                />
              </button>
            </h2>
            <ul
              id={panelId}
              hidden={!expanded}
              className="flex flex-col divide-y divide-neutral-stroke2 border-t border-neutral-stroke2"
            >
              {group.rules.map((rule) => (
                <li key={rule.ruleId}>
                  <button
                    type="button"
                    aria-label={t("views.openRule", { ruleId: rule.ruleId })}
                    className="flex min-h-16 w-full items-center gap-3 px-4 py-3 text-left outline-hidden focus-ring transition-colors duration-150 ease-jr hover:bg-subtle-hover focus-visible:[outline-offset:-2px]! active:bg-subtle-pressed motion-reduce:transition-none"
                    onClick={() => {
                      setSelected(rule);
                      setOpen(true);
                    }}
                  >
                    <span className="flex min-w-0 flex-1 flex-col gap-1.5">
                      <span className="text-body text-neutral-fg1">
                        {pick(rule.title)}
                      </span>
                      <span className="flex flex-wrap items-center gap-x-2 gap-y-1 text-caption">
                        <SeverityPill
                          severity={rule.severity}
                          label={t(`severity.${rule.severity}`)}
                        />
                        {rule.status !== "active" ? (
                          <span
                            className={badgeVariants({
                              appearance: "outline",
                              color: "neutral",
                            })}
                          >
                            {t(`views.status.${rule.status}`)}
                          </span>
                        ) : null}
                        <span className="font-mono text-neutral-fg3">
                          {rule.ruleId}
                        </span>
                        <span className="text-neutral-fg3">
                          {t("views.packVersion", {
                            version: rule.packVersion,
                          })}
                        </span>
                      </span>
                      {!rule.verified ? <AdviceLabel /> : null}
                    </span>
                    <ChevronRight
                      aria-hidden
                      strokeWidth={ICON_STROKE}
                      className="size-4 shrink-0 text-neutral-fg3"
                    />
                  </button>
                </li>
              ))}
            </ul>
          </section>
        );
      })}
      {selected ? (
        <RuleDetail rule={selected} open={open} onOpenChange={setOpen} />
      ) : null}
    </div>
  );
}
