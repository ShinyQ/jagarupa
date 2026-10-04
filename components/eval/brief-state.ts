import type { BadgeColor } from "@/components/ui/badge";

/** Badge color of one brief execution state inside an eval run. */
export const BRIEF_COLOR: Record<string, BadgeColor> = {
  running: "informative",
  done: "success",
  complete: "success",
  succeeded: "success",
  refused: "danger",
  failed: "danger",
  error: "danger",
  skipped: "warning",
  cancelled: "neutral",
};
