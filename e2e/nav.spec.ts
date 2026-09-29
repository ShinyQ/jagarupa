import { expect, test } from "@playwright/test";

/**
 * The highest-value spec in the suite: it walks every authenticated route and
 * fails on any console error or uncaught exception.
 *
 * That single assertion is what catches the failure modes `tsc` cannot see --
 * a lucide icon that no longer exports under its old name, an assistant-ui
 * primitive that throws on mount, a React hydration mismatch, or an RSC
 * boundary that breaks. All of those typecheck cleanly and blow up at runtime.
 */
const ROUTES = [
  "/home",
  "/chat",
  "/agents",
  "/analytics",
  "/logs",
  "/models",
  "/playground",
  "/settings",
  "/users",
] as const;

// Backend-dependent noise: with SKIP_DATABASE=true the thread endpoints return
// 503 by design, and the app is expected to fall back to localStorage.
const EXPECTED_NOISE = [
  /Failed to load resource.*503/i,
  /the server responded with a status of 503/i,
];

for (const route of ROUTES) {
  test(`${route} renders without console errors`, async ({ page }) => {
    const problems: string[] = [];

    page.on("console", (msg) => {
      if (msg.type() !== "error") return;
      const text = msg.text();
      if (EXPECTED_NOISE.some((pattern) => pattern.test(text))) return;
      problems.push(`console.error: ${text}`);
    });
    page.on("pageerror", (error) => {
      problems.push(`pageerror: ${error.message}`);
    });

    const response = await page.goto(route, { waitUntil: "networkidle" });

    expect(response?.status(), `${route} should not error`).toBeLessThan(400);
    await expect(page.locator("h1").first()).toBeVisible();
    expect(problems, `${route} logged runtime errors`).toEqual([]);
  });
}
