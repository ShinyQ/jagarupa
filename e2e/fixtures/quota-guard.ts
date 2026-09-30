import { appendFileSync, mkdirSync } from "node:fs";
import { dirname } from "node:path";

import { test as base, type Request } from "@playwright/test";

/**
 * Quota guard for specs that run against the real `dev` environment (feature
 * 002, research R17). Image runs spend real model quota, so every POST that
 * would admit a run whose kind is listed in E2E_IMAGE_RUN_KINDS (comma list,
 * default empty: nothing counts) is counted, and the request that would go
 * past E2E_MAX_IMAGE_RUNS (default 1) is aborted before it leaves the browser
 * and fails the test. Responses with status 429 add a `quota` annotation.
 *
 * Covered requests: `POST /api/v1/runs` and Server Action posts (`Next-Action`
 * header), whose bodies carry the run input as JSON.
 *
 * When E2E_QUOTA_REPORT is set, one JSON line per test is appended to that
 * file (`{"test": ..., "imageRuns": n}`) so the CD job summary can report the
 * image runs used.
 */

function parseKinds(raw: string | undefined): Set<string> {
  return new Set(
    (raw ?? "")
      .split(",")
      .map((k) => k.trim())
      .filter(Boolean),
  );
}

function parseMax(raw: string | undefined): number {
  const n = Number(raw ?? "1");
  return Number.isFinite(n) && n >= 0 ? Math.floor(n) : 1;
}

/** Collects every `kind` string found anywhere in a JSON value. */
function collectKinds(value: unknown, out: string[] = []): string[] {
  if (Array.isArray(value)) {
    for (const item of value) collectKinds(item, out);
  } else if (value && typeof value === "object") {
    for (const [key, item] of Object.entries(value)) {
      if (key === "kind" && typeof item === "string") out.push(item);
      else collectKinds(item, out);
    }
  }
  return out;
}

function requestKinds(request: Request): string[] {
  const body = request.postData();
  if (!body) return [];
  try {
    return collectKinds(JSON.parse(body));
  } catch {
    // Multipart or form bodies: fall back to a plain `"kind":"x"` scan.
    return [...body.matchAll(/"kind"\s*:\s*"([^"]+)"/g)].map((m) => m[1]);
  }
}

function isRunAdmission(request: Request): boolean {
  if (request.method() !== "POST") return false;
  const path = new URL(request.url()).pathname;
  if (/\/api\/v1\/runs\/?$/.test(path)) return true;
  return request.headers()["next-action"] !== undefined;
}

export type QuotaGuard = {
  /** Image-run admissions sent so far in this test. */
  readonly imageRuns: () => number;
  /** Configured ceiling (E2E_MAX_IMAGE_RUNS). */
  readonly maxImageRuns: number;
};

export const test = base.extend<{ quotaGuard: QuotaGuard }>({
  quotaGuard: [
    async ({ context }, use, testInfo) => {
      const kinds = parseKinds(process.env.E2E_IMAGE_RUN_KINDS);
      const maxImageRuns = parseMax(process.env.E2E_MAX_IMAGE_RUNS);
      let imageRuns = 0;
      const state = { blocked: "" };

      if (kinds.size > 0) {
        await context.route("**/*", async (route) => {
          const request = route.request();
          if (!isRunAdmission(request)) return route.fallback();
          const hit = requestKinds(request).find((k) => kinds.has(k));
          if (!hit) return route.fallback();
          if (imageRuns >= maxImageRuns) {
            state.blocked = `image run of kind "${hit}" blocked: E2E_MAX_IMAGE_RUNS=${maxImageRuns} already used`;
            return route.abort("blockedbyclient");
          }
          imageRuns += 1;
          return route.fallback();
        });
      }

      context.on("response", (response) => {
        if (response.status() === 429) {
          testInfo.annotations.push({
            type: "quota",
            description: `429 from ${response.request().method()} ${new URL(response.url()).pathname}`,
          });
        }
      });

      await use({ imageRuns: () => imageRuns, maxImageRuns });

      const report = process.env.E2E_QUOTA_REPORT;
      if (report) {
        mkdirSync(dirname(report), { recursive: true });
        appendFileSync(
          report,
          `${JSON.stringify({ test: testInfo.titlePath.join(" > "), imageRuns })}\n`,
        );
      }
      if (state.blocked) throw new Error(`Quota guard: ${state.blocked}`);
    },
    { auto: true },
  ],
});

export { expect } from "@playwright/test";
