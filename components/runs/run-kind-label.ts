/** Key under `runs.kind` for a run kind; unknown kinds fall back to a generic label. */
export function runKindKey(kind: string): "self_test" | "library_ingest" | "unknown" {
  if (kind === "self_test" || kind === "library_ingest") return kind;
  return "unknown";
}
