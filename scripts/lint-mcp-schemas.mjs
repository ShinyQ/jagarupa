#!/usr/bin/env node
/**
 * MCP schema lint (FR-057): MCP tool schemas must not use `anyOf`, `oneOf` or
 * `allOf` (several model runtimes reject them). Walks `contracts/mcp/**\/*.json`
 * and the frozen library contracts `contracts/library/**\/*.json` (feature 003,
 * FR-053), the brand contracts `contracts/brand/**\/*.json` (feature 004) and
 * the image contracts `contracts/images/**\/*.json` (feature 005) and the
 * campaign contracts `contracts/campaign/**\/*.json` (feature 006) and the
 * guardian contracts `contracts/guardian/**\/*.json` (feature 007) and the
 * planner contracts `contracts/planner/**\/*.json` (feature 014) by default
 * (examples skipped), or the files and directories given as arguments. A
 * missing directory counts as zero files.
 */
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative, sep } from "node:path";
import { fileURLToPath } from "node:url";

export const FORBIDDEN_KEYWORDS = ["anyOf", "oneOf", "allOf"];
const DEFAULT_ROOTS = [
  "contracts/mcp",
  "contracts/library",
  "contracts/brand",
  "contracts/images",
  "contracts/campaign",
  "contracts/guardian",
  "contracts/planner",
];
/** Example payloads are data, not schemas; skipped when walking a default root. */
const SKIPPED_DIRS = new Set([
  "contracts/images/examples",
  "contracts/campaign/examples",
  "contracts/guardian/examples",
  "contracts/planner/examples",
]);

function pointerSegment(key) {
  return String(key).replace(/~/g, "~0").replace(/\//g, "~1");
}

/** Every forbidden keyword in a parsed JSON value, as JSON pointers. */
export function findForbidden(value, pointer = "") {
  const found = [];
  if (Array.isArray(value)) {
    value.forEach((item, index) => {
      found.push(...findForbidden(item, `${pointer}/${index}`));
    });
  } else if (value && typeof value === "object") {
    for (const [key, child] of Object.entries(value)) {
      const path = `${pointer}/${pointerSegment(key)}`;
      if (FORBIDDEN_KEYWORDS.includes(key)) found.push({ keyword: key, pointer: path });
      found.push(...findForbidden(child, path));
    }
  }
  return found;
}

/**
 * Extra rules for MCP tool files (feature 011, FR-004 to FR-006): no `not`, no type arrays or
 * nullable types, `additionalProperties: false` on every input object, no output string
 * property named `*Url`, `*Path` or `tenant*`, and no property named `approved` anywhere.
 */
export function findToolRules(tool) {
  const found = [];
  const walk = (node, pointer, section) => {
    if (Array.isArray(node)) {
      node.forEach((item, i) => walk(item, `${pointer}/${i}`, section));
      return;
    }
    if (!node || typeof node !== "object") return;
    if ("not" in node) found.push({ keyword: "not", pointer: `${pointer}/not` });
    if (Array.isArray(node.type)) found.push({ keyword: "type-array", pointer: `${pointer}/type` });
    if (node.nullable === true) found.push({ keyword: "nullable", pointer: `${pointer}/nullable` });
    if (section === "input" && node.type === "object" && node.additionalProperties !== false) {
      found.push({ keyword: "open-input-object", pointer });
    }
    if (node.properties && typeof node.properties === "object") {
      for (const [name, child] of Object.entries(node.properties)) {
        const path = `${pointer}/properties/${pointerSegment(name)}`;
        if (name === "approved") found.push({ keyword: "approved-property", pointer: path });
        if (
          section === "output" &&
          child &&
          child.type === "string" &&
          (/(Url|Path)$/.test(name) || /^tenant/i.test(name))
        ) {
          found.push({ keyword: "forbidden-output-field", pointer: path });
        }
      }
    }
    for (const [key, child] of Object.entries(node)) {
      if (key === "not") continue;
      walk(child, `${pointer}/${pointerSegment(key)}`, section);
    }
  };
  if (tool && typeof tool === "object") {
    walk(tool.inputSchema, "/inputSchema", "input");
    walk(tool.outputSchema, "/outputSchema", "output");
  }
  return found;
}

export function collectJsonFiles(root) {
  if (!existsSync(root)) return [];
  if (SKIPPED_DIRS.has(root.split(sep).join("/"))) return [];
  if (statSync(root).isFile()) return root.endsWith(".json") ? [root] : [];
  const files = [];
  for (const entry of readdirSync(root)) {
    files.push(...collectJsonFiles(join(root, entry)));
  }
  return files.sort();
}

/** Lint files; returns `{files, findings}` where each finding has file, keyword, pointer. */
export function lintPaths(roots = DEFAULT_ROOTS) {
  const files = roots.flatMap((root) => collectJsonFiles(root));
  const findings = [];
  for (const file of files) {
    let parsed;
    try {
      parsed = JSON.parse(readFileSync(file, "utf8"));
    } catch (error) {
      findings.push({ file, keyword: "invalid-json", pointer: "", message: String(error) });
      continue;
    }
    for (const hit of findForbidden(parsed)) findings.push({ file, ...hit });
    const isTool = file.split(sep).join("/").includes("contracts/mcp/") && parsed?.inputSchema;
    if (isTool) for (const hit of findToolRules(parsed)) findings.push({ file, ...hit });
  }
  return { files, findings };
}

function main(argv) {
  const roots = argv.length > 0 ? argv : DEFAULT_ROOTS;
  const { files, findings } = lintPaths(roots);
  if (findings.length > 0) {
    console.error(`MCP schema lint failed (${findings.length}):`);
    for (const f of findings) {
      const where = relative(process.cwd(), f.file) || f.file;
      console.error(`  - ${where} ${f.pointer || "/"}: ${f.keyword}${f.message ? ` ${f.message}` : ""}`);
    }
    return 1;
  }
  console.log(`MCP schema lint passed: ${files.length} file(s) checked.`);
  return 0;
}

if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) {
  process.exit(main(process.argv.slice(2)));
}
