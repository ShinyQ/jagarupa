import NextLink from "next/link";

import { Cpu } from "lucide-react";

import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import { ProgressBar } from "@/components/ui/progress-bar";
import type { ModelUsage } from "@/lib/actions/analytics/analytics.actions";

import { compactNumber } from "./home-utils";

export function ModelLeaderboard({
  usage,
  loading,
  failed,
}: {
  usage: ModelUsage[];
  loading: boolean;
  failed: boolean;
}) {
  if (loading) {
    return (
      <div className="space-y-4 px-5 pb-5" aria-hidden>
        {Array.from({ length: 4 }).map((_, i) => (
          <div key={i} className="space-y-2">
            <div className="h-3.5 w-2/3 skeleton-shimmer rounded-sm" />
            <div className="h-1 w-full skeleton-shimmer rounded-full" />
          </div>
        ))}
      </div>
    );
  }
  if (failed) {
    return (
      <ErrorState
        size="sm"
        title="Model usage unavailable"
        description="We couldn't load model usage right now."
      />
    );
  }
  const ranked = [...usage].sort((a, b) => b.calls - a.calls).slice(0, 5);
  if (ranked.length === 0) {
    return (
      <EmptyState
        size="sm"
        icon={Cpu}
        title="No model usage yet"
        description="Usage appears here once conversations start."
        action={
          <Button asChild size="sm" variant="outline">
            <NextLink href="/chat">Start a chat</NextLink>
          </Button>
        }
      />
    );
  }
  const max = ranked[0].calls || 1;
  const total = usage.reduce((acc, m) => acc + m.calls, 0) || 1;

  return (
    <ol className="space-y-4 px-5 pb-5">
      {ranked.map((m) => (
        <li key={m.model} className="min-w-0">
          <div className="mb-1.5 flex items-baseline justify-between gap-3">
            <span className="truncate text-body text-neutral-fg1">
              {m.model}
            </span>
            <span className="shrink-0 text-caption text-neutral-fg3 tabular-nums">
              {compactNumber(m.calls)} calls (
              {((m.calls / total) * 100).toFixed(0)}
              %)
            </span>
          </div>
          <ProgressBar
            size="md"
            value={m.calls}
            max={max}
            aria-label={`${m.model} share of calls`}
          />
        </li>
      ))}
    </ol>
  );
}
