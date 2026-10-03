"use client";

import { useMemo } from "react";

import { useTranslations } from "next-intl";

import { denseTable } from "@/components/ops/dense";
import { Badge, type BadgeColor } from "@/components/ui/badge";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import type { TraceRole, TraceSpan } from "@/lib/types/eval";
import { cn } from "@/lib/utils";

import { num } from "./eval-format";
import { useAppLocale } from "./use-app-locale";

/** Categorical service tones; status colors stay reserved for ok and failed. */
const ROLE_COLOR: Record<TraceRole, BadgeColor> = {
  "jr-web": "neutral",
  "jr-api": "informative",
  "jr-mcp": "orange",
  foundry: "purple",
  other: "subtle",
};

const ROLE_BAR: Record<TraceRole, string> = {
  "jr-web": "bg-chart-3",
  "jr-api": "bg-chart-5",
  "jr-mcp": "bg-chart-4",
  foundry: "bg-chart-6",
  other: "bg-neutral-fg3",
};

/** Indent per tree level and the x of the first guide inside the cell (px-3). */
const INDENT = 16;
const GUIDE_X = 12 + 4;

/** Registry attributes shown per span (FR-046), in display order. */
const ATTRS: Array<{ key: string; label: "step" | "loop" | "stage" | "verdict" | "engine" | "ruleIds" | "cost" | "latency" | "outcome" | "goldenBrief" }> = [
  { key: "jagarupa.step", label: "step" },
  { key: "jagarupa.loop", label: "loop" },
  { key: "jagarupa.stage", label: "stage" },
  { key: "jagarupa.verdict", label: "verdict" },
  { key: "jagarupa.engine", label: "engine" },
  { key: "jagarupa.rule_ids", label: "ruleIds" },
  { key: "jagarupa.cost_usd", label: "cost" },
  { key: "jagarupa.latency_ms", label: "latency" },
  { key: "jagarupa.outcome", label: "outcome" },
  { key: "jagarupa.golden_brief", label: "goldenBrief" },
];

function depthOf(span: TraceSpan, byId: Map<string, TraceSpan>): number {
  let depth = 0;
  let parent = span.parentId ? byId.get(span.parentId) : undefined;
  while (parent && depth < 12) {
    depth += 1;
    parent = parent.parentId ? byId.get(parent.parentId) : undefined;
  }
  return depth;
}

/** Spans of one run in time order with a waterfall bar and registry attributes (FR-046). */
export function TraceTimeline({ spans }: { spans: TraceSpan[] }) {
  const t = useTranslations("trace");
  const locale = useAppLocale();

  const rows = useMemo(() => {
    const sorted = [...spans].sort((a, b) => Date.parse(a.start) - Date.parse(b.start));
    const byId = new Map(sorted.map((s) => [s.spanId, s]));
    const t0 = sorted.length ? Date.parse(sorted[0].start) : 0;
    const end = sorted.reduce((max, s) => Math.max(max, Date.parse(s.start) + s.durationMs), t0);
    const total = Math.max(1, end - t0);
    return sorted.map((span) => {
      const offset = Date.parse(span.start) - t0;
      return {
        span,
        depth: depthOf(span, byId),
        offset,
        left: (offset / total) * 100,
        width: Math.max(0.5, (span.durationMs / total) * 100),
      };
    });
  }, [spans]);

  const format = (key: string, value: unknown): string => {
    if (Array.isArray(value)) return value.join(", ");
    if (typeof value === "number") {
      return num(value, locale, key === "jagarupa.cost_usd" ? 4 : 0) ?? String(value);
    }
    return String(value);
  };

  return (
    <div className="scrollbar-thin overflow-x-auto">
      <Table className={denseTable}>
        <TableHeader>
          <TableRow>
            <TableHead className="min-w-64">{t("colSpan")}</TableHead>
            <TableHead>{t("colService")}</TableHead>
            <TableHead className="text-right">{t("colOffset")}</TableHead>
            <TableHead className="text-right">{t("colDuration")}</TableHead>
            <TableHead className="min-w-48">
              <span className="sr-only">{t("colTimeline")}</span>
            </TableHead>
            <TableHead>{t("colDetail")}</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {rows.map(({ span, depth, offset, left, width }) => (
            <TableRow key={span.spanId}>
              <TableCell className="relative">
                {Array.from({ length: depth }, (_, level) => (
                  <span
                    key={level}
                    aria-hidden
                    className="absolute top-0 -bottom-px w-px bg-neutral-stroke1"
                    style={{ left: GUIDE_X + level * INDENT }}
                  />
                ))}
                {depth > 0 ? (
                  <span
                    aria-hidden
                    className="absolute top-1/2 h-px w-2.5 bg-neutral-stroke1"
                    style={{ left: GUIDE_X + (depth - 1) * INDENT }}
                  />
                ) : null}
                <div
                  className="relative flex min-w-0 items-center gap-2"
                  style={{ paddingLeft: depth * INDENT }}
                >
                  <span
                    aria-hidden
                    className={cn(
                      "size-2 shrink-0 rounded-full",
                      span.success ? "bg-teal-500" : "bg-crimson",
                    )}
                  />
                  <span
                    className={cn(
                      "min-w-0 truncate font-mono text-[13px] leading-5",
                      span.success ? "text-neutral-fg1" : "font-semibold text-status-danger-fg",
                    )}
                  >
                    {span.name}
                  </span>
                  <span className="sr-only">{span.success ? t("ok") : t("failed")}</span>
                </div>
              </TableCell>
              <TableCell>
                <Badge appearance="tint" color={ROLE_COLOR[span.role] ?? "neutral"} size="sm">
                  {t(`role.${span.role}`)}
                </Badge>
              </TableCell>
              <TableCell className="text-right font-mono text-[13px] whitespace-nowrap text-neutral-fg3">
                {t("offset", { value: num(offset, locale, 0) ?? "0" })}
              </TableCell>
              <TableCell className="text-right font-mono text-[13px] font-semibold whitespace-nowrap text-neutral-fg1">
                {t("duration", { value: num(span.durationMs, locale, 0) ?? "0" })}
              </TableCell>
              <TableCell>
                <div className="relative h-2 w-full rounded-full bg-neutral-bg3">
                  <span
                    aria-hidden
                    className={cn(
                      "absolute inset-y-0 rounded-full",
                      span.success ? ROLE_BAR[span.role] : "bg-crimson",
                    )}
                    style={{ left: `${left}%`, width: `${Math.min(width, 100 - left)}%` }}
                  />
                </div>
              </TableCell>
              <TableCell>
                <div className="flex flex-wrap gap-1">
                  {ATTRS.filter((a) => span.attributes[a.key] !== undefined && span.attributes[a.key] !== "").map((a) => (
                    <span
                      key={a.key}
                      className="inline-flex h-5 items-center rounded-sm bg-neutral-bg3 px-1.5 font-mono text-[11px] leading-4 whitespace-nowrap text-neutral-fg2"
                    >
                      {t(`attr.${a.label}`, { value: format(a.key, span.attributes[a.key]) })}
                    </span>
                  ))}
                </div>
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  );
}
