import {
  ImageIcon,
  Images,
  ListChecks,
  type LucideIcon,
  Megaphone,
  Palette,
  Settings,
  UserRound,
} from "lucide-react";

export const STUDIO_HREF = "/app/studio";
export const STUDIO_REPLAYS_HREF = "/app/studio/replays";

/** Studio run page of a campaign or replay run. */
export function studioRunHref(runId: string): string {
  return `${STUDIO_HREF}/runs/${encodeURIComponent(runId)}`;
}

/** Studio brief form prefilled from a finished run (FR-007). */
export function studioRestoreHref(runId: string): string {
  return `${STUDIO_HREF}?fromRunId=${encodeURIComponent(runId)}`;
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
 */
export const SELLER_MENU: readonly SellerNavItem[] = [
  { id: "studio", href: STUDIO_HREF, labelKey: "studio", icon: Megaphone },
  { id: "library", href: "/app/library", labelKey: "library", icon: Images },
  { id: "brand", href: "/app/brand", labelKey: "brand", icon: Palette },
  { id: "runs", href: "/app/runs", labelKey: "runs", icon: ListChecks },
  {
    id: "account",
    href: "/app/account",
    labelKey: "account",
    icon: UserRound,
    alsoActiveFor: ["/app/settings"],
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

export type SettingsNavItem = {
  id: "shop" | "engines";
  href: string;
  /** Keys under `seller.account`. */
  labelKey: "settingsLink" | "enginesLink";
  hintKey: "settingsHint" | "enginesHint";
  icon: LucideIcon;
};

/** Settings pages opened from Akun (the bottom nav stays at 5 items). */
export const SETTINGS_MENU: readonly SettingsNavItem[] = [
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
];
