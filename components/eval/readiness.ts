import type { EvalDataset, EvalOverview } from "@/lib/types/eval";

/** Why "Start eval" is unavailable, or null when it can start. */
export type EvalLaunchBlock = "active" | "noDataset" | "notReady" | null;

export function launchBlock(
  overview: Pick<EvalOverview, "activeEvalRunId">,
  dataset: EvalDataset | undefined,
): EvalLaunchBlock {
  if (overview.activeEvalRunId) return "active";
  if (!dataset) return "noDataset";
  if (!dataset.runnable) return "notReady";
  return null;
}

/** The golden set the launcher preselects: the newest runnable, else the newest. */
export function defaultDataset(datasets: EvalDataset[]): EvalDataset | undefined {
  return datasets.filter((d) => d.runnable).at(-1) ?? datasets.at(-1);
}
