import {
  Activity,
  History,
  ImageIcon,
  Images,
  ListChecks,
  type LucideIcon,
  Megaphone,
  Palette,
  Scale,
  Settings,
  UserRound,
} from "lucide-react";

export const STUDIO_HREF = "/app/studio";
export const STUDIO_REPLAYS_HREF = "/app/studio/replays";
/** Rencana Promo (014): reached from Studio; the bottom nav stays at 5 items. */
export const PLANNER_HREF = "/app/planner";

/** Studio run page of a campaign or replay run. */
export function studioRunHref(runId: string): string {
  return `${STUDIO_HREF}/runs/${encodeURIComponent(runId)}`;
}

/** Studio brief form prefilled from a finished run (FR-007). */
export function studioRestoreHref(runId: string): string {
  return `${STUDIO_HREF}?fromRunId=${encodeURIComponent(runId)}`;
}

/** Studio brief prefilled from an approval request the seller asked to revise (010 FR-014). */
export function studioRevisionHref(approvalId: string): string {
  return `${STUDIO_HREF}?revisionOf=${encodeURIComponent(approvalId)}`;
}

/** Brand health dashboard (013), reached from the home card and the Akun menu (no bottom nav slot). */
export const HEALTH_HREF = "/app/health";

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

export type SellerNavItem = {
  id: "studio" | "library" | "brand" | "runs" | "account";
  href: string;
  /** Key under `common.nav`. */
  labelKey: "studio" | "library" | "brand" | "runs" | "account";
  icon: LucideIcon;
  /** Only an exact match marks the item active (home is a prefix of every route). */
  exact?: boolean;
  /** Extra route prefixes that belong to this destination. */
  alsoActiveFor?: string[];
};

/**
 * Seller destinations (FR-028): at most 5. Buat Promo (006 T040) takes the
 * first slot; Beranda stays one tap away through the brand mark in the header.
 * Then Pustaka (003 FR-030), Merek (004), Proses and Akun. Settings open from Akun.
 * Kampanye (011) lives under Pustaka through its "Foto | Kampanye" switcher.
 */
export const SELLER_MENU: readonly SellerNavItem[] = [
  {
    id: "studio",
    href: STUDIO_HREF,
    labelKey: "studio",
    icon: Megaphone,
    alsoActiveFor: [PLANNER_HREF],
  },
  {
    id: "library",
    href: LIBRARY_HREF,
    labelKey: "library",
    icon: Images,
    alsoActiveFor: [CAMPAIGNS_HREF],
  },
  { id: "brand", href: "/app/brand", labelKey: "brand", icon: Palette },
  { id: "runs", href: "/app/runs", labelKey: "runs", icon: ListChecks },
  {
    id: "account",
    href: "/app/account",
    labelKey: "account",
    icon: UserRound,
    alsoActiveFor: ["/app/settings", "/app/rules"],
  },
];

export function isSellerNavActive(pathname: string, item: SellerNavItem) {
  if (item.exact) return pathname === item.href;
  return [item.href, ...(item.alsoActiveFor ?? [])].some(
    (prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`),
  );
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

export type SettingsNavItem = {
  id: "health" | "shop" | "engines" | "rules" | "audit";
  href: string;
  /** Keys under `seller.account`. */
  labelKey: "healthLink" | "settingsLink" | "enginesLink" | "rulesLink" | "auditLink";
  hintKey: "healthHint" | "settingsHint" | "enginesHint" | "rulesHint" | "auditHint";
  icon: LucideIcon;
};

/**
 * Pages opened from Akun (the bottom nav stays at 5 items): Kesehatan Brand
 * (013 FR-039), the settings pages and "Riwayat audit" (010 T061).
 */
export const SETTINGS_MENU: readonly SettingsNavItem[] = [
  {
    id: "health",
    href: HEALTH_HREF,
    labelKey: "healthLink",
    hintKey: "healthHint",
    icon: Activity,
  },
  {
    id: "shop",
    href: SHOP_SETTINGS_HREF,
    labelKey: "settingsLink",
    hintKey: "settingsHint",
    icon: Settings,
  },
  {
    id: "engines",
    href: ENGINE_SETTINGS_HREF,
    labelKey: "enginesLink",
    hintKey: "enginesHint",
    icon: ImageIcon,
  },
  {
    id: "rules",
    href: RULES_HREF,
    labelKey: "rulesLink",
    hintKey: "rulesHint",
    icon: Scale,
  },
  {
    id: "audit",
    href: AUDIT_HREF,
    labelKey: "auditLink",
    hintKey: "auditHint",
    icon: History,
  },
];
