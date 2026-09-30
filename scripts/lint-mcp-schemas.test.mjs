import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { dirname, join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import { findForbidden, lintPaths } from "./lint-mcp-schemas.mjs";

const here = dirname(fileURLToPath(import.meta.url));
const fixture = join(here, "__fixtures__", "mcp-anyof.json");
const script = join(here, "lint-mcp-schemas.mjs");

test("reports anyOf and oneOf with JSON pointers", () => {
  const { files, findings } = lintPaths([fixture]);
  assert.equal(files.length, 1);
  assert.deepEqual(
    findings.map((f) => [f.keyword, f.pointer]),
    [
      ["anyOf", "/inputSchema/properties/target/anyOf"],
      ["oneOf", "/inputSchema/properties/options/items/oneOf"],
    ],
  );
});

test("accepts schemas without combinators", () => {
  assert.deepEqual(
    findForbidden({ type: "object", properties: { a: { type: "string" } } }),
    [],
  );
});

test("treats a missing directory as zero files", () => {
  const { files, findings } = lintPaths([join(here, "__missing__")]);
  assert.equal(files.length, 0);
  assert.equal(findings.length, 0);
});

test("CLI exits 1 on the negative fixture", () => {
  const run = spawnSync(process.execPath, [script, fixture], { encoding: "utf8" });
  assert.equal(run.status, 1);
  assert.match(run.stderr, /mcp-anyof\.json \/inputSchema\/properties\/target\/anyOf: anyOf/);
});
