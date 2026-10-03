import { BadgeCheck, History, RefreshCw } from "lucide-react";

/** Secondary brand kit actions next to Edit: subtle buttons on desktop, the "more" menu below. */
export const KIT_SECONDARY_LINKS = [
  { id: "regenerate", href: "/app/brand/setup", icon: RefreshCw },
  { id: "history", href: "/app/brand/history", icon: History },
  { id: "regulated", href: "/app/brand/regulated", icon: BadgeCheck },
] as const;

export type KitSecondaryId = (typeof KIT_SECONDARY_LINKS)[number]["id"];
