import id from "../../messages/id.json";
import { expect, test } from "../fixtures/quota-guard";

/**
 * Studio happy path on `dev` (006 T077): demo sign-in, fill a structured
 * brief, start exactly one campaign run, pick a candidate and see the result,
 * including a `guardian.verdict` event and the Guardian report (007 T069).
 * Merge-only and quota-safe: it spends one image run, so it never retries and
 * the quota guard counts `campaign` admissions when E2E_IMAGE_RUN_KINDS lists
 * it (for example `E2E_IMAGE_RUN_KINDS=campaign E2E_MAX_IMAGE_RUNS=1`). It is
 * skipped unless E2E_STUDIO=1 so the default suites never spend image quota.
 */
test.describe.configure({ retries: 0, mode: "serial" });
test.use({ storageState: { cookies: [], origins: [] }, locale: "id-ID" });

// The UI defaults to English (constitution XII); this Bahasa journey pins `jr_locale=id`.
test.beforeEach(async ({ context, baseURL }) => {
  await context.addCookies([{ name: "jr_locale", value: "id", url: baseURL! }]);
});

const GENERATIVE_CHANNEL = id.studio.channels.shopee_gallery;
const RUN_TIMEOUT_MS = 9 * 60_000;
/** Run started by the first test, reused by the listing pack test (serial, one worker). */
let studioRunId: string | undefined;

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

  // 017 wizard. Step 1 Product: the first ready product is preselected.
  const next = page.getByRole("button", { name: id.studio.steps.next, exact: true });
  await next.click();
  // Step 2 Promo: goal and one channel (the preselected default channels are cleared first).
  await page.getByRole("radiogroup", { name: id.studio.goal.label }).getByText(id.studio.goals.promo, { exact: true }).click();
  const picked = page
    .getByRole("group", { name: id.studio.channels.label })
    .locator("label")
    .filter({ has: page.locator("input:checked") });
  while ((await picked.count()) > 0) await picked.first().click();
  await page.getByText(GENERATIVE_CHANNEL, { exact: true }).click();
  await next.click();
  // Step 3 Style: claims sit under "More options".
  await page.getByRole("button", { name: new RegExp(`^${id.studio.steps.moreOptions}`) }).click();

  const start = page.getByRole("button", { name: id.studio.start, exact: true });

  // 008 pre-check: a must-refuse claim shows a BLOCKER and keeps start disabled, then the
  // corrected claim clears it (no run is spent on the refused brief). The claims list always
  // renders one empty row ("Klaim 1"); "Tambah klaim" stays disabled until that row has text.
  const claim = page.getByRole("textbox", { name: id.studio.claims.item.replace("{n}", "1") });
  await claim.fill("Kue ini bikin langsing");
  // The BLOCKER group is a region named by its title; its heading also carries the finding count.
  await expect(page.getByRole("region", { name: id.rules.groups.BLOCKER, exact: true })).toBeVisible({ timeout: 30_000 });
  await expect(page.getByText(id.rules.precheck.blockerNote)).toBeVisible();
  await expect(start).toBeDisabled();
  await claim.fill("Tanpa pengawet");
  await expect(page.getByText(id.rules.precheck.blockerNote)).toBeHidden({ timeout: 30_000 });

  // "Tanpa pengawet" is a MAJOR finding (BPOM-FOOD-02): start stays disabled until the seller
  // confirms it with a reason; the confirmation is sent with the run (pending note).
  const major = page.getByRole("region", { name: id.rules.groups.MAJOR, exact: true });
  await expect(major).toBeVisible({ timeout: 30_000 });
  await expect(start).toBeDisabled();
  await major.getByRole("button", { name: id.rules.finding.confirm, exact: true }).first().click();
  const confirmSheet = page.getByRole("dialog", { name: id.rules.confirm.title });
  await confirmSheet.getByText(id.rules.confirm.reasons.claim_on_label, { exact: true }).click();
  await confirmSheet.getByRole("button", { name: id.rules.confirm.submit, exact: true }).click();
  await expect(confirmSheet).toBeHidden();
  await expect(page.getByText(id.rules.precheck.allConfirmed)).toBeVisible({ timeout: 30_000 });

  // Start stays disabled until the estimate arrives (FR-006).
  await expect(start).toBeEnabled({ timeout: 30_000 });
  await start.click();

  // The run snapshot of the resolved rules is announced on the run stream (rules.resolved).
  const rulesResolved = page.waitForResponse(
    (res) => /\/api\/v1\/runs\/r-[0-9A-Za-z]+\/events/.test(res.url()) && res.ok(),
    { timeout: 60_000 },
  );
  await expect(page).toHaveURL(/\/app\/studio\/runs\/r-[0-9A-Za-z]+$/, { timeout: 30_000 });
  expect(quotaGuard.imageRuns()).toBeLessThanOrEqual(quotaGuard.maxImageRuns);
  studioRunId = page.url().match(/r-[0-9A-Za-z]+$/)?.[0];

  const sheet = page.getByRole("region", { name: id.contactSheet.sheetLabel, exact: true });
  const result = page.getByRole("region", { name: id.result.title, exact: true });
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

  // Streams close at the end of the run; the body is read best effort.
  const stream = await rulesResolved;
  const body = await Promise.race([
    stream.text().catch(() => ""),
    new Promise<string>((resolve) => setTimeout(() => resolve(""), 10_000)),
  ]);
  if (body) expect(body).toContain("rules.resolved");

  // 007 T069: a real `guardian.verdict` event on the timeline, then the Guardian
  // report on the result with red-pen marks or the seller finding groups.
  const escape = (text: string) => text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const verdictText = new RegExp(
    `^(${Object.values(id.timeline.verdict).map(escape).join("|")})$`,
  );
  const timeline = page.getByRole("list", { name: id.timeline.title });
  await expect(timeline.getByText(verdictText).first()).toBeVisible();

  const report = result.getByRole("region", { name: id.guardian.report.title });
  await expect(report).toBeVisible();
  const marks = result.getByRole("list", { name: id.guardian.report.marksLabel });
  const groups = report.getByRole("heading", {
    level: 3,
    name: new RegExp(
      `^(${[id.guardian.groups.check, id.guardian.groups.fixed, id.guardian.groups.remade].map(escape).join("|")})`,
    ),
  });
  const clean = report.getByText(id.guardian.report.none, { exact: true });
  await expect(marks.or(groups.first()).or(clean).first()).toBeVisible({ timeout: 30_000 });
  await expect(report.getByText(id.guardian.report.error)).toHaveCount(0);
});

// 009 T066: open the listing pack, toggle the safe-zone overlay and check the approve-on-export note.
// Continues from the run above (serial mode) so it never spends another image run.
test("listing pack shows previews with the safe zone and the approve-on-export note", async ({ page }) => {
  test.skip(process.env.E2E_STUDIO !== "1", "Set E2E_STUDIO=1 to spend one campaign run on dev.");
  test.setTimeout(3 * 60_000);

  await page.goto("/login");
  await page.getByRole("button", { name: id.auth.login.demo }).click();
  await expect(page).toHaveURL(/\/app\/?$/);

  const runId = studioRunId;
  test.skip(!runId, "The studio run test did not start a run.");

  await page.goto(`/app/studio/runs/${runId}`);
  const entry = page.getByRole("link", { name: id.result.downloadPack, exact: true });
  await expect(entry).toBeVisible({ timeout: 60_000 });
  await entry.click();

  await expect(page).toHaveURL(/\/pack$/);
  await expect(page.getByRole("heading", { level: 1, name: id.listingPack.title })).toBeVisible();

  const toggle = page.getByRole("switch", { name: id.listingPack.safeZone.toggle });
  if ((await toggle.count()) > 0) {
    await toggle.check({ force: true });
    await expect(page.getByTestId("safe-zone-overlay").first()).toBeAttached({ timeout: 30_000 });
  }

  // No separate approve step (user, 2026-09-30): the export bar explains that exporting approves.
  const bar = page.getByTestId("pack-export-bar");
  const zip = bar.getByRole("button", { name: id.listingPack.export.downloadAll });
  test.skip(await zip.isDisabled(), "No eligible asset on this run.");
  await expect(bar.getByTestId("approve-on-export-note")).toHaveText(id.listingPack.export.approvesNote);
});

// 010 T078: the first ZIP download is the owner's approval (method zip); then open the audit
// viewer and export JSON. Continues from the same run (serial mode); no extra image run.
test("first ZIP download approves and the audit record exports", async ({ page }) => {
  test.skip(process.env.E2E_STUDIO !== "1", "Set E2E_STUDIO=1 to spend one campaign run on dev.");
  test.setTimeout(3 * 60_000);

  await page.goto("/login");
  await page.getByRole("button", { name: id.auth.login.demo }).click();
  await expect(page).toHaveURL(/\/app\/?$/);

  const runId = studioRunId;
  test.skip(!runId, "The studio run test did not start a run.");

  await page.goto(`/app/studio/runs/${runId}/pack`);
  const bar = page.getByTestId("pack-export-bar");
  const zip = bar.getByRole("button", { name: id.listingPack.export.downloadAll });
  test.skip(await zip.isDisabled(), "No eligible asset on this run.");
  await zip.click();
  const sheet = page.getByTestId("export-approval-sheet");
  test.skip(await sheet.isVisible().catch(() => false), "Open items need a manual confirmation on this run.");
  await expect(bar.getByText(id.listingPack.export.zipReady)).toBeVisible({ timeout: 60_000 });

  await page.goto(`/app/studio/runs/${runId}`);
  const panel = page.getByTestId("approval-panel");
  await expect(panel.getByText(id.approval.panel.exportUnlocked)).toBeVisible({ timeout: 30_000 });
  await expect(panel.getByText(id.approval.method.zip)).toBeVisible();

  await page.goto("/app/account/audit");
  await expect(page.getByRole("heading", { level: 1, name: id.audit.title })).toBeVisible();
  await page.getByRole("link").filter({ hasText: /ig_|wa_|shopee|gofood|tokopedia/ }).first().click();
  const download = page.waitForEvent("download");
  await page.getByTestId("audit-export-json").click();
  expect((await download).suggestedFilename()).toMatch(/\.json$/);
});
