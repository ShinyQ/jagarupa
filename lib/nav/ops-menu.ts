import {
  Activity,
  ClipboardCheck,
  FlaskConical,
  HeartPulse,
  type LucideIcon,
  Route,
  Ruler,
  Tags,
  Users,
} from "lucide-react";

/** Brand health of all tenants (013 US9); the operator area home. */
export const OPS_HEALTH_HREF = "/ops/health";
/** Where sign-in, `/ops` and the no-access page send a platform operator. */
export const OPS_HOME_HREF = OPS_HEALTH_HREF;
export const OPS_EVAL_HREF = "/ops/eval";
export const OPS_LABELS_HREF = "/ops/eval/labels";
export const OPS_STUDIES_HREF = "/ops/eval/studies";
export const OPS_CALIBRATION_HREF = "/ops/eval/calibration";
export const OPS_AUDIT_HREF = "/ops/audit";
export const OPS_TRACES_HREF = "/ops/traces";

export function opsEvalRunHref(evalRunId: string): string {
  return `${OPS_EVAL_HREF}/runs/${encodeURIComponent(evalRunId)}`;
}

export function opsLabelsHref(evalRunId?: string | null): string {
  return evalRunId
    ? `${OPS_LABELS_HREF}?run=${encodeURIComponent(evalRunId)}`
    : OPS_LABELS_HREF;
}

export function opsStudyHref(studyId: string): string {
  return `${OPS_STUDIES_HREF}/${encodeURIComponent(studyId)}`;
}

/** Base for record links: `${opsAuditRecordBase(tenantId)}/${recordId}` (010 T085). */
export function opsAuditRecordBase(tenantId: string): string {
  return `${OPS_AUDIT_HREF}/${encodeURIComponent(tenantId)}`;
}

/** Operator audit view of one tenant, optionally one record (010 FR-050, T085, 016 FR-045). */
export function opsAuditHref(tenantId?: string | null, recordId?: string | null, page?: number): string {
  if (tenantId && recordId) {
    return `${opsAuditRecordBase(tenantId)}/${encodeURIComponent(recordId)}`;
  }
  const params = new URLSearchParams();
  if (tenantId) params.set("tenant", tenantId);
  if (page && page > 1) params.set("page", String(page));
  const query = params.toString();
  return query ? `${OPS_AUDIT_HREF}?${query}` : OPS_AUDIT_HREF;
}

/** Operator trace view of one run (016 FR-045, FR-046). */
export function opsTraceHref(runId: string): string {
  return `${OPS_TRACES_HREF}/${encodeURIComponent(runId)}`;
}

type OpsNavId = "health" | "overview" | "labels" | "studies" | "calibration" | "audit" | "traces";

export type OpsNavItem = {
  id: OpsNavId;
  href: string;
  /** Key under `eval.nav`. */
  labelKey: OpsNavId;
  icon: LucideIcon;
  exact?: boolean;
};

/**
 * Operator destinations: 013 health, 016 eval and traces, 010 audit. The
 * seller menu stays untouched; Akun links here for operators.
 */
export const OPS_MENU: readonly OpsNavItem[] = [
  { id: "health", href: OPS_HEALTH_HREF, labelKey: "health", icon: HeartPulse },
  {
    id: "overview",
    href: OPS_EVAL_HREF,
    labelKey: "overview",
    icon: Activity,
    exact: true,
  },
  { id: "labels", href: OPS_LABELS_HREF, labelKey: "labels", icon: Tags },
  { id: "studies", href: OPS_STUDIES_HREF, labelKey: "studies", icon: Users },
  {
    id: "calibration",
    href: OPS_CALIBRATION_HREF,
    labelKey: "calibration",
    icon: Ruler,
  },
  { id: "audit", href: OPS_AUDIT_HREF, labelKey: "audit", icon: ClipboardCheck },
  { id: "traces", href: OPS_TRACES_HREF, labelKey: "traces", icon: Route },
];

export const OPS_ACCOUNT_ICON: LucideIcon = FlaskConical;

export function isOpsNavActive(pathname: string, item: OpsNavItem): boolean {
  if (item.exact) {
    return (
      pathname === item.href || pathname.startsWith(`${item.href}/runs/`)
    );
  }
  return pathname === item.href || pathname.startsWith(`${item.href}/`);
}
