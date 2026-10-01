"use client";

/**
 * Code-split health widgets (seller first-load budget, FR-032 of 001): the
 * paginated tables and the export menu pull in the Radix menu and popper,
 * so they load on demand like the charts in `components/charts/lazy.tsx`.
 */
import dynamic from "next/dynamic";

import { DataTableSkeleton } from "@/components/data/data-table-shell";

export const LazyRulesTable = dynamic(
  () => import("./rules-table").then((m) => m.RulesTable),
  { loading: () => <DataTableSkeleton rows={5} columns={6} /> },
);

export const LazyOccurrenceTable = dynamic(
  () => import("./occurrence-table").then((m) => m.OccurrenceTable),
  { loading: () => <DataTableSkeleton rows={5} columns={6} /> },
);

export const LazySafetyEventsTable = dynamic(
  () => import("./safety-events-table").then((m) => m.SafetyEventsTable),
  { loading: () => <DataTableSkeleton rows={5} columns={4} /> },
);

export const LazyExportMenu = dynamic(
  () => import("./export-menu").then((m) => m.ExportMenu),
  { ssr: false, loading: () => <div aria-hidden className="h-11 w-28" /> },
);
