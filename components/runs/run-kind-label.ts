/** Key under `runs.kind` for a run kind; unknown kinds fall back to a generic label. */
export function runKindKey(kind: string): "self_test" | "unknown" {
  return kind === "self_test" ? "self_test" : "unknown";
}
