import { useTranslations } from "next-intl";

import { Badge, type BadgeColor } from "@/components/ui/badge";
import type { ApprovalState } from "@/lib/types/approval";

const COLOR: Record<ApprovalState, BadgeColor> = {
  pending_approval: "brand",
  changes_requested: "warning",
  approved: "success",
  withdrawn: "neutral",
  not_applicable: "neutral",
};

/** Approval request state (`approval.state.*`). */
export function ApprovalStateBadge({ state }: { state: ApprovalState }) {
  const t = useTranslations("approval.state");
  return (
    <Badge appearance="tint" color={COLOR[state] ?? "neutral"} dot data-testid="approval-state">
      {t(state)}
    </Badge>
  );
}
