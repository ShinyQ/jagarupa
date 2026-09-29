import * as React from "react";

import { cn } from "@/lib/utils";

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
      "relative min-h-11 px-4 py-3 text-body transition-colors duration-100 ease-fluent",
      active
        ? "bg-subtle-selected font-semibold text-neutral-fg1 before:absolute before:inset-y-0 before:left-0 before:w-[3px] before:bg-primary"
        : "bg-card text-neutral-fg1 hover:bg-subtle-hover",
      className,
    )}
    {...props}
  />
));
ListGroupItem.displayName = "ListGroupItem";

export { ListGroup, ListGroupItem };
