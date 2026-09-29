"use client";

import Image from "next/image";
import Link from "next/link";

import {
  BookOpen,
  CircleHelp,
  Command,
  Grip,
  Keyboard,
  Menu,
  Search,
  Settings,
} from "lucide-react";

import {
  AppBarButton,
  appBarButtonClass,
} from "@/components/layout/app-bar-button";
import { NotificationDropdown } from "@/components/layout/notification-dropdown";
import { ThemeToggle } from "@/components/layout/theme-toggle";
import { UserMenu, type UserMenuUser } from "@/components/layout/user-menu";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuShortcut,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { APP_CONFIG } from "@/lib/config/constants";
import { groupNavItems } from "@/lib/nav/sections";
import { formatAppVersion, type ModifierKey } from "@/lib/nav/shell-meta";
import type { NavItem } from "@/lib/types/nav";

export type TopbarProps = {
  /** RBAC-filtered navigation, listed in the app launcher flyout. */
  items: NavItem[];
  user?: UserMenuUser | null;
  modKey: ModifierKey;
  mobileNavOpen: boolean;
  onToggleMobileNav: () => void;
  onOpenPalette: () => void;
  onSignOut: () => void;
};

const flyoutClass = "rounded-lg border border-border-strong bg-popover p-1";

function AppLauncher({ items }: { items: NavItem[] }) {
  const launchable = groupNavItems(items).flatMap((g) => g.items);
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <AppBarButton aria-label="App launcher" title="App launcher">
          <Grip strokeWidth={1.5} />
        </AppBarButton>
      </DropdownMenuTrigger>
      <DropdownMenuContent
        align="start"
        sideOffset={4}
        className={`${flyoutClass} w-[19rem] max-w-[calc(100vw-1rem)] p-2`}
      >
        <DropdownMenuLabel className="px-2 pt-1 pb-2 text-subtitle">
          Apps
        </DropdownMenuLabel>
        <div className="grid grid-cols-3 gap-1">
          {launchable.map((item) => {
            const Icon = item.icon;
            return (
              <DropdownMenuItem
                key={item.id}
                asChild
                className="flex h-[76px] flex-col items-center justify-center gap-1.5 rounded-md px-1 text-center text-caption"
              >
                <Link href={item.href}>
                  <Icon
                    strokeWidth={1.5}
                    className="size-6! text-brand-foreground"
                  />
                  <span className="w-full truncate">{item.label}</span>
                </Link>
              </DropdownMenuItem>
            );
          })}
        </div>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

function HelpMenu({
  hasComponents,
  modKey,
  onOpenPalette,
}: {
  hasComponents: boolean;
  modKey: ModifierKey;
  onOpenPalette: () => void;
}) {
  const plus = modKey === "Ctrl" ? "+" : "";
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <AppBarButton aria-label="Help" title="Help">
          <CircleHelp strokeWidth={1.5} />
        </AppBarButton>
      </DropdownMenuTrigger>
      <DropdownMenuContent
        align="end"
        sideOffset={4}
        className={`${flyoutClass} w-64`}
      >
        <DropdownMenuLabel className="px-2 py-1.5 text-subtitle">
          Help
        </DropdownMenuLabel>
        <DropdownMenuItem className="gap-2" onSelect={() => onOpenPalette()}>
          <Command strokeWidth={1.5} className="size-4 text-neutral-fg3" />
          Search commands
          <DropdownMenuShortcut>{`${modKey}${plus}K`}</DropdownMenuShortcut>
        </DropdownMenuItem>
        <DropdownMenuItem disabled className="gap-2 opacity-100!">
          <Keyboard strokeWidth={1.5} className="size-4 text-neutral-fg3" />
          Toggle navigation
          <DropdownMenuShortcut>{`${modKey}${plus}B`}</DropdownMenuShortcut>
        </DropdownMenuItem>
        {hasComponents ? (
          <DropdownMenuItem asChild className="gap-2">
            <Link href="/example">
              <BookOpen strokeWidth={1.5} className="size-4 text-neutral-fg3" />
              Component library
            </Link>
          </DropdownMenuItem>
        ) : null}
        <DropdownMenuSeparator />
        <p className="px-2 py-1.5 text-caption text-neutral-fg3">
          {APP_CONFIG.name} v{formatAppVersion()}
        </p>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

/**
 * Fluent 2 app bar (Microsoft 365 admin center pattern): full width, 48px,
 * launcher + product on the left, search in the center, account on the right.
 */
export function Topbar({
  items,
  user,
  modKey,
  mobileNavOpen,
  onToggleMobileNav,
  onOpenPalette,
  onSignOut,
}: TopbarProps) {
  const shortcut = modKey === "Ctrl" ? "Ctrl K" : "⌘K";
  const hasComponents = items.some(
    (i) => i.id === "example" && i.enabled !== false,
  );

  return (
    <header className="relative z-40 grid h-12 shrink-0 grid-cols-[auto_1fr_auto] items-center gap-2 bg-appbar-bg px-1 text-appbar-fg sm:px-2">
      <div className="flex min-w-0 items-center">
        <AppBarButton
          className="lg:hidden"
          onClick={onToggleMobileNav}
          aria-label={mobileNavOpen ? "Close navigation" : "Open navigation"}
          aria-expanded={mobileNavOpen}
          aria-controls="mobile-sidebar"
        >
          <Menu strokeWidth={1.5} />
        </AppBarButton>
        <span className="hidden sm:inline-flex">
          <AppLauncher items={items} />
        </span>
        <Link
          href="/home"
          aria-label={`${APP_CONFIG.name} home`}
          className="ml-1 flex h-9 min-w-0 items-center gap-2 rounded-md px-1.5 text-appbar-fg outline-hidden focus-ring-appbar transition-colors duration-150 ease-fluent hover:bg-appbar-hover active:bg-appbar-pressed"
        >
          {/* The logo is brand blue, so it sits on a white tile to stay
              visible on the brand app bar. */}
          <span className="flex size-7 shrink-0 items-center justify-center rounded-sm bg-appbar-logo-bg">
            <Image
              src="/images/mii.png"
              alt=""
              width={24}
              height={24}
              className="size-6 object-contain"
              priority
            />
          </span>
          <span className="hidden truncate text-subtitle sm:inline">
            {APP_CONFIG.name}
          </span>
        </Link>
      </div>

      <div className="flex min-w-0 justify-center px-2">
        <button
          type="button"
          onClick={onOpenPalette}
          aria-label="Search (Command K)"
          aria-keyshortcuts="Meta+K Control+K"
          className="group hidden h-8 w-full max-w-[468px] items-center gap-2 rounded-md border border-appbar-search-border bg-appbar-search-bg px-2.5 text-body text-appbar-search-placeholder outline-hidden focus-ring-appbar transition-colors duration-150 ease-fluent hover:bg-appbar-search-hover-bg md:flex"
        >
          <Search strokeWidth={1.5} className="size-4 shrink-0" />
          <span className="flex-1 truncate text-left">Search</span>
          <kbd className="pointer-events-none inline-flex h-5 items-center rounded-sm border border-current/40 px-1.5 font-sans text-caption text-appbar-search-placeholder">
            {shortcut}
          </kbd>
        </button>
      </div>

      <div className="flex shrink-0 items-center">
        <AppBarButton
          className="md:hidden"
          onClick={onOpenPalette}
          aria-label="Search"
        >
          <Search strokeWidth={1.5} />
        </AppBarButton>
        <NotificationDropdown />
        <span className="hidden sm:inline-flex">
          <Link
            href="/settings"
            aria-label="Settings"
            title="Settings"
            className={appBarButtonClass}
          >
            <Settings strokeWidth={1.5} />
          </Link>
        </span>
        <ThemeToggle />
        <span className="hidden sm:inline-flex">
          <HelpMenu
            hasComponents={hasComponents}
            modKey={modKey}
            onOpenPalette={onOpenPalette}
          />
        </span>
        <UserMenu user={user} onSignOut={onSignOut} />
      </div>
    </header>
  );
}
