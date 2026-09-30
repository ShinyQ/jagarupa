import { useTranslations } from "next-intl";

import { Badge } from "@/components/ui/badge";
import type { HealthSeverity } from "@/lib/types/health";

const VARIANT = {
  BLOCKER: "destructive",
  MAJOR: "destructive",
  MINOR: "warning",
  INFO: "neutral",
} as const;

/** Rule severity with the Guardian severity copy (text, never color only). */
export function SeverityBadge({ severity }: { severity: HealthSeverity }) {
  const t = useTranslations("guardian.detail.severity");
  return (
    <Badge variant={VARIANT[severity] ?? "neutral"} size="sm">
      {t.has(severity) ? t(severity) : severity}
    </Badge>
  );
}
