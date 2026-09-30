import { expect, test as setup } from "@playwright/test";

const AUTH_FILE = "e2e/.auth/user.json";

/**
 * Demo sign-in against the `dev` environment (feature 002 provides the api
 * and seeds `t-umkm-busari`). The demo button posts a form; the route answers
 * 303 to the seller home.
 */
setup("authenticate as demo", async ({ page }) => {
  await page.goto("/login");
  await page
    .getByRole("button", { name: /masuk sebagai demo|sign in as demo/i })
    .click();
  await expect(page).toHaveURL(/\/app$/);
  await expect(page.locator("h1").first()).toBeVisible();
  await page.context().storageState({ path: AUTH_FILE });
});
