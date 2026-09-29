"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { clsx } from "clsx";
import { Menu } from "lucide-react";

import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { groupNavItems, isNavActive } from "@/lib/nav/sections";
import { formatAppVersion, type ModifierKey } from "@/lib/nav/shell-meta";
import type { NavItem } from "@/lib/types/nav";
import { cn } from "@/lib/utils";

export type AppSidebarProps = {
  /** Desktop rail state (48px icon rail). Ignored when `isMobile`. */
  collapsed: boolean;
  /** Hamburger at the top of the drawer: collapse (desktop) or close (mobile). */
  onToggleCollapse: () => void;
  items: NavItem[];
  isMobile?: boolean;
  onMobileClose?: () => void;
  /** Platform modifier label for the Cmd/Ctrl+B hint. */
  modKey?: ModifierKey;
};

function Kbd({ children }: { children: React.ReactNode }) {
  return (
    <kbd className="ml-2 rounded-sm border border-hairline px-1 font-sans text-caption text-muted-foreground">
      {children}
    </kbd>
  );
}

/** Fluent 2 NavDrawer: section headers, 40px items, brand selection bar. */
export function AppSidebar({
  collapsed,
  onToggleCollapse,
  items,
  isMobile = false,
  onMobileClose,
  modKey = "⌘",
}: AppSidebarProps) {
  const pathname = usePathname();
  const rail = isMobile ? false : collapsed;
  const groups = groupNavItems(items);
  const shortcut = `${modKey}${modKey === "Ctrl" ? "+" : ""}B`;

  function withTooltip(node: React.ReactElement, label: React.ReactNode) {
    if (!rail) return node;
    return (
      <Tooltip>
        <TooltipTrigger asChild>{node}</TooltipTrigger>
        <TooltipContent side="right" sideOffset={8}>
          {label}
        </TooltipContent>
      </Tooltip>
    );
  }

  // clsx, not cn(): tailwind-merge treats `text-body` as a color and drops it.
  const itemBase = clsx(
    "group relative flex h-10 items-center rounded-md text-body outline-hidden focus-ring transition-colors duration-150 ease-fluent",
    rail ? "w-10 justify-center" : "w-full gap-3 px-3",
  );

  function renderItem(item: NavItem) {
    const Icon = item.icon;
    const active = isNavActive(pathname, item.href);
    const enabled = item.enabled !== false;
    const hasBadge = typeof item.badge === "number" && item.badge > 0;

    const body = (
      <>
        {active ? (
          <span
            aria-hidden
            className="pointer-events-none absolute inset-y-0 left-0 my-auto h-5 w-1 nav-pill"
          />
        ) : null}
        <Icon
          aria-hidden
          strokeWidth={1.5}
          className={cn(
            "size-5 shrink-0 transition-colors duration-150 ease-fluent",
            active
              ? "text-nav-active-fg"
              : "text-nav-icon group-hover:text-nav-fg",
          )}
        />
        {!rail ? (
          <span className="min-w-0 flex-1 truncate">{item.label}</span>
        ) : (
          <span className="sr-only">{item.label}</span>
        )}
        {!rail && hasBadge ? (
          <span className="rounded-sm bg-nav-badge-bg px-1.5 metric text-caption font-semibold text-nav-badge-fg">
            {item.badge}
          </span>
        ) : null}
        {rail && hasBadge ? (
          <span className="absolute top-1.5 right-1.5 size-2 rounded-full bg-nav-active-bar ring-2 ring-nav-bg" />
        ) : null}
      </>
    );

    if (!enabled) {
      return (
        <li key={item.id}>
          {withTooltip(
            <span
              aria-disabled
              className={clsx(itemBase, "cursor-not-allowed text-nav-icon")}
            >
              {body}
            </span>,
            item.label,
          )}
        </li>
      );
    }

    return (
      <li key={item.id}>
        {withTooltip(
          <Link
            href={item.href}
            onClick={isMobile ? onMobileClose : undefined}
            aria-current={active ? "page" : undefined}
            className={clsx(
              itemBase,
              active
                ? "nav-pill-surface font-semibold text-nav-active-fg"
                : "text-nav-fg hover:bg-nav-hover-bg active:bg-nav-pressed-bg",
            )}
          >
            {body}
          </Link>,
          item.label,
        )}
      </li>
    );
  }

  const hamburgerLabel = isMobile
    ? "Close navigation"
    : rail
      ? "Expand navigation"
      : "Collapse navigation";

  const hamburger = withTooltip(
    <button
      type="button"
      onClick={isMobile ? onMobileClose : onToggleCollapse}
      aria-label={hamburgerLabel}
      aria-expanded={!rail}
      aria-keyshortcuts={isMobile ? undefined : "Meta+B Control+B"}
      title={rail ? undefined : `${hamburgerLabel} (${shortcut})`}
      className="flex size-10 shrink-0 items-center justify-center rounded-md text-nav-fg outline-hidden focus-ring transition-colors duration-150 ease-fluent hover:bg-nav-hover-bg active:bg-nav-pressed-bg"
    >
      <Menu strokeWidth={1.5} className="size-5" />
    </button>,
    <span className="flex items-center">
      {hamburgerLabel} <Kbd>{shortcut}</Kbd>
    </span>,
  );

  return (
    <TooltipProvider delayDuration={300}>
      <div
        className={cn(
          "flex h-full min-h-0 flex-col overflow-hidden bg-nav-bg text-nav-fg transition-[width] duration-200 ease-fluent motion-reduce:transition-none",
          isMobile ? "w-[min(280px,85vw)]" : "border-r border-nav-border",
          !isMobile && (rail ? "w-12" : "w-[260px]"),
        )}
      >
        {/* On mobile the app bar hamburger already toggles the overlay. */}
        {!isMobile ? (
          <div className="flex shrink-0 items-center px-1 pt-1">
            {hamburger}
          </div>
        ) : null}

        <nav
          aria-label="Main"
          className={cn(
            "flex-1 scrollbar-thin overflow-x-hidden overflow-y-auto px-1 pb-2",
            isMobile ? "pt-2" : "pt-1",
          )}
        >
          {groups.map((group, index) => (
            <div key={group.section} className={cn(index > 0 && "mt-2")}>
              {rail ? (
                index > 0 ? (
                  <div
                    aria-hidden
                    className="mx-auto my-1 h-px w-6 bg-nav-border"
                  />
                ) : null
              ) : (
                <h2 className="flex h-8 items-center truncate px-3 text-caption font-semibold text-nav-section-fg">
                  {group.label}
                </h2>
              )}
              <ul className="flex flex-col gap-0.5" aria-label={group.label}>
                {group.items.map(renderItem)}
              </ul>
            </div>
          ))}
        </nav>

        {!rail ? (
          <div className="shrink-0 border-t border-nav-border px-4 py-2 metric text-caption text-nav-icon">
            v{formatAppVersion()}
          </div>
        ) : null}
      </div>
    </TooltipProvider>
  );
}
