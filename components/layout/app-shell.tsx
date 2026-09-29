"use client";

import { useCallback, useEffect, useMemo, useState } from "react";

import { usePathname } from "next/navigation";

import { CommandPalette } from "@/components/layout/command-palette";
import { AppSidebar } from "@/components/layout/sidebar";
import { Topbar } from "@/components/layout/topbar";
import { useDashboard } from "@/lib/dashboard-context";
import { resolveMenuForSession } from "@/lib/nav/resolve-menu";
import {
  detectModifierKey,
  type ModifierKey,
  SIDEBAR_COLLAPSED_STORAGE_KEY,
} from "@/lib/nav/shell-meta";
import { staticMenuItems } from "@/lib/nav/static-menu";
import { cn } from "@/lib/utils";

const DESKTOP_QUERY = "(min-width: 1024px)";
const TABLET_RAIL_QUERY = "(min-width: 1024px) and (max-width: 1279px)";

function readStoredCollapsed(): boolean | null {
  try {
    const raw = localStorage.getItem(SIDEBAR_COLLAPSED_STORAGE_KEY);
    return raw === null ? null : raw === "true";
  } catch {
    return null;
  }
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { user, refresh } = useDashboard();
  const menuItems = useMemo(
    () => resolveMenuForSession(staticMenuItems, user),
    [user],
  );
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [modKey, setModKey] = useState<ModifierKey>("⌘");

  useEffect(() => {
    setModKey(detectModifierKey());
  }, []);

  // Persisted preference wins; otherwise auto-rail on tablet widths.
  useEffect(() => {
    const stored = readStoredCollapsed();
    if (stored !== null) {
      setCollapsed(stored);
      return;
    }
    const mq = window.matchMedia(TABLET_RAIL_QUERY);
    const apply = () => {
      if (readStoredCollapsed() === null) setCollapsed(mq.matches);
    };
    apply();
    mq.addEventListener("change", apply);
    return () => mq.removeEventListener("change", apply);
  }, []);

  const toggleCollapsed = useCallback(() => {
    setCollapsed((prev) => {
      const next = !prev;
      try {
        localStorage.setItem(SIDEBAR_COLLAPSED_STORAGE_KEY, String(next));
      } catch {
        /* storage unavailable (private mode) */
      }
      return next;
    });
  }, []);

  const toggleSidebar = useCallback(() => {
    if (window.matchMedia(DESKTOP_QUERY).matches) toggleCollapsed();
    else setMobileOpen((o) => !o);
  }, [toggleCollapsed]);

  useEffect(() => {
    setMobileOpen(false);
  }, [pathname]);

  useEffect(() => {
    document.body.style.overflow = mobileOpen ? "hidden" : "";
    if (!mobileOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setMobileOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => {
      document.body.style.overflow = "";
      window.removeEventListener("keydown", onKey);
    };
  }, [mobileOpen]);

  // Global shortcuts: Cmd/Ctrl+K opens the palette, Cmd/Ctrl+B toggles the sidebar.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (!(e.metaKey || e.ctrlKey) || e.altKey || e.shiftKey) return;
      const key = e.key.toLowerCase();
      if (key === "k") {
        e.preventDefault();
        setPaletteOpen((o) => !o);
      } else if (key === "b") {
        const target = e.target as HTMLElement | null;
        if (target?.isContentEditable) return;
        e.preventDefault();
        toggleSidebar();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [toggleSidebar]);

  const handleSignOut = useCallback(async () => {
    await fetch("/api/v1/auth/logout", {
      method: "POST",
      credentials: "include",
    });
    await refresh();
    window.location.href = "/login";
  }, [refresh]);

  return (
    <div className="flex h-dvh flex-col overflow-hidden bg-canvas">
      <Topbar
        items={menuItems}
        user={user}
        modKey={modKey}
        mobileNavOpen={mobileOpen}
        onToggleMobileNav={() => setMobileOpen((o) => !o)}
        onOpenPalette={() => setPaletteOpen(true)}
        onSignOut={handleSignOut}
      />

      <div className="relative flex min-h-0 flex-1">
        {/* Desktop NavDrawer (inline, collapses to a 48px rail) */}
        <aside
          aria-label="Navigation"
          className="hidden h-full shrink-0 lg:flex"
        >
          <AppSidebar
            collapsed={collapsed}
            onToggleCollapse={toggleCollapsed}
            items={menuItems}
            modKey={modKey}
          />
        </aside>

        {/* Mobile OverlayDrawer below the app bar, with scrim */}
        <div
          aria-hidden
          onClick={() => setMobileOpen(false)}
          className={cn(
            "fixed inset-x-0 top-12 bottom-0 z-30 bg-scrim transition-opacity duration-200 ease-fluent motion-reduce:transition-none lg:hidden",
            mobileOpen ? "opacity-100" : "pointer-events-none opacity-0",
          )}
        />
        <aside
          id="mobile-sidebar"
          aria-label="Navigation"
          inert={!mobileOpen}
          className={cn(
            "fixed top-12 bottom-0 left-0 z-30 transition-[translate] duration-200 motion-reduce:transition-none lg:hidden",
            mobileOpen
              ? "translate-x-0 border-r border-border-strong ease-fluent-decelerate"
              : "-translate-x-full ease-fluent-accelerate",
          )}
        >
          <AppSidebar
            collapsed={false}
            onToggleCollapse={() => setMobileOpen(false)}
            items={menuItems}
            modKey={modKey}
            isMobile
            onMobileClose={() => setMobileOpen(false)}
          />
        </aside>

        {/* Content canvas scrolls independently of the app bar and nav */}
        <main
          id="main-content"
          className="relative min-h-0 min-w-0 flex-1 scrollbar-thin overflow-y-auto overscroll-none bg-canvas"
        >
          {children}
        </main>
      </div>

      <CommandPalette
        open={paletteOpen}
        onOpenChange={setPaletteOpen}
        items={menuItems}
        userId={user?.id}
        onSignOut={handleSignOut}
        onToggleSidebar={toggleSidebar}
        modKey={modKey}
      />
    </div>
  );
}
