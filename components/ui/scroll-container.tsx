import * as React from "react";

import { cn } from "@/lib/utils";

export type ScrollContainerProps = React.HTMLAttributes<HTMLDivElement> & {
  maxHeight?: string;
  orientation?: "vertical" | "horizontal" | "both";
};

const ScrollContainer = React.forwardRef<HTMLDivElement, ScrollContainerProps>(
  (
    {
      maxHeight = "400px",
      orientation = "vertical",
      className,
      style,
      ...props
    },
    ref,
  ) => (
    <div
      ref={ref}
      className={cn(
        "scrollbar-thin scrollbar-thumb-border scrollbar-track-transparent",
        orientation === "vertical" && "overflow-y-auto",
        orientation === "horizontal" && "overflow-x-auto",
        orientation === "both" && "overflow-auto",
        className,
      )}
      style={{
        maxHeight: orientation !== "horizontal" ? maxHeight : undefined,
        ...style,
      }}
      {...props}
    />
  ),
);
ScrollContainer.displayName = "ScrollContainer";

export { ScrollContainer };
