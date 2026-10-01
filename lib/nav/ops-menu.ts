import {
  Activity,
  ClipboardCheck,
  FlaskConical,
  type LucideIcon,
  Ruler,
  Tags,
  Users,
} from "lucide-react";

export const OPS_EVAL_HREF = "/ops/eval";
export const OPS_LABELS_HREF = "/ops/eval/labels";
export const OPS_STUDIES_HREF = "/ops/eval/studies";
export const OPS_CALIBRATION_HREF = "/ops/eval/calibration";
export const OPS_AUDIT_HREF = "/ops/audit";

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

/** Operator audit view of one tenant, optionally one record (010 FR-050, 016 FR-045). */
export function opsAuditHref(tenantId?: string | null, recordId?: string | null, page?: number): string {
  const params = new URLSearchParams();
  if (tenantId) params.set("tenant", tenantId);
  if (recordId) params.set("record", recordId);
  if (page && page > 1) params.set("page", String(page));
  const query = params.toString();
  return query ? `${OPS_AUDIT_HREF}?${query}` : OPS_AUDIT_HREF;
}

/** Operator trace view of one run (016 FR-045, FR-046). */
export function opsTraceHref(runId: string): string {
  return `/ops/traces/${encodeURIComponent(runId)}`;
}

export type OpsNavItem = {
  id: "overview" | "labels" | "studies" | "calibration" | "audit";
  href: string;
  /** Key under `eval.nav`. */
  labelKey: "overview" | "labels" | "studies" | "calibration" | "audit";
  icon: LucideIcon;
  exact?: boolean;
};

/** Operator destinations (016 eval, 010 audit). The seller menu stays untouched; Akun links here for operators. */
export const OPS_MENU: readonly OpsNavItem[] = [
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
/** Operator area (013 US9): platform operators only, outside the seller surface. */
export const OPS_HEALTH_HREF = "/ops/health";

/** Operator audit (010 T085): one tenant's audit records and chain, read-only. */
export const OPS_AUDIT_HREF = "/ops/audit";

export function opsAuditHref(tenantId: string): string {
  return `${OPS_AUDIT_HREF}?${new URLSearchParams({ tenantId }).toString()}`;
}

/** Base for record links: `${opsAuditRecordBase(tenantId)}/${recordId}`. */
export function opsAuditRecordBase(tenantId: string): string {
  return `${OPS_AUDIT_HREF}/${encodeURIComponent(tenantId)}`;
}

export type OpsMenuItem = { href: string; labelKey: "navHealth" | "nav" };

/** Labels live under `ops.audit.*`. */
export const OPS_MENU: readonly OpsMenuItem[] = [
  { href: OPS_HEALTH_HREF, labelKey: "navHealth" },
  { href: OPS_AUDIT_HREF, labelKey: "nav" },
];
