import {
  History,
  House,
  Images,
  type LucideIcon,
  Palette,
  Plus,
} from "lucide-react";

export const STUDIO_HREF = "/app/studio";
export const STUDIO_REPLAYS_HREF = "/app/studio/replays";
/** Rencana Promo (014): reached from Studio; the bottom nav stays at 5 items. */
export const PLANNER_HREF = "/app/planner";

/** Studio run page of a campaign or replay run. */
export function studioRunHref(runId: string): string {
  return `${STUDIO_HREF}/runs/${encodeURIComponent(runId)}`;
}

/** Studio brief with a product preselected (Library "Make promo", 017). */
export function studioProductHref(skuClusterId: string): string {
  return `${STUDIO_HREF}?sku=${encodeURIComponent(skuClusterId)}`;
}

/** Studio brief form prefilled from a finished run (FR-007). */
export function studioRestoreHref(runId: string): string {
  return `${STUDIO_HREF}?fromRunId=${encodeURIComponent(runId)}`;
}

/** Studio brief prefilled from an approval request the seller asked to revise (010 FR-014). */
export function studioRevisionHref(approvalId: string): string {
  return `${STUDIO_HREF}?revisionOf=${encodeURIComponent(approvalId)}`;
}

export const LIBRARY_HREF = "/app/library";
export const CAMPAIGNS_HREF = "/app/campaigns";

/** Campaign library detail (011 US3). */
export function campaignHref(campaignId: string): string {
  return `${CAMPAIGNS_HREF}/${encodeURIComponent(campaignId)}`;
}

/** Studio brief with a campaign base image pinned as style reference ("Pakai gayanya", 011 US4). */
export function studioStyleRefHref(baseAssetId: string): string {
  return `${STUDIO_HREF}?styleRef=${encodeURIComponent(baseAssetId)}`;
}

export type SellerNavId = "home" | "library" | "studio" | "runs" | "brand";

export type SellerNavItem = {
  id: SellerNavId;
  href: string;
  /** Key under `common.nav`. */
  labelKey: SellerNavId;
  icon: LucideIcon;
  /** The center Create action (clay button in the bottom nav, top of the rail). */
  primary?: boolean;
  /** Only an exact match marks the item active (home is a prefix of every route). */
  exact?: boolean;
  /** Extra route prefixes that belong to this destination. */
  alsoActiveFor?: string[];
};

export const HOME_HREF = "/app";
export const RUNS_HREF = "/app/runs";
export const BRAND_HREF = "/app/brand";
export const ACCOUNT_HREF = "/app/account";

/**
 * Seller destinations (FR-028, spec 017 hub IA): at most 5, in bottom-nav
 * order. Buat (Create) sits in the center as the primary action and owns the
 * Studio and the Rencana Promo planner. Pustaka also covers Kampanye (011),
 * Merek also covers Kesehatan Brand (013). Akun moved to the header avatar
 * menu, which also opens settings, rules and audit.
 */
export const SELLER_MENU: readonly SellerNavItem[] = [
  { id: "home", href: HOME_HREF, labelKey: "home", icon: House, exact: true },
  {
    id: "library",
    href: LIBRARY_HREF,
    labelKey: "library",
    icon: Images,
    alsoActiveFor: [CAMPAIGNS_HREF],
  },
  {
    id: "studio",
    href: STUDIO_HREF,
    labelKey: "studio",
    icon: Plus,
    primary: true,
    alsoActiveFor: [PLANNER_HREF],
  },
  { id: "runs", href: RUNS_HREF, labelKey: "runs", icon: History },
  {
    id: "brand",
    href: BRAND_HREF,
    labelKey: "brand",
    icon: Palette,
    alsoActiveFor: ["/app/health"],
  },
];

/** Routes that belong to the header avatar menu (Akun). */
export const ACCOUNT_PREFIXES: readonly string[] = [
  ACCOUNT_HREF,
  "/app/settings",
  "/app/rules",
];

export function isAccountActive(pathname: string): boolean {
  return ACCOUNT_PREFIXES.some(
    (prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`),
  );
}

export function isSellerNavActive(pathname: string, item: SellerNavItem) {
  if (item.exact) return pathname === item.href;
  return [item.href, ...(item.alsoActiveFor ?? [])].some(
    (prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`),
  );
}

/**
 * Routes where the phone bottom nav steps aside so the sticky step bar owns
 * the bottom edge: the Studio wizard only (`/app/studio`, any `?step=`), not
 * its runs or replays.
 */
export const BOTTOM_NAV_HIDDEN_ROUTES: readonly string[] = [STUDIO_HREF];

export function isBottomNavHidden(pathname: string): boolean {
  const path =
    pathname.length > 1 && pathname.endsWith("/")
      ? pathname.slice(0, -1)
      : pathname;
  return BOTTOM_NAV_HIDDEN_ROUTES.includes(path);
}

export const SHOP_SETTINGS_HREF = "/app/settings";
export const ENGINE_SETTINGS_HREF = "/app/settings/engines";
/** "Aturan yang dicek" (008 FR-063), opened from Akun; its back link returns there. */
export const RULES_HREF = "/app/rules";
export const RULES_BACK_HREF = "/app/account";

export const AUDIT_HREF = "/app/account/audit";

/** Asset audit record view (010 US3). */
export function auditRecordHref(recordId: string): string {
  return `${AUDIT_HREF}/${encodeURIComponent(recordId)}`;
}
