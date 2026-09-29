#!/usr/bin/env node
/**
 * Build guard: fail if any domain service is still an un-wired mock stub.
 *
 * The template ships `lib/actions/<domain>` services with a
 * `// TODO: replace with internalJson(...)` marker until they are wired to the
 * backend. Shipping one of those to production would silently serve fake data,
 * so `prebuild` runs this and fails the build if any marker remains.
 */
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";

const ROOT = "lib/actions";
const MARKER = "TODO: replace with internalJson";
const offenders = [];

function walk(dir) {
  for (const entry of readdirSync(dir)) {
    const p = join(dir, entry);
    if (statSync(p).isDirectory()) walk(p);
    else if (p.endsWith(".ts") && readFileSync(p, "utf8").includes(MARKER)) {
      offenders.push(p);
    }
  }
}

walk(ROOT);

if (offenders.length > 0) {
  console.error(`\n✖ Un-wired mock stub(s) found (still contain "${MARKER}"):`);
  for (const f of offenders) console.error(`  - ${f}`);
  console.error("\nWire these services to the backend before building.\n");
  process.exit(1);
}

console.log("✓ No un-wired mock stubs.");
