import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

const widths = {
  sm: "max-w-3xl",
  md: "max-w-5xl",
  lg: "max-w-6xl",
  xl: "max-w-7xl",
  full: "max-w-none",
} as const;

export type PageContainerProps = {
  children: ReactNode;
  className?: string;
  /** Max content width. Defaults to `full` (pages span the canvas). */
  size?: keyof typeof widths;
  /** Play the 200ms page enter fade. Defaults to true (reduced-motion safe). */
  animate?: boolean;
};

/**
 * JagaRupa page frame on the warm canvas: 16px gutters and top padding on
 * mobile, 32px from md up, 24px bottom padding.
 */
export function PageContainer({
  children,
  className,
  size = "full",
  animate = true,
}: PageContainerProps) {
  return (
    <div
      className={cn(
        "w-full px-4 pt-4 pb-6 md:px-8 md:pt-8",
        size !== "full" && "mx-auto",
        widths[size],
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
