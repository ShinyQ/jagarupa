import en from "../../messages/en.json";
import { expect, test } from "../fixtures/quota-guard";

/**
 * Post-deploy happy path against `dev` (feature 002, research R17): demo
 * sign-in (English default login page), seller home for Bu Sari, and the shortest self-test run
 * (30 s, the launcher's minimum) reaching `run.succeeded` in the timeline.
 * Self-test runs use no image quota. Never retried: a retry could spend a
 * second run.
 */
test.describe.configure({ retries: 0, mode: "serial" });

// After sign-in the tenant's default shop language applies; pin English so labels are stable.
test.beforeEach(async ({ context, baseURL }) => {
  await context.addCookies([{ name: "jr_locale", value: "en", url: baseURL! }]);
});

const DEMO_TENANT_NAME = "Bu Sari";
const SELF_TEST_SECONDS = "30";

test("login page defaults to English", async ({ page, context }) => {
  // Constitution XII: English is the default UI language before any choice.
  await context.clearCookies();
  await page.goto("/login");
  await expect(page.locator("html")).toHaveAttribute("lang", "en");
  await expect(page.getByRole("button", { name: en.auth.login.demo })).toBeVisible();
});

test("demo seller signs in and a self-test run succeeds", async ({ page }) => {
  test.setTimeout(180_000);

  await page.goto("/login");
  await page.getByRole("button", { name: en.auth.login.demo }).click();
  await expect(page).toHaveURL(/\/app\/?$/);

  await expect(page.locator("html")).toHaveAttribute("lang", "en");
  // Home hub (017): the shop name is the eyebrow of the clay block, the h1 greets the user.
  await expect(page.getByRole("region", { name: /^hi,/i })).toContainText(
    DEMO_TENANT_NAME,
  );
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(/^Hi, /);

  await page
    .getByLabel(en.runs.launcher.duration)
    .selectOption(SELF_TEST_SECONDS);
  await page.getByRole("button", { name: en.runs.launcher.start }).click();
  await expect(page).toHaveURL(/\/app\/runs\/[^/?#]+$/, { timeout: 30_000 });

  // Raw events sit behind the "Show all events" disclosure under the phases.
  const timeline = page.getByRole("group", { name: en.runs.detail.timeline });
  await timeline.locator("summary").click();
  await expect(timeline.getByText(en.runs.events.succeeded)).toBeVisible({
    timeout: 150_000,
  });
  await expect(timeline.getByText(en.runs.events.failed)).toHaveCount(0);
});

test("demo seller opens the approved campaign library", async ({ page }) => {
  await page.goto("/login");
  await page.getByRole("button", { name: en.auth.login.demo }).click();
  await expect(page).toHaveURL(/\/app\/?$/);

  await page.goto("/app/campaigns");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    en.campaignLibrary.title,
  );
  await expect(
    page.getByRole("link", { name: en.campaignLibrary.tabs.campaigns, exact: true }),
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
    await page.getByRole("button", { name: en.auth.login.demo }).click();
    await expect(page).toHaveURL(/\/app\/?$/);

    const card = page.getByRole("region", { name: en.healthCard.title });
    await expect(card).toBeVisible({ timeout: 30_000 });
    await expect(card.getByText(en.healthCard.credits)).toBeVisible();

    await card.getByRole("link", { name: en.healthCard.viewDetail }).click();
    await expect(page).toHaveURL(/\/app\/health\/?$/);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(
      en.health.title,
    );
    await expect(page.getByLabel(en.health.filters.period)).toBeVisible();
    await expect(
      page.getByRole("heading", { level: 2, name: en.health.eval.title }),
    ).toBeVisible({ timeout: 30_000 });
    await expect(page.getByText(en.health.sectionError)).toHaveCount(0);

    await page.getByLabel(en.health.filters.period).selectOption("7");
    await expect(page).toHaveURL(/[?&]period=7/);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(
      en.health.title,
    );
  });
}

test.skip("Application Insights has mcp.server save_asset for the approved run", () => {});
