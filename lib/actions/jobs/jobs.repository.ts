import "server-only";

import type { DemoJobRecord } from "./jobs.types";

/**
 * In-memory job store — demo/development only.
 *
 * SCALE-SAFETY: this lives in `globalThis`, so it is per-instance and lost on
 * restart. It only works on a single App Service instance. For horizontal
 * scaling, replace with a shared store (Redis, database, or a real queue /
 * Durable Functions) by implementing the same interface.
 */
const g = globalThis as typeof globalThis & {
  __demoJobs?: Map<string, DemoJobRecord>;
};

function store(): Map<string, DemoJobRecord> {
  if (!g.__demoJobs) g.__demoJobs = new Map();
  return g.__demoJobs;
}

export function getJob(id: string): DemoJobRecord | null {
  return store().get(id) ?? null;
}

export function setJob(record: DemoJobRecord): void {
  store().set(record.id, record);
}

export function patchJob(id: string, patch: Partial<DemoJobRecord>): void {
  const cur = store().get(id);
  if (!cur) return;
  store().set(id, { ...cur, ...patch });
}
