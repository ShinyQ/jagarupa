import id from "../../messages/id.json";
import { expect, test } from "../fixtures/quota-guard";

/**
 * Voice brief on `dev` (015 T057): demo sign-in, send the bundled sample clip
 * through the real pipeline (upload, Speech, screening, mapping), see the
 * "bikin langsing" claim flagged and the form filled. Starts no run (0 image
 * runs). Skipped unless E2E_VOICE=1 and the sample clip is deployed.
 */
test.describe.configure({ retries: 0, mode: "serial" });
test.use({ storageState: { cookies: [], origins: [] }, locale: "id-ID" });

test("demo seller fills the brief from the sample voice clip", async ({ page }) => {
  test.skip(process.env.E2E_VOICE !== "1", "Set E2E_VOICE=1 to call Speech and the Brief agent on dev.");
  test.setTimeout(3 * 60_000);
  const clip = await page.request.get("/demo/voice-sample-id.webm");
  test.skip(!clip.ok(), "public/demo/voice-sample-id.webm is not deployed yet.");

  await page.goto("/login");
  await page.getByRole("button", { name: id.auth.login.demo }).click();
  await expect(page).toHaveURL(/\/app\/?$/);
  await page.goto("/app/studio");
  await expect(page.getByRole("heading", { name: id.voice.title })).toBeVisible();

  await page.getByRole("button", { name: id.voice.sample.play }).click();
  const consent = page.getByRole("button", { name: id.voice.consent.accept });
  if (await consent.isVisible().catch(() => false)) {
    await consent.click();
    await page.getByRole("button", { name: id.voice.sample.play }).click();
  }

  await expect(page.getByRole("button", { name: id.voice.transcript.accept })).toBeVisible({ timeout: 60_000 });
  await expect(page.locator("mark").filter({ hasText: /langsing/i })).toBeVisible();
  await page.getByRole("button", { name: id.voice.transcript.accept }).click();
  await expect(page.getByRole("button", { name: id.voice.applied.discard })).toBeVisible({ timeout: 90_000 });
  // The run is not started: the claim BLOCKER keeps Start disabled.
  await expect(page.getByRole("button", { name: id.studio.start, exact: true })).toBeDisabled();
});
