import { expect, test as setup } from "@playwright/test";

const AUTH_FILE = "e2e/.auth/user.json";

/**
 * The template's login takes an email only (no password) and writes a signed
 * session cookie. The route additionally requires a same-origin `Origin`
 * header, a JSON content type, and a resolvable client IP, so the request is
 * issued from a page context rather than the bare `request` fixture.
 */
setup("authenticate", async ({ page }) => {
  await page.goto("/login");

  const origin = new URL(page.url()).origin;
  const response = await page.request.post("/api/v1/auth/login", {
    headers: {
      "content-type": "application/json",
      origin,
      "x-forwarded-for": "127.0.0.1",
    },
    data: { email: "smoke@example.com" },
  });

  expect(response.status(), await response.text()).toBe(200);

  await page.goto("/home");
  await expect(page).toHaveURL(/\/home/);

  await page.context().storageState({ path: AUTH_FILE });
});
