import { APP_CONFIG } from "@/lib/config/constants";

/** localStorage key for the persisted sidebar rail state. */
export const SIDEBAR_COLLAPSED_STORAGE_KEY = "sidebar:collapsed";

/** localStorage key for recently visited pages shown in the command palette. */
export const PALETTE_RECENT_STORAGE_KEY = "command-palette:recent";

/** Normalise the configured version to full semver (e.g. "1.0" becomes "1.0.0"). */
export function formatAppVersion(version: string = APP_CONFIG.version) {
  const parts = version.replace(/^v/i, "").split(".");
  while (parts.length < 3) parts.push("0");
  return parts.slice(0, 3).join(".");
}

export type ModifierKey = "⌘" | "Ctrl";

/** Platform modifier label for shortcut hints. Call on the client only. */
export function detectModifierKey(): ModifierKey {
  if (typeof navigator === "undefined") return "⌘";
  const platform =
    (navigator as Navigator & { userAgentData?: { platform?: string } })
      .userAgentData?.platform ?? navigator.platform;
  return /mac|iphone|ipad|ipod/i.test(platform ?? "") ? "⌘" : "Ctrl";
}
