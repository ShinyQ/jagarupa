import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

/**
 * Sticky action bar of the brand flows (setup, review, regulated). Phones:
 * full bleed, sitting on top of the fixed 56px bottom nav (z-20 under the
 * nav's z-30). The nav's center Create button rises 16px into the bar's
 * bottom edge, so the bar keeps 20px of bottom padding to keep its full-width
 * actions clear of it. From md up: a flat card pinned to the bottom.
 */
export function StickyBar({
  children,
  className,
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "sticky bottom-[calc(3.5rem+env(safe-area-inset-bottom))] z-20 -mx-4 border-t border-neutral-stroke2 bg-card px-4 pt-3 pb-5 md:bottom-0 md:py-3 md:mx-0 md:rounded-lg md:border md:px-5",
        className,
      )}
    >
      {children}
    </div>
  );
}
