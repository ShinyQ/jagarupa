import {
  Activity,
  History,
  ImageIcon,
  type LucideIcon,
  Scale,
  Settings,
} from "lucide-react";

import { HEALTH_HREF } from "@/lib/nav/health-menu";
import {
  AUDIT_HREF,
  ENGINE_SETTINGS_HREF,
  RULES_HREF,
  SHOP_SETTINGS_HREF,
} from "@/lib/nav/seller-menu";

/**
 * Account page links, kept apart from `seller-menu.ts` so their icons stay out
 * of the shared seller client chunk (FR-032 first-load budget).
 */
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
