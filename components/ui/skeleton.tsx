import * as React from "react";

import { cn } from "@/lib/utils";

/* JagaRupa skeleton: flat neutral well (12px radius) with a soft opacity
   pulse; the pulse stops under reduced motion. Give it a size. */
function Skeleton({
  className,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      aria-hidden
      className={cn("shimmer rounded-md bg-neutral-bg4", className)}
      {...props}
    />
  );
}

export { Skeleton };
