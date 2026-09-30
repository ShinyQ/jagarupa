import id from "../../messages/id.json";
import { expect, test } from "../fixtures/quota-guard";

/**
 * Post-deploy happy path against `dev` (feature 002, research R17): demo
 * sign-in, Bahasa seller home for Bu Sari, and the shortest self-test run
 * (30 s, the launcher's minimum) reaching `run.succeeded` in the timeline.
 * Self-test runs use no image quota. Never retried: a retry could spend a
 * second run.
 */
test.describe.configure({ retries: 0, mode: "serial" });

const DEMO_TENANT_NAME = "Bu Sari";
const SELF_TEST_SECONDS = "30";

test("demo seller signs in and a self-test run succeeds", async ({ page }) => {
  test.setTimeout(180_000);

  await page.goto("/login");
  await page.getByRole("button", { name: id.auth.login.demo }).click();
  await expect(page).toHaveURL(/\/app\/?$/);

  await expect(page.locator("html")).toHaveAttribute("lang", "id");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    DEMO_TENANT_NAME,
  );

  await page
    .getByLabel(id.runs.launcher.duration)
    .selectOption(SELF_TEST_SECONDS);
  await page.getByRole("button", { name: id.runs.launcher.start }).click();
  await expect(page).toHaveURL(/\/app\/runs\/[^/?#]+$/, { timeout: 30_000 });

  const timeline = page.getByRole("region", { name: id.runs.detail.timeline });
  await expect(timeline.getByText(id.runs.events.succeeded)).toBeVisible({
    timeout: 150_000,
  });
  await expect(timeline.getByText(id.runs.events.failed)).toHaveCount(0);
});

test("demo seller opens the approved campaign library", async ({ page }) => {
  await page.goto("/login");
  await page.getByRole("button", { name: id.auth.login.demo }).click();
  await expect(page).toHaveURL(/\/app\/?$/);

  await page.goto("/app/campaigns");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    id.campaignLibrary.title,
  );
  await expect(
    page.getByRole("link", { name: id.campaignLibrary.tabs.campaigns, exact: true }),
  ).toHaveAttribute("aria-current", "page");
});

const HEALTH_VIEWPORTS = [
  { name: "phone", width: 360, height: 740 },
  { name: "desktop", width: 1280, height: 800 },
] as const;

for (const viewport of HEALTH_VIEWPORTS) {
  test(`demo seller sees the brand health card and dashboard (${viewport.name})`, async ({
    page,
  }) => {
    // Read-only: the card and dashboard start no runs and spend no image quota (013 T088).
    await page.setViewportSize({ width: viewport.width, height: viewport.height });
    await page.goto("/login");
    await page.getByRole("button", { name: id.auth.login.demo }).click();
    await expect(page).toHaveURL(/\/app\/?$/);

    const card = page.getByRole("region", { name: id.healthCard.title });
    await expect(card).toBeVisible({ timeout: 30_000 });
    await expect(card.getByText(id.healthCard.credits)).toBeVisible();

    await card.getByRole("link", { name: id.healthCard.viewDetail }).click();
    await expect(page).toHaveURL(/\/app\/health\/?$/);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(
      id.health.title,
    );
    await expect(page.getByLabel(id.health.filters.period)).toBeVisible();
    await expect(
      page.getByRole("heading", { level: 2, name: id.health.eval.title }),
    ).toBeVisible({ timeout: 30_000 });
    await expect(page.getByText(id.health.sectionError)).toHaveCount(0);

    await page.getByLabel(id.health.filters.period).selectOption("7");
    await expect(page).toHaveURL(/[?&]period=7/);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(
      id.health.title,
    );
  });
}

test.skip("Application Insights has mcp.server save_asset for the approved run", () => {});
