#!/usr/bin/env node
/**
 * Seller first-load JS budget (FR-032): after `bun run build`, sums the gzip
 * size of the JavaScript a browser downloads on first load of every `/app`
 * route and fails above 200 KB.
 *
 * First load = the root main files from `.next/build-manifest.json` plus every
 * entry chunk listed in the route's `page_client-reference-manifest.js`
 * (root layout, seller layout, boundaries and the page itself).
 */
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { join, relative, sep } from "node:path";
import vm from "node:vm";
import { gzipSync } from "node:zlib";

const NEXT_DIR = ".next";
const SELLER_APP_DIR = join(NEXT_DIR, "server", "app", "(seller)", "app");
const BUDGET_BYTES = 200 * 1024;
const MANIFEST_SUFFIX = "page_client-reference-manifest.js";

function fail(message) {
  console.error(`✖ ${message}`);
  process.exit(1);
}

if (!existsSync(join(NEXT_DIR, "build-manifest.json"))) {
  fail("No build output found. Run `bun run build` first.");
}
if (!existsSync(SELLER_APP_DIR)) {
  fail(`No seller routes found under ${SELLER_APP_DIR}.`);
}

const buildManifest = JSON.parse(
  readFileSync(join(NEXT_DIR, "build-manifest.json"), "utf8"),
);
const rootMainFiles = buildManifest.rootMainFiles ?? [];

function findManifests(dir) {
  const out = [];
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    const full = join(dir, entry.name);
    if (entry.isDirectory()) out.push(...findManifests(full));
    else if (entry.name === MANIFEST_SUFFIX) out.push(full);
  }
  return out;
}

function loadClientManifest(file) {
  const sandbox = { globalThis: {} };
  sandbox.globalThis = sandbox;
  vm.runInNewContext(readFileSync(file, "utf8"), sandbox);
  const manifests = sandbox.__RSC_MANIFEST ?? {};
  const [first] = Object.values(manifests);
  if (!first) fail(`Could not read ${file}`);
  return first;
}

function routeFor(file) {
  const rel = relative(join(NEXT_DIR, "server", "app"), file)
    .split(sep)
    .slice(0, -1)
    .filter((segment) => !(segment.startsWith("(") && segment.endsWith(")")));
  return `/${rel.join("/")}`;
}

const sizeCache = new Map();
function gzipSize(chunk) {
  const path = join(NEXT_DIR, chunk.replace(/^\/?_next\//, ""));
  if (!sizeCache.has(path)) {
    if (!existsSync(path)) fail(`Missing chunk ${path}`);
    sizeCache.set(path, gzipSync(readFileSync(path), { level: 9 }).length);
  }
  return sizeCache.get(path);
}

const results = [];
for (const file of findManifests(SELLER_APP_DIR)) {
  const manifest = loadClientManifest(file);
  const chunks = new Set(rootMainFiles);
  for (const files of Object.values(manifest.entryJSFiles ?? {})) {
    for (const chunk of files) if (chunk.endsWith(".js")) chunks.add(chunk);
  }
  const bytes = [...chunks].reduce((sum, chunk) => sum + gzipSize(chunk), 0);
  results.push({ route: routeFor(file), bytes, chunks: chunks.size });
}

results.sort((a, b) => a.route.localeCompare(b.route));
const kb = (n) => `${(n / 1024).toFixed(1)} KB`;
console.log(`Seller first-load JS (gzip), budget ${kb(BUDGET_BYTES)}:`);
for (const r of results) {
  const flag = r.bytes > BUDGET_BYTES ? "OVER" : "ok";
  console.log(`  ${flag.padEnd(4)} ${r.route.padEnd(24)} ${kb(r.bytes).padStart(9)}  (${r.chunks} chunks)`);
}

const over = results.filter((r) => r.bytes > BUDGET_BYTES);
if (over.length > 0) {
  fail(`${over.length} seller route(s) exceed the ${kb(BUDGET_BYTES)} first-load budget.`);
}
console.log("✓ All seller routes within budget.");
