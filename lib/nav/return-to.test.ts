import assert from "node:assert/strict";
import { test } from "node:test";

import { libraryUploadHref, safeReturnTo } from "./return-to";

test("safeReturnTo keeps Studio paths with their query", () => {
  assert.equal(
    safeReturnTo("/app/studio?step=1&fromRunId=r-1"),
    "/app/studio?step=1&fromRunId=r-1",
  );
  assert.equal(safeReturnTo(["/app/studio", "/evil"]), "/app/studio");
});

test("safeReturnTo rejects anything that could leave Studio or the origin", () => {
  for (const bad of [
    null,
    "",
    "https://evil.example/app/studio",
    "//evil.example/app/studio",
    "/\\evil.example",
    "/app/library",
    "/app/studiox",
    "app/studio",
    "/app/studio/../account",
  ]) {
    assert.equal(safeReturnTo(bad), null);
  }
});

test("libraryUploadHref builds the upload link", () => {
  assert.equal(
    libraryUploadHref("/app/studio?step=1"),
    "/app/library/upload?returnTo=%2Fapp%2Fstudio%3Fstep%3D1",
  );
  assert.equal(
    libraryUploadHref("https://evil.example"),
    "/app/library/upload",
  );
});
