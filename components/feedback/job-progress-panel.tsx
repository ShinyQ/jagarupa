"use client";

import { useState } from "react";

import {
  CheckCircle,
  Loader2,
  Play,
  Wifi,
  WifiOff,
  XCircle,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { MessageBar } from "@/components/ui/message-bar";
import { useJobStream } from "@/lib/hooks/useJobStream";
import { cn } from "@/lib/utils";

const modeConfig = {
  idle: {
    label: "Idle",
    icon: WifiOff,
    className: "border-neutral-stroke2 bg-neutral-bg4 text-neutral-fg2",
  },
  sse: {
    label: "Streaming",
    icon: Wifi,
    className:
      "border-status-info-border bg-status-info-bg text-status-info-fg",
  },
  poll: {
    label: "Polling",
    icon: Loader2,
    className:
      "border-status-warning-border bg-status-warning-bg text-status-warning-fg",
  },
  done: {
    label: "Complete",
    icon: CheckCircle,
    className:
      "border-status-success-border bg-status-success-bg text-status-success-fg",
  },
  error: {
    label: "Error",
    icon: XCircle,
    className:
      "border-status-danger-border bg-status-danger-bg text-status-danger-fg",
  },
};

export function JobProgressPanel() {
  const [jobId, setJobId] = useState<string | null>(null);
  const stream = useJobStream(jobId);

  async function startDemo() {
    setJobId(null);
    const res = await fetch("/api/v1/jobs", {
      method: "POST",
      credentials: "include",
    });
    const json = (await res.json()) as { data?: { id: string } };
    if (!res.ok || !json.data?.id) return;
    setJobId(json.data.id);
  }

  const mode = modeConfig[stream.mode];
  const ModeIcon = mode.icon;

  return (
    <Card>
      <CardHeader>
        <CardTitle>Long-Running Job</CardTitle>
        <CardDescription>
          SSE streaming with automatic polling fallback. Demonstrates real-time
          progress tracking for background tasks.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <Button type="button" onClick={startDemo}>
          <Play />
          Start Demo Job
        </Button>
        {jobId ? (
          <div className="animate-enter space-y-4 rounded-sm border border-neutral-stroke2 bg-neutral-bg2 p-4">
            {/* Header row */}
            <div className="flex items-center justify-between gap-3">
              <p className="min-w-0 truncate font-mono text-caption text-neutral-fg3">
                {jobId}
              </p>
              <span
                className={cn(
                  "inline-flex h-5 shrink-0 items-center gap-1 rounded-sm border px-1.5 text-caption font-semibold",
                  mode.className,
                )}
              >
                <ModeIcon
                  className={cn(
                    "size-3",
                    stream.mode === "poll" && "animate-spin",
                  )}
                />
                {mode.label}
              </span>
            </div>

            {/* Progress bar */}
            <div>
              <div className="mb-1.5 flex justify-between text-caption">
                <span className="font-semibold capitalize">
                  {stream.status}
                </span>
                <span className="metric text-neutral-fg3">
                  {stream.progress}%
                </span>
              </div>
              <div className="h-1 w-full overflow-hidden rounded-full bg-neutral-bg6">
                <div
                  className={cn(
                    "h-full rounded-full transition-[width] duration-300 ease-fluent",
                    stream.mode === "done"
                      ? "bg-success"
                      : stream.mode === "error"
                        ? "bg-status-danger-strong"
                        : "bg-primary",
                  )}
                  style={{ width: `${stream.progress}%` }}
                />
              </div>
            </div>

            {/* Log output */}
            {stream.log.length > 0 ? (
              <div className="max-h-36 scrollbar-thin overflow-y-auto rounded-sm border border-neutral-stroke2 bg-zinc-950 p-3">
                <ul className="space-y-0.5 font-mono text-xs-sm text-zinc-300">
                  {stream.log.map((line, i) => (
                    <li key={`${i}-${line}`} className="flex gap-2">
                      <span className="text-zinc-600 tabular-nums select-none">
                        {String(i + 1).padStart(2, "0")}
                      </span>
                      {line}
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}

            {/* Result */}
            {stream.result != null && stream.mode === "done" ? (
              <pre className="max-h-32 scrollbar-thin overflow-auto rounded-sm border border-neutral-stroke2 bg-zinc-950 p-3 font-mono text-xs-sm text-brand-green-300">
                {JSON.stringify(stream.result, null, 2)}
              </pre>
            ) : null}

            {stream.error ? (
              <MessageBar intent="error">{stream.error}</MessageBar>
            ) : null}
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}
