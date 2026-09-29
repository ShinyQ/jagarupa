import { expect, test } from "@playwright/test";

import { CHAT_STREAM_BODY, CHAT_STREAM_HEADERS } from "./fixtures/chat-stream";

/**
 * Drives a full chat turn against a stubbed SSE stream.
 *
 * This is the canary for the assistant-ui upgrade. `useDataStreamRuntime` will
 * typecheck perfectly and render an empty bubble if the wire protocol or the
 * message-repository shape shifts, so the only way to know it still works is
 * to push bytes through it and look at the DOM.
 */
test.beforeEach(async ({ page }) => {
  await page.route("**/api/v1/chat", async (route) => {
    if (route.request().method() !== "POST") return route.continue();
    await route.fulfill({
      status: 200,
      headers: CHAT_STREAM_HEADERS,
      body: CHAT_STREAM_BODY,
    });
  });
});

test("streams an assistant reply and renders rich content", async ({
  page,
}) => {
  await page.goto("/chat");

  const composer = page.locator("textarea").first();
  await expect(composer).toBeVisible();
  await composer.fill("Show me a code block");
  await composer.press("Enter");

  // The user's own message should appear immediately.
  await expect(page.getByText("Show me a code block").first()).toBeVisible();

  // Assistant text arrives via the stubbed stream.
  await expect(page.getByText(/Here is a code block/).first()).toBeVisible();

  // shiki: fenced code renders as a highlighted <pre>.
  await expect(page.locator("pre").first()).toBeVisible();

  // katex: inline math renders into a .katex node rather than raw LaTeX.
  await expect(page.locator(".katex").first()).toBeVisible();
});
