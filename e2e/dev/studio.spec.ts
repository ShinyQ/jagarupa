import id from "../../messages/id.json";
import { expect, test } from "../fixtures/quota-guard";

/**
 * Studio happy path on `dev` (006 T077): demo sign-in, fill a structured
 * brief, start exactly one campaign run, pick a candidate and see the result.
 * Merge-only and quota-safe: it spends one image run, so it never retries and
 * the quota guard counts `campaign` admissions when E2E_IMAGE_RUN_KINDS lists
 * it (for example `E2E_IMAGE_RUN_KINDS=campaign E2E_MAX_IMAGE_RUNS=1`). It is
 * skipped unless E2E_STUDIO=1 so the default suites never spend image quota.
 */
test.describe.configure({ retries: 0, mode: "serial" });
test.use({ storageState: { cookies: [], origins: [] }, locale: "id-ID" });

const GENERATIVE_CHANNEL = id.studio.channels.shopee_gallery;
const RUN_TIMEOUT_MS = 9 * 60_000;

test("demo seller creates a promo, picks a candidate and sees the result", async ({
  page,
  quotaGuard,
}) => {
  test.skip(process.env.E2E_STUDIO !== "1", "Set E2E_STUDIO=1 to spend one campaign run on dev.");
  test.setTimeout(12 * 60_000);

  await page.goto("/login");
  await page.getByRole("button", { name: id.auth.login.demo }).click();
  await expect(page).toHaveURL(/\/app\/?$/);

  await page.goto("/app/studio");
  await expect(page.getByRole("heading", { level: 1, name: id.studio.title })).toBeVisible();
  await expect(page.getByText(id.studio.noPromptNote)).toBeVisible();

  // Product: the first ready product is preselected. Goal and channel.
  await page.getByRole("radiogroup", { name: id.studio.goal.label }).getByText(id.studio.goals.promo, { exact: true }).click();
  await page.getByText(GENERATIVE_CHANNEL, { exact: true }).click();

  // Start stays disabled until the estimate arrives (FR-006).
  const start = page.getByRole("button", { name: id.studio.start, exact: true });
  await expect(start).toBeEnabled({ timeout: 30_000 });
  await start.click();

  await expect(page).toHaveURL(/\/app\/studio\/runs\/r-[0-9A-Za-z]+$/, { timeout: 30_000 });
  expect(quotaGuard.imageRuns()).toBeLessThanOrEqual(quotaGuard.maxImageRuns);

  const sheet = page.getByRole("region", { name: id.contactSheet.sheetLabel });
  const result = page.getByRole("region", { name: id.result.title });
  await expect(sheet.or(result).first()).toBeVisible({ timeout: RUN_TIMEOUT_MS });

  // With N > 1 the run waits for a pick; with N = 1 it goes straight on (FR-039).
  if (await sheet.isVisible()) {
    const pickButton = page.getByRole("button", { name: id.contactSheet.pick, exact: true });
    if (!(await result.isVisible())) {
      await sheet.getByRole("button", { name: /^Lihat pilihan 1$/ }).click();
      await pickButton.click();
      await expect(pickButton).toBeHidden({ timeout: 30_000 });
    }
  }

  await expect(result).toBeVisible({ timeout: RUN_TIMEOUT_MS });
  await expect(
    result.getByText(
      new RegExp(`^(${id.result.outcome.passed}|${id.result.outcome.needs_review}|${id.result.outcome.partial})$`),
    ),
  ).toBeVisible();
  await expect(result.getByRole("link", { name: id.result.restore })).toBeVisible();
});
