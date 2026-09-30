import { expect, test } from "@playwright/test";

/**
 * Walks every seller route and fails on console errors or uncaught
 * exceptions, then runs a short self-test end to end (US1, US3).
 */
const ROUTES = [
  "/app",
  "/app/library",
  "/app/brand",
  "/app/brand/history",
  "/app/runs",
  "/app/account",
  "/app/settings",
] as const;

for (const route of ROUTES) {
  test(`${route} renders without console errors`, async ({ page }) => {
    const problems: string[] = [];
    page.on("console", (msg) => {
      if (msg.type() === "error") problems.push(`console.error: ${msg.text()}`);
    });
    page.on("pageerror", (error) => problems.push(`pageerror: ${error.message}`));

    const response = await page.goto(route, { waitUntil: "networkidle" });

    expect(response?.status(), `${route} should not error`).toBeLessThan(400);
    await expect(page.locator("h1").first()).toBeVisible();
    await expect(page.locator("html")).toHaveAttribute("lang", /^(id|en)$/);
    expect(problems, `${route} logged runtime errors`).toEqual([]);
  });
}

test("bottom navigation on a phone viewport", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/app");
  const nav = page.getByRole("navigation", {
    name: /navigasi utama|main navigation/i,
  });
  await expect(nav.getByRole("link")).toHaveCount(5);
  await nav.getByRole("link", { name: /pustaka|library/i }).click();
  await expect(page).toHaveURL(/\/app\/library$/);
  await nav.getByRole("link", { name: /merek|brand/i }).click();
  await expect(page).toHaveURL(/\/app\/brand$/);
  await nav.getByRole("link", { name: /proses|runs/i }).click();
  await expect(page).toHaveURL(/\/app\/runs$/);
});

test("short self-test run reaches a terminal state", async ({ page }) => {
  test.setTimeout(120_000);
  await page.goto("/app");
  await page
    .getByRole("button", { name: /mulai proses uji|start self-test/i })
    .click();
  await expect(page).toHaveURL(/\/app\/runs\/r-[0-9A-Za-z]+$/);
  await expect(
    page.getByText(/proses selesai|run finished/i).first(),
  ).toBeVisible({ timeout: 90_000 });
  await expect(page.getByText("#1", { exact: true })).toBeVisible();
});

test("demo cannot save settings", async ({ page }) => {
  await page.goto("/app/settings");
  await page.getByRole("button", { name: /^(simpan|save)$/i }).click();
  await expect(
    page.getByText(/mode demo cuma bisa lihat|demo mode is view only/i).last(),
  ).toBeVisible();
});
