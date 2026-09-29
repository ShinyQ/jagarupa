import type { LucideIcon } from "lucide-react";

export type NavAccessRule = {
  scope: string;
  role: string;
};

/** Sidebar grouping buckets, rendered top-to-bottom in this order. */
export type NavSection =
  "workspace" | "ai" | "observability" | "administration" | "developer";

/** Section render order + human label shown as the group header. */
export const NAV_SECTION_ORDER: NavSection[] = [
  "workspace",
  "ai",
  "observability",
  "administration",
  "developer",
];

export const NAV_SECTION_LABELS: Record<NavSection, string> = {
  workspace: "Workspace",
  ai: "AI Management",
  observability: "Observability",
  administration: "Administration",
  developer: "Developer",
};

export type NavItem = {
  id: string;
  href: string;
  label: string;
  /** i18n catalog key (e.g. "nav.home"); resolved by the sidebar when present. */
  i18nKey?: string;
  icon: LucideIcon;
  enabled?: boolean;
  /** Strict scope+role rules (ALL must match). */
  requiredAccess?: NavAccessRule[];
  /** Any-of-roles rule (role only, ignores scope) — visible if the user holds
   *  ANY of these canonical roles. */
  requiredAnyRole?: string[];
  /** Sidebar group this item belongs to. Defaults to "workspace". */
  section?: NavSection;
  /** Optional live count badge (e.g. pending items). */
  badge?: number;
  /** One-line subtitle shown under the label in the command palette. */
  description?: string;
  /** Extra search terms/aliases so palette search matches synonyms
   *  (e.g. Analytics ← "usage", "metrics"). */
  keywords?: string[];
};
