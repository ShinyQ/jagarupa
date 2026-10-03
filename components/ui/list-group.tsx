import * as React from "react";

import { cn } from "@/lib/utils";

/* JagaRupa list group: white card (16px radius, 1px warm line) with 1px
   dividers. Hover is a fill change; active is the clay-50 tint with clay ink. */
const ListGroup = React.forwardRef<
  HTMLUListElement,
  React.HTMLAttributes<HTMLUListElement>
>(({ className, ...props }, ref) => (
  <ul
    ref={ref}
    className={cn(
      "divide-y divide-neutral-stroke2 overflow-hidden rounded-lg border border-neutral-stroke2 bg-card",
      className,
    )}
    {...props}
  />
));
ListGroup.displayName = "ListGroup";

const ListGroupItem = React.forwardRef<
  HTMLLIElement,
  React.LiHTMLAttributes<HTMLLIElement> & { active?: boolean }
>(({ active, className, ...props }, ref) => (
  <li
    ref={ref}
    className={cn(
      "relative min-h-12 px-4 py-3 text-body transition-colors duration-150 ease-jr",
      active
        ? "bg-brand-subtle font-semibold text-brand-subtle-foreground"
        : "bg-card text-neutral-fg1 hover:bg-subtle-hover",
      className,
    )}
    {...props}
  />
));
ListGroupItem.displayName = "ListGroupItem";

export { ListGroup, ListGroupItem };
