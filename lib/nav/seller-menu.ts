import {
  House,
  ImageIcon,
  Images,
  ListChecks,
  type LucideIcon,
  Palette,
  Settings,
  UserRound,
} from "lucide-react";

export type SellerNavItem = {
  id: "home" | "library" | "brand" | "runs" | "account";
  href: string;
  /** Key under `common.nav`. */
  labelKey: "home" | "library" | "brand" | "runs" | "account";
  icon: LucideIcon;
  /** Only an exact match marks the item active (home is a prefix of every route). */
  exact?: boolean;
  /** Extra route prefixes that belong to this destination. */
  alsoActiveFor?: string[];
};

/**
 * Seller destinations (FR-028): at most 5. Beranda, Pustaka (003 FR-030),
 * Merek (004), Proses and Akun. Settings open from Akun.
 */
export const SELLER_MENU: readonly SellerNavItem[] = [
  { id: "home", href: "/app", labelKey: "home", icon: House, exact: true },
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
