import { expect, test } from "@playwright/test";

/**
 * Auto Brand Kit happy path on `dev` (T059): the demo tenant (Bu Sari) has a
 * seeded active kit. Open the kit card, "Ubah", swap the accent color,
 * confirm with "Pakai Brand Kit ini", then see the new version and its brand
 * book link. No kit run and no image-engine call. Runs on main or manually
 * only, never in PR CI.
 */
test("edit the active brand kit: swap accent, confirm, see the new version", async ({
  page,
}) => {
  test.setTimeout(120_000);

  await page.goto("/app/brand");
  await expect(page.locator("h1").first()).toBeVisible();
  const palette = page.getByRole("region", { name: /^(warna|colors)$/i });
  await expect(palette).toBeVisible();

  const versionText = await page
    .getByText(/^(versi|version) \d+ (aktif|active)$/i)
    .first()
    .textContent();
  const before = Number(/\d+/.exec(versionText ?? "")?.[0] ?? "0");

  await page.getByRole("button", { name: /^(ubah|edit)$/i }).click();
  await expect(page).toHaveURL(/\/app\/brand\/review$/);

  const draftPalette = page.getByRole("region", { name: /^(warna|colors)$/i });
  const accentRow = draftPalette
    .getByRole("listitem")
    .filter({ hasText: /aksen|accent/i })
    .first();
  await accentRow.getByRole("button", { name: /ganti warna|change color/i }).click();

  const sheet = page.getByRole("dialog");
  await expect(sheet).toBeVisible();
  const candidate = sheet
    .getByRole("button", { name: /^(warna|color) #[0-9A-F]{6}$/i })
    .and(sheet.locator("[aria-pressed=false]"))
    .first();
  await candidate.click();
  await sheet.getByRole("button", { name: /pakai warna ini|use this color/i }).click();
  await expect(sheet).toBeHidden();
  await expect(page.getByText(/perubahan tersimpan|changes saved/i)).toBeVisible();

  await page.getByRole("button", { name: /pakai brand kit ini|use this brand kit/i }).click();
  await expect(page).toHaveURL(/\/app\/brand\?confirmed=\d+$/, { timeout: 30_000 });
  const confirmed = Number(new URL(page.url()).searchParams.get("confirmed"));
  expect(confirmed).toBeGreaterThan(before);
  await expect(
    page.getByText(new RegExp(`(versi|version) ${confirmed}`, "i")).first(),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: /unduh \(bahasa indonesia\)|download \(bahasa indonesia\)/i }),
  ).toBeVisible();

  await page.goto("/app/brand/history");
  await expect(
    page.getByText(new RegExp(`^(versi|version) ${confirmed}$`, "i")).first(),
  ).toBeVisible();
});
