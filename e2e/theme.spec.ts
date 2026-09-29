import { expect, test } from "@playwright/test";

/**
 * Guards the specific way the Tailwind v4 migration can fail silently.
 *
 * The theme system is shadcn-style: utilities resolve to `hsl(var(--primary))`
 * and `.dark` re-declares the raw channel triple. In v4 a plain `@theme` block
 * resolves that `var()` at build time, so the emitted utility stops reacting to
 * `.dark` -- the class flips, the tokens change, and nothing repaints. Only
 * `@theme inline` preserves the runtime indirection.
 *
 * So asserting the class toggles is not enough. This asserts the pixels move.
 */
test("theme toggle repaints, not just reclasses", async ({ page }) => {
  await page.goto("/home");

  const body = page.locator("body");
  const root = page.locator("html");

  const startedDark = await root.evaluate((el) =>
    el.classList.contains("dark"),
  );
  const before = await body.evaluate(
    (el) => getComputedStyle(el).backgroundColor,
  );

  await page
    .getByRole("button", { name: /switch to (light|dark) theme/i })
    .click();

  await expect(root).toHaveClass(startedDark ? /(?!.*dark)/ : /dark/);

  await expect
    .poll(() => body.evaluate((el) => getComputedStyle(el).backgroundColor), {
      message: "body background should change when the theme flips",
    })
    .not.toBe(before);
});

test("brand and flat surface tokens still resolve", async ({ page }) => {
  await page.goto("/home");

  // A dropped or mis-converted @theme entry shows up as a transparent
  // background or a missing border color rather than as a build error.
  //
  // Every class here must be one the app already uses in this exact form,
  // because Tailwind only emits utilities it finds while scanning source. The
  // UI is pure flat, so the overlay stroke must resolve and no box-shadow may
  // render.
  const probe = await page.evaluate(() => {
    const el = document.createElement("div");
    el.className =
      "bg-brand-500 border border-border-strong rounded-lg text-2xs";
    document.body.appendChild(el);
    const style = getComputedStyle(el);
    const result = {
      background: style.backgroundColor,
      shadow: style.boxShadow,
      border: style.borderTopColor,
      borderWidth: style.borderTopWidth,
      radius: style.borderRadius,
      fontSize: style.fontSize,
    };
    const plain = document.createElement("div");
    plain.className = "border";
    document.body.appendChild(plain);
    const plainBorder = getComputedStyle(plain).borderTopColor;
    plain.remove();
    el.remove();
    return { ...result, plainBorder };
  });

  expect(probe.background).not.toBe("rgba(0, 0, 0, 0)");
  expect(probe.shadow).toBe("none");
  expect(probe.borderWidth).toBe("1px");
  expect(probe.border).not.toBe("rgba(0, 0, 0, 0)");
  expect(probe.border).not.toBe(probe.plainBorder);
  expect(probe.radius).not.toBe("0px");
  expect(probe.fontSize).not.toBe("");
});
