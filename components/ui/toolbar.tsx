"use client";

import * as React from "react";

import { Slot } from "@radix-ui/react-slot";

import { cn } from "@/lib/utils";

/*
  JagaRupa toolbar (command bar). Transparent 44px commands (36px for `sm`)
  with an 18px icon and a label, a sand hover fill, a clay tint when pressed,
  dividers between groups, and an optional spacer to push trailing commands to
  the right. Pure flat, no shadows.

    <Toolbar aria-label="Users commands" iconOnlyBelow="sm">
      <ToolbarButton icon={<Plus />}>New user</ToolbarButton>
      <ToolbarButton icon={<RefreshCw />} onClick={refresh}>Refresh</ToolbarButton>
      <ToolbarDivider />
      <ToolbarButton icon={<Download />}>Export</ToolbarButton>
      <ToolbarSpacer />
      <SearchInput className="w-56" />
    </Toolbar>
*/

export type ToolbarBreakpoint = "sm" | "md" | "lg";

const hideLabel: Record<ToolbarBreakpoint, string> = {
  sm: "max-sm:sr-only",
  md: "max-md:sr-only",
  lg: "max-lg:sr-only",
};

const iconOnlyPadding: Record<ToolbarBreakpoint, string> = {
  sm: "max-sm:aspect-square max-sm:px-0",
  md: "max-md:aspect-square max-md:px-0",
  lg: "max-lg:aspect-square max-lg:px-0",
};

type ToolbarContextValue = { iconOnlyBelow?: ToolbarBreakpoint };
const ToolbarContext = React.createContext<ToolbarContextValue>({});

export interface ToolbarProps extends React.HTMLAttributes<HTMLDivElement> {
  /** Hide ToolbarButton labels (keep them for screen readers) below this breakpoint. */
  iconOnlyBelow?: ToolbarBreakpoint;
  /** `sm` renders 36px buttons. Defaults to 44px. */
  size?: "sm" | "default";
}

const Toolbar = React.forwardRef<HTMLDivElement, ToolbarProps>(
  ({ className, iconOnlyBelow, size = "default", ...props }, ref) => (
    <ToolbarContext.Provider value={{ iconOnlyBelow }}>
      <div
        ref={ref}
        role="toolbar"
        data-size={size}
        className={cn(
          "group/toolbar flex min-w-0 flex-wrap items-center gap-2",
          className,
        )}
        {...props}
      />
    </ToolbarContext.Provider>
  ),
);
Toolbar.displayName = "Toolbar";

export interface ToolbarButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  /** Leading icon element, e.g. `<Plus />`. Rendered 18px at 1.75 stroke. */
  icon?: React.ReactNode;
  /** `primary` renders a clay-filled command (e.g. the main "New" action). */
  appearance?: "subtle" | "primary";
  /** Overrides the Toolbar `iconOnlyBelow` for this button. */
  iconOnlyBelow?: ToolbarBreakpoint | false;
  /** Pressed / toggled state (e.g. an active filter). */
  pressed?: boolean;
  asChild?: boolean;
}

const ToolbarButton = React.forwardRef<HTMLButtonElement, ToolbarButtonProps>(
  (
    {
      className,
      icon,
      appearance = "subtle",
      iconOnlyBelow,
      pressed,
      asChild = false,
      type,
      children,
      ...props
    },
    ref,
  ) => {
    const ctx = React.useContext(ToolbarContext);
    const breakpoint =
      iconOnlyBelow === false
        ? undefined
        : (iconOnlyBelow ?? ctx.iconOnlyBelow);
    const Comp = asChild ? Slot : "button";
    const content = (
      <>
        {icon}
        {children ? (
          <span className={cn("truncate", breakpoint && hideLabel[breakpoint])}>
            {children}
          </span>
        ) : null}
      </>
    );
    return (
      <Comp
        ref={ref}
        type={asChild ? undefined : (type ?? "button")}
        aria-pressed={pressed}
        className={cn(
          "inline-flex h-11 shrink-0 items-center justify-center gap-2 rounded-md px-3 text-body font-semibold whitespace-nowrap focus-ring transition-colors duration-150 ease-jr select-none group-data-[size=sm]/toolbar:h-9 group-data-[size=sm]/toolbar:text-caption disabled:pointer-events-none aria-disabled:pointer-events-none [&_svg]:size-[18px] [&_svg]:shrink-0 [&_svg]:stroke-[1.75]",
          appearance === "primary"
            ? "bg-primary text-primary-foreground hover:bg-primary-hover active:bg-primary-pressed disabled:bg-neutral-bg3 disabled:text-neutral-fg3/70"
            : "text-neutral-fg1 hover:bg-subtle-hover active:bg-subtle-pressed disabled:text-neutral-fg3/70 aria-pressed:bg-brand-subtle aria-pressed:text-brand-subtle-foreground",
          breakpoint && children && icon && iconOnlyPadding[breakpoint],
          className,
        )}
        {...props}
      >
        {asChild ? children : content}
      </Comp>
    );
  },
);
ToolbarButton.displayName = "ToolbarButton";

const ToolbarDivider = React.forwardRef<
  HTMLDivElement,
  React.HTMLAttributes<HTMLDivElement>
>(({ className, ...props }, ref) => (
  <div
    ref={ref}
    role="separator"
    aria-orientation="vertical"
    className={cn("mx-1 h-6 w-px shrink-0 bg-neutral-stroke2", className)}
    {...props}
  />
));
ToolbarDivider.displayName = "ToolbarDivider";

const ToolbarGroup = React.forwardRef<
  HTMLDivElement,
  React.HTMLAttributes<HTMLDivElement>
>(({ className, ...props }, ref) => (
  <div
    ref={ref}
    role="group"
    className={cn("flex items-center gap-2", className)}
    {...props}
  />
));
ToolbarGroup.displayName = "ToolbarGroup";

function ToolbarSpacer({
  className,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return <div aria-hidden className={cn("flex-1", className)} {...props} />;
}
ToolbarSpacer.displayName = "ToolbarSpacer";

export { Toolbar, ToolbarButton, ToolbarDivider, ToolbarGroup, ToolbarSpacer };
