"use client";

import { useEffect, useState } from "react";

import { Moon, Sun } from "lucide-react";

import { AppBarButton } from "@/components/layout/app-bar-button";

/**
 * Persist the theme in a cookie so the server can render the correct `.dark`
 * class in the initial HTML (no flash, no inline script). Kept in sync with
 * localStorage for any client-only readers.
 */
export function persistTheme(theme: "light" | "dark") {
  try {
    localStorage.setItem("theme", theme);
  } catch {
    /* ignore storage failures (private mode) */
  }
  // 1 year, site-wide, lax so it rides top-level navigations.
  document.cookie = `theme=${theme}; path=/; max-age=31536000; samesite=lax`;
}

/**
 * Light/dark theme toggle. Toggles the `.dark` class on <html> instantly and
 * persists the choice via {@link persistTheme}; the initial theme is resolved
 * server-side from the cookie in the root layout to avoid a flash.
 */
const subtleClass =
  "inline-flex size-9 shrink-0 items-center justify-center rounded-md text-neutral-fg2 outline-hidden focus-ring transition-colors duration-150 ease-fluent hover:bg-subtle-hover hover:text-neutral-fg1 [&_svg]:size-5";

/** `appbar` (default) is white-on-blue for the app bar; `subtle` sits on neutral surfaces. */
export function ThemeToggle({
  appearance = "appbar",
}: { appearance?: "appbar" | "subtle" } = {}) {
  const [isDark, setIsDark] = useState(false);
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
    setIsDark(document.documentElement.classList.contains("dark"));
  }, []);

  function toggle() {
    const next = !isDark;
    setIsDark(next);
    document.documentElement.classList.toggle("dark", next);
    persistTheme(next ? "dark" : "light");
  }

  const label = isDark ? "Switch to light theme" : "Switch to dark theme";
  const title = isDark ? "Light theme" : "Dark theme";
  // Render a stable icon until mounted to avoid hydration mismatch.
  const icon =
    mounted && isDark ? <Sun strokeWidth={1.5} /> : <Moon strokeWidth={1.5} />;

  if (appearance === "subtle") {
    return (
      <button
        type="button"
        onClick={toggle}
        aria-label={label}
        title={title}
        className={subtleClass}
      >
        {icon}
      </button>
    );
  }

  return (
    <AppBarButton onClick={toggle} aria-label={label} title={title}>
      {icon}
    </AppBarButton>
  );
}
