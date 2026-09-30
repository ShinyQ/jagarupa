import { expect, type Page, test } from "@playwright/test";

/**
 * Smart Asset Library happy path on `dev` (T070): demo session uploads 3
 * photos, waits for 3 `library.asset_processed` results in the live
 * timeline, opens one asset and asks for "Mirip ini". No image-engine call.
 * Runs on main or manually only, never in PR CI.
 */

/** Small JPEGs drawn in the browser; random pixels keep them unique per run. */
async function makeJpegs(page: Page, count: number) {
  const dataUrls = await page.evaluate((n) => {
    const out: string[] = [];
    for (let i = 0; i < n; i += 1) {
      const canvas = document.createElement("canvas");
      canvas.width = 640;
      canvas.height = 480;
      const ctx = canvas.getContext("2d");
      if (!ctx) throw new Error("no 2d context");
      ctx.fillStyle = `hsl(${(i * 120 + Math.random() * 60) % 360} 60% 50%)`;
      ctx.fillRect(0, 0, 640, 480);
      for (let k = 0; k < 400; k += 1) {
        ctx.fillStyle = `rgb(${Math.random() * 255},${Math.random() * 255},${Math.random() * 255})`;
        ctx.fillRect(Math.random() * 640, Math.random() * 480, 12, 12);
      }
      ctx.fillStyle = "#ffffff";
      ctx.font = "32px sans-serif";
      ctx.fillText(`e2e ${Date.now()} ${i}`, 24, 440);
      out.push(canvas.toDataURL("image/jpeg", 0.85));
    }
    return out;
  }, count);
  return dataUrls.map((url, i) => ({
    name: `e2e-library-${i + 1}.jpg`,
    mimeType: "image/jpeg",
    buffer: Buffer.from(url.split(",")[1], "base64"),
  }));
}

test("upload 3 photos, see them processed, open detail and find similar", async ({
  page,
}) => {
  test.setTimeout(240_000);

  await page.goto("/app/library");
  await expect(page.locator("h1").first()).toBeVisible();
  await page
    .getByRole("link", { name: /tambah foto|add photos/i })
    .first()
    .click();
  await expect(page).toHaveURL(/\/app\/library\/upload$/);

  const files = await makeJpegs(page, 3);
  await page.locator("input[type=file][multiple]").setInputFiles(files);
  await expect(page.getByText(/siap diunggah|ready to upload/i)).toHaveCount(3, {
    timeout: 30_000,
  });

  await page.getByRole("button", { name: /^(unggah|upload)\b/i }).click();

  const timeline = page.locator("section[aria-labelledby=ingest-timeline]");
  await expect(timeline).toBeVisible({ timeout: 60_000 });
  await expect(
    timeline.getByText(/3 (dari|of) 3 (selesai|done)/i).first(),
  ).toBeVisible({ timeout: 150_000 });

  const card = timeline.locator('a[href^="/app/library/la-"]').first();
  await expect(card).toBeVisible();
  await card.click();
  await expect(page).toHaveURL(/\/app\/library\/la-[0-9A-Za-z]+$/);
  await expect(page.locator("h1").first()).toBeVisible();

  await page
    .getByRole("button", { name: /tampilkan yang mirip|show similar photos/i })
    .click();
  const similar = page.locator("section[aria-labelledby=similar]");
  await expect(
    similar
      .getByRole("list")
      .or(similar.getByText(/belum ada foto lain yang mirip|no similar photos yet/i))
      .or(similar.getByRole("status"))
      .or(similar.getByRole("alert"))
      .first(),
  ).toBeVisible({ timeout: 15_000 });
});
