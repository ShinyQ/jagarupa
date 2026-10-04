"use client";

/**
 * Lazy chart entry points. Recharts is a heavy dependency, so it is code-split
 * out of the initial page bundle and loaded on demand with a sized shimmer
 * placeholder (prevents layout shift while the chunk streams in).
 */
import dynamic from "next/dynamic";

import { cn } from "@/lib/utils";

export function ChartFallback({
  height = 260,
  className,
}: {
  height?: number;
  className?: string;
}) {
  return (
    <div
      aria-hidden
      className={cn("w-full shimmer rounded-md bg-neutral-bg4", className)}
      style={{ height }}
    />
  );
}

export const ChartArea = dynamic(
  () => import("@/components/charts").then((m) => m.ChartArea),
  { ssr: false, loading: () => <ChartFallback /> },
);

export const ChartLine = dynamic(
  () => import("@/components/charts").then((m) => m.ChartLine),
  { ssr: false, loading: () => <ChartFallback /> },
);

export const ChartBar = dynamic(
  () => import("@/components/charts").then((m) => m.ChartBar),
  { ssr: false, loading: () => <ChartFallback /> },
);

export const ChartDonut = dynamic(
  () => import("@/components/charts").then((m) => m.ChartDonut),
  { ssr: false, loading: () => <ChartFallback height={240} /> },
);

export const ChartSparkline = dynamic(
  () => import("@/components/charts").then((m) => m.ChartSparkline),
  { ssr: false, loading: () => <ChartFallback height={32} /> },
);
