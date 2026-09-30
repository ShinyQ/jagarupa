const KNOWN_KINDS = [
  "self_test",
  "library_ingest",
  "brand_kit",
  "image_probe",
  "campaign",
  "campaign_replay",
] as const;

export type RunKindKey = (typeof KNOWN_KINDS)[number] | "unknown";

/** Key under `runs.kind` for a run kind; unknown kinds fall back to a generic label. */
export function runKindKey(kind: string): RunKindKey {
  return (KNOWN_KINDS as readonly string[]).includes(kind)
    ? (kind as RunKindKey)
    : "unknown";
}
