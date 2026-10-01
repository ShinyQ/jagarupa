// Generate lib/telemetry/attributes.ts from the telemetry registry (016 T010, FR-035).
//
//   bun scripts/gen-telemetry-attributes.ts          # write
//   bun scripts/gen-telemetry-attributes.ts --check  # exit 1 on drift (CI)
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";

type Attribute = { name: string; type: string; sensitivity: string };
type RegistryFile = {
  version: string;
  attributes: Attribute[];
  deprecated: { alias: string; canonical: string }[];
  forbidden: { names: string[]; fragments: string[] };
};

// Bun parses YAML natively; the web tier has no direct YAML dependency.
declare const Bun: { YAML: { parse(text: string): unknown } };

const ROOT = join(import.meta.dirname, "..");
const REGISTRY = join(ROOT, "contracts/telemetry/telemetry-attributes.v1.yaml");
const TARGET = join(ROOT, "lib/telemetry/attributes.ts");

function constantName(name: string): string {
  return name.replace(/[^A-Za-z0-9]+/g, "_").toUpperCase();
}

export function render(registry: RegistryFile): string {
  const q = (value: string) => JSON.stringify(value);
  const lines = [
    "// Generated from contracts/telemetry/telemetry-attributes.v1.yaml by",
    "// scripts/gen-telemetry-attributes.ts. Do not edit by hand.",
    "",
    `export const REGISTRY_VERSION = ${q(registry.version)};`,
    "",
    "export const ATTR = {",
    ...registry.attributes.map(
      (a) => `  ${constantName(a.name)}: ${q(a.name)},`,
    ),
    "} as const;",
    "",
    "export type AttributeName = (typeof ATTR)[keyof typeof ATTR];",
    "",
    'export type AttributeType = "string" | "int" | "double" | "bool" | "string[]";',
    "",
    "export const ATTRIBUTE_TYPES: Record<AttributeName, AttributeType> = {",
    ...registry.attributes.map((a) => `  ${q(a.name)}: ${q(a.type)},`),
    "};",
    "",
    "export const DEPRECATED_ALIASES: Record<string, AttributeName> = {",
    ...registry.deprecated.map((d) => `  ${q(d.alias)}: ${q(d.canonical)},`),
    "};",
    "",
    "export const FORBIDDEN_NAMES: readonly string[] = [",
    ...registry.forbidden.names.map((n) => `  ${q(n)},`),
    "];",
    "",
  ];
  return lines.join("\n");
}

function main(): number {
  const check = process.argv.includes("--check");
  const registry = Bun.YAML.parse(
    readFileSync(REGISTRY, "utf-8"),
  ) as RegistryFile;
  const content = render(registry);
  const current = existsSync(TARGET) ? readFileSync(TARGET, "utf-8") : null;
  if (current === content) return 0;
  if (check) {
    console.error(
      "lib/telemetry/attributes.ts drifts from the registry; run bun scripts/gen-telemetry-attributes.ts",
    );
    return 1;
  }
  writeFileSync(TARGET, content, "utf-8");
  console.log("wrote lib/telemetry/attributes.ts");
  return 0;
}

process.exit(main());
