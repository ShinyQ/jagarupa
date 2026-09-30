import { useTranslations } from "next-intl";

import { Badge } from "@/components/ui/badge";
import { itemStateKey, itemStateTone, planStateKey, planStateTone } from "@/lib/planner/format";
import type { PlanItemState, PlanState } from "@/lib/types/planner";

/** Bahasa label of a plan item state ("Terjadwal", "Siap dicek", ...). */
export function ItemStateChip({ state }: { state: PlanItemState }) {
  const t = useTranslations("planner");
  return (
    <Badge appearance="tint" color={itemStateTone(state)} dot size="lg">
      {t(itemStateKey(state))}
    </Badge>
  );
}

export function PlanStateChip({ state }: { state: PlanState }) {
  const t = useTranslations("planner");
  return (
    <Badge appearance="tint" color={planStateTone(state)} dot size="lg">
      {t(planStateKey(state))}
    </Badge>
  );
}
