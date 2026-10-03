import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

/**
 * Sticky bottom action bar (same rhythm as the Studio wizard bar): a white
 * strip above the phone bottom nav and its safe area (z-20, under the nav's
 * z-30), a bordered card on desktop. The raised center Create button overlaps
 * the bar's lower 16px on phones, so the bar keeps 20px bottom padding there;
 * the primary action goes last, right-aligned or full width.
 */
export function ActionBar({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <div
      className={cn(
        "sticky bottom-[calc(3.5rem+env(safe-area-inset-bottom))] z-20 -mx-4 mt-4 border-t border-neutral-stroke2 bg-card px-4 pt-3 pb-5 md:bottom-0 md:mx-0 md:rounded-lg md:border md:px-5 md:py-3",
        className,
      )}
    >
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center">{children}</div>
    </div>
  );
}
