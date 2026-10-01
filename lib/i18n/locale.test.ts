import assert from "node:assert/strict";
import { test } from "node:test";

import { DEFAULT_LOCALE, isLocale, LOCALES } from "./locale";

test("English is the default UI locale and Bahasa stays supported (constitution XII)", () => {
  assert.equal(DEFAULT_LOCALE, "en");
  assert.ok(LOCALES.includes("id"));
  assert.equal(isLocale("id"), true);
  assert.equal(isLocale("fr"), false);
});
