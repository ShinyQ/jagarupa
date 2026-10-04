import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

/*
  Two content widths in practice:
  - `xl` (default, every seller page): centered, max 1280px (1520px from 1800px wide screens).
  - `full` (every ops page): fluid, spans the canvas.
  `sm`, `md` and `lg` are legacy names kept so old call sites compile; they
  resolve to `xl`. Do not use them in new code.
*/
const widths = {
  xl: "mx-auto max-w-[1280px] min-[1800px]:max-w-[1520px]",
  full: "max-w-none",
} as const;

export type PageContainerSize = "xl" | "full" | "sm" | "md" | "lg";

export type PageContainerProps = {
  children: ReactNode;
  className?: string;
  /** `xl` (seller default, 1280px centered) or `full` (ops, fluid). */
  size?: PageContainerSize;
  /** Play the 200ms page enter fade. Defaults to true (reduced-motion safe). */
  animate?: boolean;
};

/**
 * JagaRupa page frame on the warm canvas: 16px gutters and top padding on
 * phones, 32px from md up; 24px bottom padding (the shell adds the bottom
 * nav spacer). Sticky bars that bleed to the edge use `-mx-4 md:mx-0`.
 */
export function PageContainer({
  children,
  className,
  size = "xl",
  animate = true,
}: PageContainerProps) {
  return (
    <div
      className={cn(
        "w-full px-4 pt-4 pb-6 md:px-8 md:pt-8",
        widths[size === "full" ? "full" : "xl"],
        // `backwards` fill drops the transform once the animation ends, so the
        // container never becomes a containing block for fixed descendants.
        animate && "animate-enter [animation-fill-mode:backwards]!",
        className,
      )}
    >
      {children}
    </div>
  );
}
