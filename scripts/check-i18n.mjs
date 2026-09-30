#!/usr/bin/env node
/**
 * i18n gate (FR-058, SC-006):
 *  - messages/id.json and messages/en.json have the same keys
 *  - every error code in the error-codes contracts exists under `errors.*`
 *  - every library category and retake tip id in services/api/config/library.yaml
 *    has `library.category.<id>` and `library.tip.<ID>.{title,body}` (feature 003)
 *  - every category, channel, style preset, register, logo tip and warning code in
 *    services/api/config/brand/*.yaml has its `brand.*` or `brandkit.*` key, and
 *    every kit progress step has `brandkit.progress.<step>` (feature 004)
 *  - every engine and probe scene `labelKey` in services/api/config/image_engines.yaml
 *    and image_probe_scenes.yaml exists, plus `images.speed.<speed>` and
 *    `images.badge.<badge>` for every speed and capability badge (feature 005)
 *  - every 006 error code has `errors.<CODE>`, every reason chip in
 *    services/api/config/reason_chips.yaml has `chips.<id>`, every agent and status of the
 *    `agentStep` event payload has `timeline.agent.<agent>.<status>`, every campaign progress
 *    step has its `timeline.progress.*` key and every `labelKey` in
 *    services/api/config/brief_catalog.yaml exists (feature 006)
 *  - every 007 error code has `errors.<CODE>` and every Guardian-owned rule id in
 *    services/api/config/guardian_messages.yaml and slop_detector.yaml has
 *    `guardian.rules.<ruleId>.seller`, plus the `REG-SAFE-01` review and block variants (feature 007)
 *  - every 013 error code (specs/013-brand-health-dashboard/contracts/error-codes.md) has `errors.<CODE>`
 *  - no em dash (U+2014) in any message
 */
import { existsSync, readFileSync } from "node:fs";

const EM_DASH = String.fromCharCode(0x2014);
const CODE_SOURCES = [
  "specs/001-platform-foundation/contracts/error-codes.md",
  "specs/003-smart-asset-library/contracts/error-codes.md",
  "specs/004-auto-brand-kit/contracts/error-codes.md",
  "specs/005-image-engine-providers/contracts/error-codes.md",
  "specs/006-campaign-engine/contracts/error-codes.md",
  "specs/011-campaign-library-mcp/contracts/error-codes.md",
  "specs/009-composer-and-channel-export/contracts/error-codes.md",
  "specs/007-guardian-and-slop-detector/contracts/error-codes.md",
  "specs/008-rules-packs-compliance/contracts/error-codes.md",
  "specs/014-campaign-planner/contracts/error-codes.md",
  "specs/010-approval-and-audit/contracts/error-codes.md",
  "specs/016-eval-and-observability/contracts/error-codes.md",
  "specs/013-brand-health-dashboard/contracts/error-codes.md",
  "contracts/error-codes.md",
];
const LIBRARY_CONFIG = "services/api/config/library.yaml";
const BRAND_CONFIG_DIR = "services/api/config/brand";
const IMAGE_ENGINES_CONFIG = "services/api/config/image_engines.yaml";
const IMAGE_SCENES_CONFIG = "services/api/config/image_probe_scenes.yaml";
const IMAGE_SPEEDS = ["fast", "standard", "slow"];
const EVENT_SCHEMA = "contracts/events/run-event.v1.schema.json";
const CAMPAIGN_PATCH = "specs/006-campaign-engine/contracts/run-event.campaign.patch.json";
const REASON_CHIPS_CONFIG = "services/api/config/reason_chips.yaml";
const BRIEF_CATALOG_CONFIG = "services/api/config/brief_catalog.yaml";
const GUARDIAN_MESSAGES_CONFIG = "services/api/config/guardian_messages.yaml";
const SLOP_DETECTOR_CONFIG = "services/api/config/slop_detector.yaml";
const GUARDIAN_ERROR_CODES = [
  "GUARDIAN_REPORT_UNAVAILABLE",
  "GUARDIAN_EVIDENCE_NOT_FOUND",
  "GUARDIAN_CONFIG_INVALID",
];
const RULE_ID = "[A-Z][A-Z0-9]{1,9}(?:-[A-Z0-9]{1,10}){1,3}";
/** Used only when reason_chips.yaml is absent (research R14 seed). */
const DEFAULT_CHIPS = [
  "ini_bagus",
  "terlalu_ai",
  "warna_norak",
  "produknya_beda",
  "kurang_lokal",
  "terlalu_ramai",
  "teks_tidak_natural",
];
const BRANDKIT_PROGRESS_STEPS = [
  "prepare",
  "logo",
  "palette",
  "photos",
  "synthesize",
  "validate",
  "render",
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

/**
 * Tiny YAML reader for the two lists we need: the `categories:` block list and
 * the retake tip `- {id: RT-...}` entries. Not a general YAML parser.
 */
function readLibraryConfig(path) {
  const categories = [];
  const tips = [];
  let inCategories = false;
  for (const raw of readFileSync(path, "utf8").split("\n")) {
    const line = raw.replace(/\s+#.*$/, "");
    if (/^categories:\s*$/.test(line)) {
      inCategories = true;
      continue;
    }
    if (inCategories) {
      const item = /^\s+-\s+([a-z_]+)\s*$/.exec(line);
      if (item) {
        categories.push(item[1]);
        continue;
      }
      if (line.trim() !== "") inCategories = false;
    }
    const tip = /^\s+-\s*\{\s*id:\s*(RT-[A-Z0-9-]+)/.exec(line);
    if (tip) tips.push(tip[1]);
  }
  return { categories, tips };
}

let libraryCounts = "";
if (existsSync(LIBRARY_CONFIG)) {
  const { categories, tips } = readLibraryConfig(LIBRARY_CONFIG);
  if (categories.length === 0) problems.push(`no categories found in ${LIBRARY_CONFIG}`);
  if (tips.length === 0) problems.push(`no retake tip ids found in ${LIBRARY_CONFIG}`);
  const required = [
    ...categories.map((id) => `library.category.${id}`),
    ...tips.flatMap((id) => [`library.tip.${id}.title`, `library.tip.${id}.body`]),
  ];
  for (const key of required) {
    for (const [name, map] of Object.entries(flat)) {
      if (!map.has(key)) problems.push(`${name}.json is missing ${key}`);
    }
  }
  libraryCounts = `, ${categories.length} library categories, ${tips.length} retake tips`;
}

/** Lines of a top-level `key:` block (until the next top-level key). */
function yamlBlock(path, key) {
  const lines = [];
  let inside = false;
  for (const raw of readFileSync(path, "utf8").split("\n")) {
    const line = raw.replace(/\s+#.*$/, "");
    if (/^\S/.test(line) && !line.startsWith("#")) {
      inside = new RegExp(`^${key}:\\s*$`).test(line);
      continue;
    }
    if (inside) lines.push(line);
  }
  return lines;
}

/** Two-space indented mapping keys of a block (`  shopee: ...`). */
function yamlMapKeys(path, key) {
  return yamlBlock(path, key)
    .map((line) => /^ {2}([a-z0-9_]+):/.exec(line)?.[1])
    .filter(Boolean);
}

/** `- id: x` or `- {id: x, ...}` entries of a block. */
function yamlListIds(path, key) {
  return yamlBlock(path, key)
    .map((line) => /^\s*-\s*\{?\s*id:\s*["']?([A-Za-z0-9_.]+)/.exec(line)?.[1])
    .filter(Boolean);
}

/** `- scalar` entries of a block. */
function yamlListScalars(path, key) {
  return yamlBlock(path, key)
    .map((line) => /^\s*-\s*["']?([A-Za-z0-9_.]+)["']?\s*$/.exec(line)?.[1])
    .filter(Boolean);
}

let brandCounts = "";
const brandRequired = BRANDKIT_PROGRESS_STEPS.map((step) => `brandkit.progress.${step}`);
if (existsSync(BRAND_CONFIG_DIR)) {
  const sources = [
    ["category_packs.yaml", "categories", yamlMapKeys, (id) => [`brand.category.${id}`]],
    ["channel_packs_refs.yaml", "channels", yamlMapKeys, (id) => [`brand.channel.${id}`]],
    [
      "style_presets.yaml",
      "presets",
      yamlListIds,
      (id) => [`brand.preset.${id}.label`, `brand.preset.${id}.description`],
    ],
    ["registers.yaml", "registers", yamlListIds, (id) => [`brand.register.${id}.label`]],
    ["tips.yaml", "tips", yamlListIds, (id) => [id.startsWith("brandkit.tip.") ? id : `brandkit.tip.${id}`]],
    ["warnings.yaml", "warnings", yamlListScalars, (code) => [`brand.warning.${code}`]],
  ];
  const counts = [];
  for (const [file, key, read, keysFor] of sources) {
    const path = `${BRAND_CONFIG_DIR}/${file}`;
    if (!existsSync(path)) continue;
    const ids = read(path, key);
    if (ids.length === 0) problems.push(`no ${key} found in ${path}`);
    counts.push(`${ids.length} ${key}`);
    for (const id of ids) brandRequired.push(...keysFor(id));
  }
  if (counts.length > 0) brandCounts = `, brand config: ${counts.join(", ")}`;
}
for (const key of brandRequired) {
  for (const [name, map] of Object.entries(flat)) {
    if (!map.has(key)) problems.push(`${name}.json is missing ${key}`);
  }
}

/** Every `labelKey:` value and flow-list values of `field: [a, b]` lines. */
function yamlScan(path) {
  const labelKeys = [];
  const lists = new Map();
  for (const raw of readFileSync(path, "utf8").split("\n")) {
    const line = raw.replace(/\s+#.*$/, "");
    const label = /^\s*labelKey:\s*["']?([A-Za-z0-9_.]+)/.exec(line);
    if (label) labelKeys.push(label[1]);
    const list = /^\s*([A-Za-z]+):\s*\[([^\]]*)\]/.exec(line);
    if (list) {
      const values = list[2]
        .split(",")
        .map((v) => v.trim().replace(/^["']|["']$/g, ""))
        .filter(Boolean);
      lists.set(list[1], [...(lists.get(list[1]) ?? []), ...values]);
    }
  }
  return { labelKeys, lists };
}

let imageCounts = "";
const imageRequired = [
  ...IMAGE_SPEEDS.map((speed) => `images.speed.${speed}`),
  "images.badge.approximate",
];
if (existsSync(IMAGE_ENGINES_CONFIG)) {
  const { labelKeys, lists } = yamlScan(IMAGE_ENGINES_CONFIG);
  if (labelKeys.length === 0) problems.push(`no engine labelKey found in ${IMAGE_ENGINES_CONFIG}`);
  const badges = [...new Set(lists.get("capabilityBadges") ?? [])];
  imageRequired.push(...labelKeys, ...badges.map((badge) => `images.badge.${badge}`));
  imageCounts = `, ${labelKeys.length} image engines, ${badges.length} capability badges`;
}
if (existsSync(IMAGE_SCENES_CONFIG)) {
  const { labelKeys } = yamlScan(IMAGE_SCENES_CONFIG);
  if (labelKeys.length === 0) problems.push(`no scene labelKey found in ${IMAGE_SCENES_CONFIG}`);
  imageRequired.push(...labelKeys);
  imageCounts += `, ${labelKeys.length} probe scenes`;
}
for (const key of imageRequired) {
  for (const [name, map] of Object.entries(flat)) {
    if (!map.has(key)) problems.push(`${name}.json is missing ${key}`);
  }
}

let campaignCounts = "";
const campaignRequired = [];
{
  const chips = existsSync(REASON_CHIPS_CONFIG)
    ? yamlListIds(REASON_CHIPS_CONFIG, "chips")
    : DEFAULT_CHIPS;
  if (chips.length === 0) problems.push(`no chips found in ${REASON_CHIPS_CONFIG}`);
  campaignRequired.push(...chips.map((id) => `chips.${id}`));

  let agents = [];
  let statuses = [];
  if (existsSync(EVENT_SCHEMA)) {
    const step = load(EVENT_SCHEMA).$defs?.agentStep?.properties;
    agents = step?.agent?.enum ?? [];
    statuses = step?.status?.enum ?? [];
    if (agents.length === 0 || statuses.length === 0) {
      problems.push(`no agentStep agent or status enum in ${EVENT_SCHEMA}`);
    }
  }
  for (const agent of agents) {
    for (const status of statuses) campaignRequired.push(`timeline.agent.${agent}.${status}`);
  }

  if (existsSync(CAMPAIGN_PATCH)) {
    campaignRequired.push(...(load(CAMPAIGN_PATCH).progressMessageKeys ?? []));
  }

  let catalogKeys = 0;
  if (existsSync(BRIEF_CATALOG_CONFIG)) {
    const { labelKeys } = yamlScan(BRIEF_CATALOG_CONFIG);
    const inline = readFileSync(BRIEF_CATALOG_CONFIG, "utf8")
      .split("\n")
      .map((line) => /labelKey:\s*["']?([A-Za-z0-9_.]+)/.exec(line.replace(/\s+#.*$/, ""))?.[1])
      .filter(Boolean);
    const keys = [...new Set([...labelKeys, ...inline])];
    if (keys.length === 0) problems.push(`no labelKey found in ${BRIEF_CATALOG_CONFIG}`);
    catalogKeys = keys.length;
    campaignRequired.push(...keys);
  }
  campaignCounts = `, ${chips.length} reason chips, ${agents.length}x${statuses.length} agent steps, ${catalogKeys} brief catalog labels`;
}
for (const key of new Set(campaignRequired)) {
  for (const [name, map] of Object.entries(flat)) {
    if (!map.has(key)) problems.push(`${name}.json is missing ${key}`);
  }
}

let guardianCounts = "";
{
  const guardianRequired = GUARDIAN_ERROR_CODES.map((code) => `errors.${code}`);
  const ruleIds = new Set();
  if (existsSync(GUARDIAN_MESSAGES_CONFIG)) {
    const fromMessages = yamlBlock(GUARDIAN_MESSAGES_CONFIG, "rules")
      .map((line) => new RegExp(`^ {2}["']?(${RULE_ID})["']?:`).exec(line)?.[1])
      .filter(Boolean);
    if (fromMessages.length === 0) problems.push(`no rule ids found in ${GUARDIAN_MESSAGES_CONFIG}`);
    for (const id of fromMessages) ruleIds.add(id);
  }
  if (existsSync(SLOP_DETECTOR_CONFIG)) {
    for (const raw of readFileSync(SLOP_DETECTOR_CONFIG, "utf8").split("\n")) {
      const id = new RegExp(`^\\s*-\\s*\\{?\\s*id:\\s*["']?(${RULE_ID})["']?[,}\\s]`).exec(raw)?.[1];
      if (id) ruleIds.add(id);
    }
  }
  guardianRequired.push(...[...ruleIds].map((id) => `guardian.rules.${id}.seller`));
  if (ruleIds.has("REG-SAFE-01")) {
    guardianRequired.push("guardian.rules.REG-SAFE-01.review", "guardian.rules.REG-SAFE-01.block");
  }
  for (const key of guardianRequired) {
    for (const [name, map] of Object.entries(flat)) {
      if (!map.has(key)) problems.push(`${name}.json is missing ${key}`);
    }
  }
  guardianCounts = `, ${ruleIds.size} guardian rule ids`;
}

if (problems.length > 0) {
  console.error(`i18n check failed (${problems.length}):`);
  for (const p of problems) console.error(`  - ${p}`);
  process.exit(1);
}
console.log(
  `i18n check passed: ${flat.id.size} keys per locale, ${codes.size} error codes covered${libraryCounts}${brandCounts}${imageCounts}${campaignCounts}${guardianCounts}.`,
);
