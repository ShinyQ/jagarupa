"use client";

import { type ReactNode, useState } from "react";

import dynamic from "next/dynamic";

import { ChevronDown, ChevronRight } from "lucide-react";

import { badgeVariants } from "@/components/ui/badge";
import { ICON_STROKE } from "@/components/ui/icon-stroke";
import { type PackView, RULE_TOPICS, type RuleView } from "@/lib/types/rules";
import { cn } from "@/lib/utils";

import { SeverityPill } from "./finding-card";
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

const rowClass =
  "outline-hidden focus-ring transition-colors duration-150 ease-jr hover:bg-subtle-hover focus-visible:[outline-offset:-2px]! active:bg-subtle-pressed motion-reduce:transition-none";

/**
 * Seller "Aturan yang dicek" list (008 US7, T056; spec 017 polish): plain
 * titles grouped by topic in collapsible sections. Each row is only a
 * severity pill, the plain title and the rule ID chip; the advice disclaimer
 * lives once in the page header. From lg a sticky topic index sits on the
 * left; picking a topic opens it and scrolls to it. `children` (the packs
 * list) renders under the topics and `lead` (pack notes) above them, both in
 * the main column. Read only.
 */
export function RulesList({
  packs,
  lead,
  children,
}: {
  packs: PackView[];
  /** Notes shown above the topics in the main column (pack warnings). */
  lead?: ReactNode;
  children?: ReactNode;
}) {
  const { t, pick } = useRulesText();
  const [selected, setSelected] = useState<RuleView | null>(null);
  const [open, setOpen] = useState(false);
  const groups = byTopic(packs);
  const [collapsed, setCollapsed] = useState<Set<string>>(
    () => new Set(groups.slice(1).map((group) => group.topic)),
  );
  const [current, setCurrent] = useState<string | undefined>(groups[0]?.topic);

  function toggle(topic: string) {
    setCollapsed((existing) => {
      const next = new Set(existing);
      if (next.has(topic)) next.delete(topic);
      else next.add(topic);
      return next;
    });
  }

  function reveal(topic: string) {
    setCurrent(topic);
    setCollapsed((existing) => {
      if (!existing.has(topic)) return existing;
      const next = new Set(existing);
      next.delete(topic);
      return next;
    });
  }

  if (groups.length === 0) {
    return (
      <div className="flex flex-col gap-6">
        {lead}
        <p className="rounded-lg border border-neutral-stroke2 bg-card p-4 text-body text-neutral-fg2">
          {t("views.empty")}
        </p>
        {children}
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-[13rem_minmax(0,1fr)] lg:gap-8">
      <nav
        aria-label={t("views.topicsNav")}
        className="hidden lg:sticky lg:top-6 lg:flex lg:flex-col lg:gap-2"
      >
        <p className="px-3 text-caption font-semibold text-neutral-fg3">
          {t("views.topicsNav")}
        </p>
        <ul className="flex flex-col gap-0.5">
          {groups.map((group) => {
            const active = current === group.topic;
            return (
              <li key={group.topic}>
                <a
                  href={`#topic-${group.topic}`}
                  aria-current={active ? "location" : undefined}
                  onClick={() => reveal(group.topic)}
                  className={cn(
                    "flex min-h-9 items-center gap-2 rounded-md px-3 text-body",
                    rowClass,
                    active
                      ? "bg-brand-subtle font-semibold text-brand-subtle-foreground"
                      : "text-neutral-fg2",
                  )}
                >
                  <span className="min-w-0 flex-1 truncate">
                    {t(`views.topics.${group.topic}`)}
                  </span>
                  <span className="text-caption text-neutral-fg3 tabular-nums">
                    {group.rules.length}
                  </span>
                </a>
              </li>
            );
          })}
        </ul>
      </nav>

      <div className="flex min-w-0 flex-col gap-3">
        {lead ? <div className="mb-1">{lead}</div> : null}
        {groups.map((group) => {
          const expanded = !collapsed.has(group.topic);
          const panelId = `topic-${group.topic}-rules`;
          return (
            <section
              key={group.topic}
              aria-labelledby={`topic-${group.topic}`}
              className="flex flex-col overflow-hidden rounded-lg border border-neutral-stroke2 bg-card"
            >
              <h2 id={`topic-${group.topic}`} className="scroll-mt-6">
                <button
                  type="button"
                  aria-expanded={expanded}
                  aria-controls={panelId}
                  onClick={() => {
                    setCurrent(group.topic);
                    toggle(group.topic);
                  }}
                  className={cn(
                    "flex min-h-14 w-full items-center gap-3 px-4 py-2 text-left",
                    rowClass,
                  )}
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
                      className={cn(
                        "flex min-h-14 w-full items-center gap-3 px-4 py-3 text-left",
                        rowClass,
                      )}
                      onClick={() => {
                        setSelected(rule);
                        setOpen(true);
                      }}
                    >
                      <span className="grid min-w-0 flex-1 grid-cols-[auto_minmax(0,1fr)] items-center gap-x-2 gap-y-1.5 sm:grid-cols-[9.5rem_minmax(0,1fr)_auto] sm:gap-x-3">
                        <span className="col-span-2 text-body text-neutral-fg1 sm:col-span-1 sm:col-start-2 sm:row-start-1">
                          {pick(rule.title)}
                        </span>
                        <SeverityPill
                          severity={rule.severity}
                          label={t(`severity.${rule.severity}`)}
                          className="w-fit sm:col-start-1 sm:row-start-1"
                        />
                        <span
                          className={badgeVariants({
                            appearance: "outline",
                            color: "neutral",
                            className:
                              "w-fit font-mono font-normal sm:col-start-3 sm:row-start-1",
                          })}
                        >
                          {rule.ruleId}
                        </span>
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
        {children ? <div className="mt-3">{children}</div> : null}
      </div>
      {selected ? (
        <RuleDetail rule={selected} open={open} onOpenChange={setOpen} />
      ) : null}
    </div>
  );
}
