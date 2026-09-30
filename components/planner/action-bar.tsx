import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

/** Sticky bottom action bar above the phone bottom nav (same rhythm as the Studio estimate bar). */
export function ActionBar({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <div
      className={cn(
        "sticky bottom-16 z-20 -mx-4 mt-4 border-t border-neutral-stroke2 bg-card px-4 py-3 sm:-mx-6 sm:px-6 md:bottom-0 md:mx-0 md:rounded-lg md:border",
        className,
      )}
    >
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center">{children}</div>
    </div>
  );
}
