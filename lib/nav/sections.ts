import type { NavItem, NavSection } from "@/lib/types/nav";

/**
 * Shell-facing grouping of navigation. The `NavSection` keys stay stable (they
 * are persisted on each `NavItem`), while the labels shown in the sidebar and
 * command palette follow the product IA: Workspace, Build, Insights, Admin.
 */
export const SHELL_SECTION_ORDER: NavSection[] = [
  "workspace",
  "ai",
  "observability",
  "administration",
  "developer",
];

export const SHELL_SECTION_LABELS: Record<NavSection, string> = {
  workspace: "Workspace",
  ai: "Build",
  observability: "Insights",
  administration: "Admin",
  developer: "Developer",
};

/** Sections that are reachable from the command palette only. */
export const SIDEBAR_HIDDEN_SECTIONS: ReadonlySet<NavSection> = new Set([
  "developer",
]);

export type NavGroup = {
  section: NavSection;
  label: string;
  items: NavItem[];
};

export function sectionOf(item: NavItem): NavSection {
  return item.section ?? "workspace";
}

/** Group items by section in canonical order, dropping empty groups. */
export function groupNavItems(
  items: NavItem[],
  { includeHidden = false }: { includeHidden?: boolean } = {},
): NavGroup[] {
  return SHELL_SECTION_ORDER.filter(
    (section) => includeHidden || !SIDEBAR_HIDDEN_SECTIONS.has(section),
  )
    .map((section) => ({
      section,
      label: SHELL_SECTION_LABELS[section],
      items: items.filter((item) => sectionOf(item) === section),
    }))
    .filter((group) => group.items.length > 0);
}

export function isNavActive(pathname: string, href: string) {
  if (href === "/") return pathname === "/";
  return pathname === href || pathname.startsWith(`${href}/`);
}
