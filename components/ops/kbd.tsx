import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

/**
 * Keyboard hint chip for the dense ops register. `onFill` is for chips that
 * sit on a solid button fill (clay, crimson). Decorative by default: the
 * shortcut is also spelled out for assistive tech elsewhere.
 */
export function Kbd({
  children,
  onFill = false,
  className,
}: {
  children: ReactNode;
  onFill?: boolean;
  className?: string;
}) {
  return (
    <kbd
      aria-hidden
      className={cn(
        "inline-flex h-5 min-w-5 shrink-0 items-center justify-center rounded-sm border px-1 font-mono text-caption leading-none font-semibold",
        onFill
          ? "border-white/40 bg-white/15 text-white"
          : "border-neutral-stroke1 bg-neutral-bg1 text-neutral-fg2",
        className,
      )}
    >
      {children}
    </kbd>
  );
}
