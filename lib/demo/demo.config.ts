/**
 * Demo-mode configuration (research R17). Dependency-free on purpose:
 * `auth.repository` imports `isDemoLoginEnabled` from here, and `demo.ts`
 * imports the session reader from `auth.repository`.
 */

export const DEMO_USER_ID = "u-demo";
export const DEMO_EMAIL = "demo@jagarupa.local";
export const DEMO_NAME = "Juri Demo";
export const DEMO_TENANT_ID = "t-umkm-busari";

export const DEMO_READ_ONLY_MESSAGE = "Demo mode is read-only";

/** Thrown when a demo session attempts a write outside the allowlist. */
export class DemoReadOnlyError extends Error {
  readonly status = 403;
  readonly code = "DEMO_READ_ONLY";

  constructor(message: string = DEMO_READ_ONLY_MESSAGE) {
    super(message);
    this.name = "DemoReadOnlyError";
  }
}

/**
 * Demo login is on unless explicitly disabled. Checked by the login page (hide
 * the button), the demo endpoint (403) and the session decoder (so turning the
 * flag off invalidates demo cookies already issued).
 */
export function isDemoLoginEnabled(): boolean {
  const raw = process.env.DEMO_LOGIN_ENABLED?.trim().toLowerCase();
  return raw !== "false" && raw !== "0";
}

const READ_METHODS = new Set(["GET", "HEAD", "OPTIONS"]);

export const DEMO_REFUSAL_PATH = "/api/v1/audit/demo-refusal";

/**
 * Api paths a demo session may write to. These are FastAPI paths, not BFF
 * paths. Later features extend this list explicitly (FR-009).
 */
const WRITE_ALLOWLIST: Array<{ method: string; pattern: RegExp }> = [
  { method: "POST", pattern: /^\/api\/v1\/runs$/ },
  { method: "POST", pattern: /^\/api\/v1\/runs\/[^/]+\/cancel$/ },
  { method: "POST", pattern: /^\/api\/v1\/audit\/demo-refusal$/ },
  // 003 smart asset library (research R13, FR-048). DELETE stays refused.
  { method: "POST", pattern: /^\/api\/v1\/library\/batches$/ },
  {
    method: "PUT",
    pattern: /^\/api\/v1\/library\/batches\/lb-[0-9A-Za-z]{10,40}\/files\/la-[0-9A-Za-z]{10,40}$/,
  },
  {
    method: "POST",
    pattern: /^\/api\/v1\/library\/batches\/lb-[0-9A-Za-z]{10,40}\/commit$/,
  },
  {
    method: "POST",
    pattern: /^\/api\/v1\/library\/assets\/la-[0-9A-Za-z]{10,40}\/reingest$/,
  },
  {
    method: "PATCH",
    pattern: /^\/api\/v1\/library\/assets\/la-[0-9A-Za-z]{10,40}$/,
  },
  {
    method: "PUT",
    pattern: /^\/api\/v1\/library\/assets\/la-[0-9A-Za-z]{10,40}\/consent$/,
  },
  {
    method: "POST",
    pattern:
      /^\/api\/v1\/library\/assets\/la-[0-9A-Za-z]{10,40}\/duplicate-override$/,
  },
  {
    method: "POST",
    pattern: /^\/api\/v1\/library\/assets\/la-[0-9A-Za-z]{10,40}\/safety-confirm$/,
  },
  { method: "POST", pattern: /^\/api\/v1\/library\/skus\/merge$/ },
  {
    method: "POST",
    pattern: /^\/api\/v1\/library\/skus\/sku-[0-9A-Za-z]{10,40}\/split$/,
  },
  {
    method: "PATCH",
    pattern: /^\/api\/v1\/library\/skus\/sku-[0-9A-Za-z]{10,40}$/,
  },
  // 004 auto brand kit (research R15, FR-055). Kit runs go through POST
  // /api/v1/runs above; PUT /api/v1/brand/regulated stays refused.
  { method: "POST", pattern: /^\/api\/v1\/brand\/kit\/draft$/ },
  { method: "PATCH", pattern: /^\/api\/v1\/brand\/kit\/draft$/ },
  { method: "DELETE", pattern: /^\/api\/v1\/brand\/kit\/draft$/ },
  { method: "POST", pattern: /^\/api\/v1\/brand\/kit\/draft\/confirm$/ },
  {
    method: "POST",
    pattern: /^\/api\/v1\/brand\/kit\/versions\/[1-9][0-9]{0,5}\/rollback$/,
  },
  // 005 image engines (read-like estimate). Probe runs go through POST
  // /api/v1/runs above; PATCH /api/v1/tenant/settings stays refused.
  { method: "POST", pattern: /^\/api\/v1\/image-engines\/estimate$/ },
  // 006 campaign engine (FR-072). Campaign and replay runs start and cancel
  // through the run paths above; estimate and pre-check are read-like. Pins
  // (POST/DELETE /api/v1/campaigns/replays) and chips stay refused.
  { method: "POST", pattern: /^\/api\/v1\/campaigns\/estimate$/ },
  { method: "POST", pattern: /^\/api\/v1\/campaigns\/precheck$/ },
  { method: "POST", pattern: /^\/api\/v1\/runs\/r-[0-9A-Za-z]{10,40}\/pick$/ },
  // 011 campaign library (research R18, FR-040). "Mirip ini" is a
  // read-equivalent POST; the api mirror lives in
  // services/api/app/tenancy/context.py.
  { method: "POST", pattern: /^\/api\/v1\/campaign-library\/similar$/ },
  // 010 approval (FR-053): seller decisions, approval-time confirmations, notification reads.
  // Retention and purge stay refused (no api path).
  {
    method: "POST",
    pattern: /^\/api\/v1\/approvals\/ap-[0-9A-Za-z]{10,40}\/(decisions|clearances)$/,
  },
  { method: "POST", pattern: /^\/api\/v1\/notifications\/read$/ },
  // 015 voice brief (FR-047). Consent withdrawal (DELETE /api/v1/voice/consent)
  // stays refused for demo sessions.
  { method: "POST", pattern: /^\/api\/v1\/voice\/consent$/ },
  { method: "POST", pattern: /^\/api\/v1\/voice-briefs$/ },
  {
    method: "POST",
    pattern: /^\/api\/v1\/voice-briefs\/vb-[0-9A-Za-z]{10,40}\/(transcript|mapping|confirmations)$/,
  },
  { method: "DELETE", pattern: /^\/api\/v1\/voice-briefs\/vb-[0-9A-Za-z]{10,40}$/ },
  // 008 "Tanya aturan" (FR-066, FR-077), mirrored in services/api/app/tenancy/context.py.
  // The standalone MAJOR confirmation (POST /runs/{id}/rules/confirmations) stays refused.
  { method: "POST", pattern: /^\/api\/v1\/playbook\/ask$/ },
  // 014 campaign planner (research R15). The api caps demo plans (DEMO_PLAN_LIMIT);
  // PUT /api/v1/planner/settings and custom moment writes stay refused.
  { method: "POST", pattern: /^\/api\/v1\/planner\/plans$/ },
  { method: "PATCH", pattern: /^\/api\/v1\/planner\/plans\/pl-[0-9A-Za-z]{10,40}$/ },
  { method: "DELETE", pattern: /^\/api\/v1\/planner\/plans\/pl-[0-9A-Za-z]{10,40}$/ },
  {
    method: "POST",
    pattern:
      /^\/api\/v1\/planner\/plans\/pl-[0-9A-Za-z]{10,40}\/(estimate|precheck|confirm|cancel)$/,
  },
  {
    method: "POST",
    pattern:
      /^\/api\/v1\/planner\/plans\/pl-[0-9A-Za-z]{10,40}\/items\/pi-[0-9A-Za-z]{10,40}\/(start-now|cancel|retry)$/,
  },
];

/** True when a demo session is permitted to issue this request. */
export function isDemoRequestAllowed(
  method: string,
  pathname: string,
): boolean {
  const normalizedMethod = method.toUpperCase();
  if (READ_METHODS.has(normalizedMethod)) return true;
  return WRITE_ALLOWLIST.some(
    (entry) =>
      entry.method === normalizedMethod && entry.pattern.test(pathname),
  );
}
