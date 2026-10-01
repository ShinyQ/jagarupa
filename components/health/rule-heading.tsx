import { useHealthLabels } from "@/lib/hooks/use-health-labels";

/** Localized rule title (FR-021) for page headings; falls back to the rule id. */
export function RuleTitle({ ruleId }: { ruleId: string }) {
  const { ruleTitle } = useHealthLabels();
  return <>{ruleTitle(ruleId)}</>;
}
