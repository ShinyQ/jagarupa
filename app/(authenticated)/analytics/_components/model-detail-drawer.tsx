"use client";

import { Coins, DollarSign, Hash, Zap } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Drawer,
  DrawerBody,
  DrawerClose,
  DrawerContent,
  DrawerDescription,
  DrawerFooter,
  DrawerHeader,
  DrawerTitle,
} from "@/components/ui/drawer";
import { ProgressBar } from "@/components/ui/progress-bar";
import type { ModelUsage } from "@/lib/actions/analytics/analytics.actions";

type Totals = { calls: number; tokens: number; cost: number };

export type ModelDetail = {
  usage: ModelUsage;
  rank: number;
  modelCount: number;
  color: string;
};

const count = (n: number) => n.toLocaleString();
const usd = (n: number) => `$${n.toFixed(2)}`;
const precise = (n: number) =>
  n > 0 && n < 0.01 ? `$${n.toFixed(4)}` : `$${n.toFixed(2)}`;
const pct = (part: number, whole: number) => (whole ? (part / whole) * 100 : 0);

export function ModelDetailDrawer({
  detail,
  totals,
  rangeLabel,
  onOpenChange,
}: {
  detail: ModelDetail | null;
  totals: Totals;
  rangeLabel: string;
  onOpenChange: (open: boolean) => void;
}) {
  const m = detail?.usage;
  const tokensPerCall = m && m.calls ? m.tokens / m.calls : 0;
  const costPerCall = m && m.calls ? m.cost / m.calls : 0;
  const costPer1k = m && m.tokens ? (m.cost / m.tokens) * 1000 : 0;

  const shares = m
    ? [
        { label: "Share of calls", value: pct(m.calls, totals.calls) },
        { label: "Share of tokens", value: pct(m.tokens, totals.tokens) },
        { label: "Share of cost", value: pct(m.cost, totals.cost) },
      ]
    : [];

  const metrics =
    m && detail
      ? [
          { label: "API calls", value: count(m.calls), icon: Zap },
          { label: "Tokens", value: count(m.tokens), icon: Coins },
          { label: "Estimated cost", value: usd(m.cost), icon: DollarSign },
          {
            label: "Rank by calls",
            value: `${detail.rank} of ${detail.modelCount}`,
            icon: Hash,
          },
        ]
      : [];

  const derived = m
    ? [
        {
          label: "Avg tokens per call",
          value: count(Math.round(tokensPerCall)),
        },
        { label: "Avg cost per call", value: precise(costPerCall) },
        { label: "Cost per 1K tokens", value: precise(costPer1k) },
      ]
    : [];

  return (
    <Drawer open={detail !== null} onOpenChange={onOpenChange}>
      <DrawerContent size="md">
        <DrawerHeader>
          <div className="flex min-w-0 items-center gap-2">
            <span
              aria-hidden
              className="inline-block size-3 shrink-0 rounded-sm"
              style={{ backgroundColor: detail?.color }}
            />
            <DrawerTitle className="font-mono" title={m?.model}>
              {m?.model ?? "Model"}
            </DrawerTitle>
          </div>
          <DrawerDescription>
            Usage metrics, {rangeLabel.toLowerCase()}
          </DrawerDescription>
        </DrawerHeader>
        <DrawerBody className="space-y-6">
          {m ? (
            <>
              <section aria-labelledby="model-detail-summary">
                <h3
                  id="model-detail-summary"
                  className="mb-2 text-subtitle text-neutral-fg1"
                >
                  Summary
                </h3>
                <dl className="grid grid-cols-2 gap-3">
                  {metrics.map(({ label, value, icon: Icon }) => (
                    <div
                      key={label}
                      className="min-w-0 rounded-md border border-neutral-stroke2 p-3"
                    >
                      <dt className="flex items-center gap-1.5 text-caption text-neutral-fg3">
                        <Icon className="h-4 w-4 shrink-0" strokeWidth={1.5} />
                        <span className="truncate">{label}</span>
                      </dt>
                      <dd className="mt-1 truncate metric text-title3 text-neutral-fg1 tabular-nums">
                        {value}
                      </dd>
                    </div>
                  ))}
                </dl>
              </section>

              <section aria-labelledby="model-detail-share">
                <h3
                  id="model-detail-share"
                  className="mb-2 text-subtitle text-neutral-fg1"
                >
                  Share of total
                </h3>
                <ul className="space-y-3">
                  {shares.map((s) => (
                    <li key={s.label} className="space-y-1.5">
                      <div className="flex items-center justify-between gap-3 text-body">
                        <span className="text-neutral-fg2">{s.label}</span>
                        <span className="text-neutral-fg1 tabular-nums">
                          {s.value.toFixed(1)}%
                        </span>
                      </div>
                      <ProgressBar value={s.value} size="md" />
                    </li>
                  ))}
                </ul>
              </section>

              <section aria-labelledby="model-detail-efficiency">
                <h3
                  id="model-detail-efficiency"
                  className="mb-2 text-subtitle text-neutral-fg1"
                >
                  Efficiency
                </h3>
                <dl className="divide-y divide-hairline rounded-md border border-neutral-stroke2">
                  {derived.map((d) => (
                    <div
                      key={d.label}
                      className="flex h-11 items-center justify-between gap-3 px-3"
                    >
                      <dt className="text-neutral-fg2">{d.label}</dt>
                      <dd className="text-neutral-fg1 tabular-nums">
                        {d.value}
                      </dd>
                    </div>
                  ))}
                </dl>
                <p className="mt-2 flex items-center gap-2 text-caption text-neutral-fg3">
                  <Badge appearance="tint" color="informative" size="sm">
                    Estimate
                  </Badge>
                  Cost is estimated from tokens at the configured rate.
                </p>
              </section>
            </>
          ) : null}
        </DrawerBody>
        <DrawerFooter>
          <DrawerClose asChild>
            <Button variant="outline">Close</Button>
          </DrawerClose>
        </DrawerFooter>
      </DrawerContent>
    </Drawer>
  );
}
