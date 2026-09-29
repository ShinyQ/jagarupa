import { sectionOf, SHELL_SECTION_LABELS } from "@/lib/nav/sections";
import type { NavItem } from "@/lib/types/nav";

export type Crumb = {
  label: string;
  href?: string;
};

const SEGMENT_LABELS: Record<string, string> = {
  new: "New",
  edit: "Edit",
};

function humanizeSegment(segment: string, parentId?: string) {
  const decoded = (() => {
    try {
      return decodeURIComponent(segment);
    } catch {
      return segment;
    }
  })();
  if (SEGMENT_LABELS[decoded]) return SEGMENT_LABELS[decoded];
  if (parentId === "chat") return "Conversation";
  // Opaque ids (uuids, long hashes) collapse to a short mono-friendly label.
  if (/^[0-9a-f-]{16,}$/i.test(decoded)) return `${decoded.slice(0, 8)}...`;
  return decoded
    .replace(/[-_]+/g, " ")
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

/**
 * Derive page header breadcrumbs from the pathname: section, then the matching nav
 * item (longest href prefix), then any trailing sub-segments.
 */
export function resolveBreadcrumbs(
  pathname: string,
  items: NavItem[],
): Crumb[] {
  const match = items
    .filter(
      (item) =>
        item.href !== "/" &&
        (pathname === item.href || pathname.startsWith(`${item.href}/`)),
    )
    .sort((a, b) => b.href.length - a.href.length)[0];

  if (!match) {
    const segments = pathname.split("/").filter(Boolean);
    return segments.map((segment, i) => ({
      label: humanizeSegment(segment),
      href:
        i < segments.length - 1
          ? `/${segments.slice(0, i + 1).join("/")}`
          : undefined,
    }));
  }

  const crumbs: Crumb[] = [
    { label: SHELL_SECTION_LABELS[sectionOf(match)] },
    { label: match.label, href: match.href },
  ];

  const rest = pathname.slice(match.href.length).split("/").filter(Boolean);
  let href = match.href;
  for (const segment of rest) {
    href = `${href}/${segment}`;
    crumbs.push({ label: humanizeSegment(segment, match.id), href });
  }

  // The last crumb is the current page and is never a link.
  const last = crumbs[crumbs.length - 1];
  if (last) crumbs[crumbs.length - 1] = { label: last.label };
  return crumbs;
}
