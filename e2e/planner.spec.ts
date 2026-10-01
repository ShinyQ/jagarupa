import id from "../messages/id.json";
import { expect, test } from "./fixtures/quota-guard";

/**
 * Campaign planner happy path on `dev` (014 T072): demo sign-in, calendar,
 * a 1-item plan for a payday moment 2 months ahead, estimate, confirm
 * (scheduled, nothing dispatched yet) and cancel. It spends 0 image runs: the
 * item is scheduled weeks ahead and the plan is cancelled before its window.
 * Merge to `main` or manual only (`bunx playwright test e2e/planner.spec.ts`);
 * PR CI never runs Playwright, and deploy.yml only runs the `dev` project.
 */
test.describe.configure({ retries: 0, mode: "serial" });
test.use({ storageState: { cookies: [], origins: [] }, locale: "id-ID" });

// The UI defaults to English (constitution XII); this Bahasa journey pins `jr_locale=id`.
test.beforeEach(async ({ context, baseURL }) => {
  await context.addCookies([{ name: "jr_locale", value: "id", url: baseURL! }]);
});

const p = id.planner;

/** `YYYY-MM` two months after the current month in Asia/Jakarta. */
function monthsAhead(count: number): string {
  const today = new Intl.DateTimeFormat("en-CA", {
    year: "numeric",
    month: "2-digit",
    timeZone: "Asia/Jakarta",
  }).format(new Date());
  const [y, m] = today.split("-").map(Number);
  const index = y * 12 + (m - 1) + count;
  return `${Math.floor(index / 12)}-${String((index % 12) + 1).padStart(2, "0")}`;
}

test("demo seller plans one payday item, confirms and cancels it", async ({ page, quotaGuard }) => {
  test.setTimeout(3 * 60_000);

  await page.goto("/login");
  await page.getByRole("button", { name: id.auth.login.demo }).click();
  await expect(page).toHaveURL(/\/app\/?$/);

  // Calendar, month view, two months ahead: payday is plannable every month.
  const from = monthsAhead(2);
  await page.goto(`/app/planner?from=${from}&view=month`);
  await expect(page.getByRole("heading", { level: 1, name: p.title })).toBeVisible();
  await page.getByRole("button", { name: new RegExp(`^${id.moments.payday.name}`) }).first().click();
  await page.getByRole("link", { name: p.sheet.startPlan }).click();
  await expect(page).toHaveURL(/\/app\/planner\/new\?occ=payday%3A/);

  // Step 2 moments (preselected), 3 products (exactly one), 4 channels, 5 look.
  const next = page.getByRole("button", { name: p.wizard.next, exact: true });
  await expect(next).toBeEnabled();
  await next.click();
  await page.getByRole("group", { name: p.wizard.steps.products }).locator("label").first().click();
  await expect(page.getByText("1 item promo", { exact: true })).toBeVisible();
  await next.click();
  if (!(await next.isEnabled())) {
    await page.locator("main label").filter({ has: page.locator("input[type=checkbox]") }).first().click();
  }
  await next.click();
  await page.getByRole("button", { name: p.wizard.createDraft }).click();

  // Step 6 review: estimate and pre-check, then confirm with the estimate key.
  await expect(page.getByRole("heading", { name: p.estimate.title })).toBeVisible({ timeout: 30_000 });
  const confirm = page.getByRole("button", { name: p.review.confirm, exact: true });
  await expect(confirm).toBeEnabled({ timeout: 30_000 });
  for (const box of await page.getByRole("checkbox", { name: /^Saya yakin klaim ini benar/ }).all()) {
    if (!(await box.isChecked())) await box.check();
  }
  await expect(confirm).toBeEnabled({ timeout: 30_000 });
  await confirm.click();

  await expect(page).toHaveURL(/\/app\/planner\/pl-[0-9A-Za-z]+$/, { timeout: 30_000 });
  await expect(page.getByText(p.planState.active).first()).toBeVisible();
  await expect(page.getByText(p.state.scheduled).or(page.getByText(p.state.waiting_credits)).first()).toBeVisible();

  // Cancel the plan before its window: nothing was dispatched.
  await page.getByRole("button", { name: p.cancel.action }).click();
  await page.getByRole("button", { name: p.cancel.confirm }).click();
  await expect(page.getByText(p.planState.cancelled).first()).toBeVisible({ timeout: 30_000 });

  expect(quotaGuard.imageRuns()).toBe(0);
});
