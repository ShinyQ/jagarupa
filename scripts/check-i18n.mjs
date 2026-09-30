#!/usr/bin/env node
/**
 * i18n gate (FR-058, SC-006):
 *  - messages/id.json and messages/en.json have the same keys
 *  - every error code in the error-codes contract exists under `errors.*`
 *  - no em dash (U+2014) in any message
 */
import { existsSync, readFileSync } from "node:fs";

const EM_DASH = String.fromCharCode(0x2014);
const CODE_SOURCES = [
  "specs/001-platform-foundation/contracts/error-codes.md",
  "contracts/error-codes.md",
];

const problems = [];

function load(path) {
  return JSON.parse(readFileSync(path, "utf8"));
}

function flatten(value, prefix = "", out = new Map()) {
  if (value && typeof value === "object" && !Array.isArray(value)) {
    for (const [key, child] of Object.entries(value)) {
      flatten(child, prefix ? `${prefix}.${key}` : key, out);
    }
  } else {
    out.set(prefix, value);
  }
  return out;
}

const locales = { id: load("messages/id.json"), en: load("messages/en.json") };
const flat = Object.fromEntries(
  Object.entries(locales).map(([name, tree]) => [name, flatten(tree)]),
);

for (const [a, b] of [
  ["id", "en"],
  ["en", "id"],
]) {
  for (const key of flat[a].keys()) {
    if (!flat[b].has(key)) problems.push(`${key} is in ${a}.json but missing in ${b}.json`);
  }
}

for (const [name, map] of Object.entries(flat)) {
  for (const [key, value] of map) {
    if (typeof value !== "string") {
      problems.push(`${name}.json ${key} is not a string`);
    } else if (value.includes(EM_DASH)) {
      problems.push(`${name}.json ${key} contains an em dash (U+2014)`);
    } else if (value.trim() === "") {
      problems.push(`${name}.json ${key} is empty`);
    }
  }
}

const codes = new Set();
for (const source of CODE_SOURCES) {
  if (!existsSync(source)) continue;
  for (const line of readFileSync(source, "utf8").split("\n")) {
    const match = /^\|\s*`([A-Z][A-Z0-9_]+)`\s*\|/.exec(line);
    if (match) codes.add(match[1]);
  }
}
if (codes.size === 0) {
  problems.push(`no error codes found in ${CODE_SOURCES.join(" or ")}`);
}
for (const code of codes) {
  for (const [name, map] of Object.entries(flat)) {
    if (!map.has(`errors.${code}`)) problems.push(`${name}.json is missing errors.${code}`);
  }
}

if (problems.length > 0) {
  console.error(`i18n check failed (${problems.length}):`);
  for (const p of problems) console.error(`  - ${p}`);
  process.exit(1);
}
console.log(
  `i18n check passed: ${flat.id.size} keys per locale, ${codes.size} error codes covered.`,
);
