import * as React from "react";

import { cn } from "@/lib/utils";

/* JagaRupa field help text: caption size in the muted foreground. */
export type HelpTextProps = React.HTMLAttributes<HTMLParagraphElement>;

const HelpText = React.forwardRef<HTMLParagraphElement, HelpTextProps>(
  ({ className, ...props }, ref) => (
    <p
      ref={ref}
      className={cn("mt-1.5 text-caption text-neutral-fg3", className)}
      {...props}
    />
  ),
);
HelpText.displayName = "HelpText";

export { HelpText };
