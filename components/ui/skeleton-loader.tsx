import * as React from "react";

import { cn } from "@/lib/utils";

function SkeletonLine({
  className,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn("h-3.5 shimmer rounded-full bg-neutral-bg4", className)}
      {...props}
    />
  );
}

function SkeletonCircle({
  className,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        "size-10 shrink-0 shimmer rounded-full bg-neutral-bg4",
        className,
      )}
      {...props}
    />
  );
}

export type SkeletonLoaderProps = {
  lines?: number;
  avatar?: boolean;
  className?: string;
};

export function SkeletonLoader({
  lines = 3,
  avatar = false,
  className,
}: SkeletonLoaderProps) {
  return (
    <div aria-hidden className={cn("flex gap-3", className)}>
      {avatar ? <SkeletonCircle /> : null}
      <div className="flex-1 space-y-2.5 pt-0.5">
        {Array.from({ length: lines }, (_, i) => (
          <SkeletonLine
            key={i}
            className={i === lines - 1 ? "w-3/4" : "w-full"}
          />
        ))}
      </div>
    </div>
  );
}

export { SkeletonLine, SkeletonCircle };
