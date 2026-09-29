import * as React from "react";

import { cn } from "@/lib/utils";

const colsMap = {
  1: "grid-cols-1",
  2: "grid-cols-1 sm:grid-cols-2",
  3: "grid-cols-1 sm:grid-cols-2 lg:grid-cols-3",
  4: "grid-cols-1 sm:grid-cols-2 xl:grid-cols-4",
} as const;

const gapMap = {
  sm: "gap-3",
  md: "gap-4",
  lg: "gap-6",
} as const;

export type GridProps = React.HTMLAttributes<HTMLDivElement> & {
  cols?: 1 | 2 | 3 | 4;
  gap?: "sm" | "md" | "lg";
};

const Grid = React.forwardRef<HTMLDivElement, GridProps>(
  ({ cols = 3, gap = "md", className, ...props }, ref) => (
    <div
      ref={ref}
      className={cn("grid", colsMap[cols], gapMap[gap], className)}
      {...props}
    />
  ),
);
Grid.displayName = "Grid";

export type ContainerProps = React.HTMLAttributes<HTMLDivElement> & {
  size?: "sm" | "md" | "lg" | "xl" | "full";
};

const sizeMap = {
  sm: "max-w-3xl",
  md: "max-w-5xl",
  lg: "max-w-7xl",
  xl: "max-w-360",
  full: "max-w-full",
} as const;

const Container = React.forwardRef<HTMLDivElement, ContainerProps>(
  ({ size = "lg", className, ...props }, ref) => (
    <div
      ref={ref}
      className={cn("mx-auto w-full px-4 md:px-6", sizeMap[size], className)}
      {...props}
    />
  ),
);
Container.displayName = "Container";

export { Grid, Container };
