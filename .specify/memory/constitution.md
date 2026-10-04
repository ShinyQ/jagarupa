<!--
Sync Impact Report
- 2.4.0 (MINOR, user decision 2026-10-03, spec 017): the UI design system is now the JagaRupa
  design language (Terakota v2: clay and teal color blocking on white work surfaces, espresso ink,
  Bricolage Grotesque + Onest), replacing the inherited Fluent 2 / MII-blue template look. Pure
  flat and the anti-slop UI bans stay. Modified principles: VII. Anti AI-Slop by Construction,
  XII. English Default UI (design system sentence). Source of truth for tokens and patterns:
  `.agent/docs/brand-guidelines.md`, `DESIGN.md`, `PRODUCT.md`; doc 20 section 1.3 gains U5.
  Templates need no change ✅. Deferred TODOs: none.
- 2.3.0 (MINOR, user decision 2026-10-02, issue #30): principle XI gains a dev-only exception.
  `JR_AUTH_MODE=keys` is allowed only in environment `dev` while the Owner RBAC grant of issue #30
  is pending: Foundry, Vision, Content Safety, AI Search, Blob Storage and ACR may use account keys;
  Cosmos DB and Key Vault stay Entra ID. Keys never appear in code, git, logs, outputs or client
  bundles and live only as Container App secrets, Key Vault secrets or a gitignored local `.env`.
  Once #30 lands the environment MUST switch back to `identity` and local auth MUST be disabled.
  `identity` stays the default and the only mode for any other environment. Modified principle:
  XI. Security and Privacy. `docs/deployment/00-conventions.md` updated (JR_AUTH_MODE, keys-mode
  vault `kv-jr-{env}-{token5}-k`). Templates need no change ✅. Deferred TODOs: switch back to
  `identity` when #30 is resolved.
- 2.2.0 (MINOR, user decision 2026-10-02): principle XII renamed "English Default UI, Bahasa
  Supported, i18n From Day One". English is now the default interface language (signed out,
  missing-key fallback, new tenants' default shop language); Bahasa Indonesia stays fully
  supported through the toggle and the tenant setting. Generated seller copy (Copywriter captions
  and listing text) stays Bahasa-first because sellers publish to Indonesian marketplaces. Spec 001
  FR-033 and FR-036 amended with a clarification; `docs/deployment/00-conventions.md` updated.
  Templates need no change ✅. Deferred TODOs: none.
- 2.1.0 (MINOR, user decision 2026-10-01): principle II and the auth constraint now list three
  auth sources: Microsoft Entra ID, password (seeded accounts only, argon2id hashes, no
  self-service sign-up) and demo. Password login is for dev and the hackathon only and is turned
  off by `PASSWORD_LOGIN_ENABLED=false` for pilot. Spec 001 FR-005 amended, FR-005a added and a
  clarification recorded. Templates need no change ✅. Deferred TODOs: none.
- 2.0.1 (PATCH, clarification, user review 2026-09-30): principle V now states that the seller's
  explicit download, ZIP or share action is the approval (audited, sealing the audit record);
  no separate approve step; nothing auto-publishes. Specs 009 and 010 aligned; spec 015 dropped.
- Version change: 1.0.0 -> 2.0.0 (MAJOR: banking / enterprise tier hard-removed by user decision
  2026-09-30; tier concept removed; principles redefined)
- Modified principles:
  II. Tenancy From the Token (auth sources: Entra ID + demo only; no enterprise containers)
  III. Rules as Data, Code Before Models (no tier level; no OJK/LPS packs)
  V. Brand Guardian Order (single policy: loop cap 2, borderline escalation only; seller approval)
  VI. Exact Text Is Typeset (no OJK footer / bank logos)
  IX. Model and Cost Ceilings (UMKM-only quality and cost targets; Foundry IQ playbook only)
  X. Observability (no tier attribute; golden set 20 UMKM briefs)
  XI. Security and Privacy (single demo tenant)
  XII. Bahasa First (seller surfaces only)
- Added sections: Product Scope (UMKM only)
- Removed sections: none
- Templates: plan/spec/tasks templates need no change ✅; specs 001 to 011 and 013 descoped in the
  same PR; spec 012-enterprise-brand-book deleted ✅
- Deferred TODOs: none
-->

# JagaRupa Constitution

JagaRupa is an agentic, on-brand campaign image studio on Microsoft Foundry for Indonesian UMKM
sellers only. Banking / enterprise features were hard-removed on 2026-09-30 and there is no tier
concept. Where research docs mention banks, OJK or an enterprise tier, this constitution wins.
Sources of truth:
`docs/research/99-synthesis.md` (product and design decisions), `docs/architecture/overall-flow.md`
(flows), `docs/deployment/00-conventions.md` (names, regions, models, env vars).

## Core Principles

### I. BFF Boundary and Thin Proxies

- The browser MUST NOT call FastAPI, Foundry, Search, Cosmos or Blob directly. Every call goes
  through a Next.js Server Action (default for page data and mutations) or a BFF Route Handler under
  `app/api/v1/*` (only when a URL is required: SSE, OAuth callbacks, `fetch()` adapters).
- BFF routes MUST stay transport-only via the shared `proxyToBackend()` / `internalFetch` helpers;
  business logic lives in `lib/actions/<domain>/` and `services/api/app/*` vertical slices.
- The `api` Container App ingress MUST be internal. Run progress MUST stream through
  `app/api/v1/runs/[id]/events` as resumable SSE (`Last-Event-ID`, events persisted in Cosmos),
  closing the stream at about 200 s to stay under the 240 s ingress cap. Long work MUST run as a
  background job that returns `202 {runId}`.
- Backend credentials MUST never reach client code.

Rationale: one enforcement point for auth, demo policy and tenancy; survives the ingress cap.

### II. Tenancy From the Token

- `tenantId` MUST be derived only from the verified session token (Microsoft Entra ID, password
  login for seeded accounts, or demo login). Password login is dev and hackathon only: no
  self-service sign-up, argon2id hashes only, and it is turned off by flag for pilot. It MUST NOT be accepted from request bodies, query strings, headers set by the
  browser, tool arguments or MCP arguments.
- Every data access MUST be tenant-scoped server-side: Cosmos partition keys start with
  `/tenantId`, Blob paths are prefixed per tenant, Search
  queries inject a `tenant_id` filter, SAS tokens are per blob and short-lived.
- Every feature touching tenant data MUST ship a cross-tenant negative test (tenant A cannot read,
  list, find-similar or export tenant B data).
- Quota fairness is per tenant: credits reserved at admission and settled at the end, plus a
  weighted fair queue in front of image quota.

Rationale: many sellers on one engine without leaks or quota starvation.

### III. Rules as Data, Code Before Models

- Compliance and brand rules (BPOM, BPJPH halal, UU PK, EPI, PDP, marketplace, AI
  disclosure, brand rubric, Slop Detector, channel packs) MUST be versioned YAML "packs" resolved
  global > category > tenant > brand, each rule with a stable id (e.g. `BPOM-FOOD-01`,
  `HAL-01`, `CH-xxx`), severity and fix hint. Changing rule wording MUST NOT require a code change.
- Unverified rules MUST carry `verified: false` and output MUST say "advice, not legal clearance".
- BLOCKER findings MUST NOT be overridable. MAJOR findings require a recorded confirmation.
- Per-brand differences (rubric weights, packs, presets) MUST be data resolved into one
  `{profile, rubric, rules_packs}` object; there is no tier field anywhere.

Rationale: auditable, changeable without deploys, explainable findings.

### IV. Real Product Fidelity (Composite-Back)

- Product pixels in any output MUST come from the seller's original photo: segment with
  rembg/BiRefNet, let the image engine paint only the scene, paste the original product back
  (feathered edge, keep model shadow, color match), then verify (pHash, SSIM, delta E, OCR,
  embedding, vision; rules PROD-01/02, SLP-C09).
- Workflows MUST NOT rely on `input_fidelity`, prompt masks or model transparency for product
  cutouts.
- Food delivery channels (ShopeeFood, GoFood, GrabFood) MUST never use generated imagery: crop and
  light correction of the real photo only. Marketplace main images are cutout on white, no overlays.

Rationale: "yours and safe"; invented products are the core failure of generic tools.

### V. Brand Guardian Order: Code, Then Text, Then Vision

- Every candidate MUST be checked cheapest first: deterministic code checks (palette CIEDE2000,
  OCR, fidelity, channel specs) > text checks (claims, banned phrases, required disclaimers) >
  vision first pass (`chat` = `gpt-6-luna`, `xhigh`) > final verdict (`vision-judge` =
  `gpt-6-sol`, `high`) only when borderline (margin 8 points).
- Guardian output MUST follow the brand book section 12 rubric shape (UMKM template, pass 75) on a 0 to 100 scale, cite rule ids
  with evidence, and give fix hints. The Slop Detector is a separate gate (pass 75).
- Two stages: in-loop Guardian on the base image, final gate on the composed asset. The loop cap is
  2; `fix: post` findings MUST NOT consume a loop. When loops run out,
  return the best candidate with violations flagged, never a silent pass.
- Content Safety: severity 0 passes, 2 flags `needs_review`, 4 or above is a BLOCKER. Engines
  without a built-in filter (FLUX) MUST pass Content Safety image analysis on every output before
  storage or display.
- The seller's own explicit download, ZIP or share action on a campaign result is her approval:
  it is recorded and audited like an approval (who, method, time, asset set) and seals the audit
  record. Blocked assets cannot be exported; nothing auto-publishes.

Rationale: reliable, explainable, cost-bounded verdicts.

### VI. Exact Text Is Typeset, Never Generated

- Legal text and disclaimers, prices, registration
  numbers, logos and the halal mark MUST be rendered by the Composer in code, never drawn by an
  image model. Base images MUST be text-free (hard gate).
- The halal mark MUST appear only when a valid certificate is on file for that product.
- The logo MUST never be sent to an image model as a reference.

### VII. Anti AI-Slop by Construction

- Generation MUST start from the seller's library (library-first), a validated shot spec (no free
  prompt box for UMKM), and brand style presets; grain, LUT, vignette and sharpening are applied
  in post.
- Copy MUST avoid the banned phrase lists (EN and ID); Bahasa copy is written natively, not
  translated.
- UI MUST follow the anti-slop UI rules (doc 20) and the JagaRupa design language
  (`.agent/docs/brand-guidelines.md`): pure flat (no shadows, blur, gradients, glows), color
  blocking on white work surfaces (never scattered accents on a cream ground), no purple
  gradients, no sparkle icons, no emoji-as-icons.

### VIII. Channel Packs Are the Output Contract

- Export sizes, ratios, file-size limits, overlay permissions, safe zones and prohibited content
  MUST come from versioned `channel_packs` YAML (doc 09); the Composer and `validate_channel_spec`
  enforce them and the Guardian runs CH-xxx checks.
- Export strips GPS and camera EXIF but MUST keep AI provenance (C2PA, IPTC `DigitalSourceType`).

### IX. Model and Cost Ceilings

- Text and vision models are GPT-6 only: `chat` = `gpt-6-luna` at `xhigh`; `vision-judge` and
  `chat-fallback` = `gpt-6-sol` at `high`. `gpt-6-astra` and `max` effort MUST NOT be used; the
  api MUST reject configured effort above `high` for Sol. Exception: `kb-model` = `gpt-5.6-luna`
  for the single Foundry IQ UMKM playbook knowledge base.
- The image engine is user-selectable behind the `ImageProvider` abstraction (default
  `gpt-image-2`, tenant default and allowlist, preview engines behind
  `IMAGE_ALLOW_PREVIEW_MODELS`). Engine switches MUST be visible (`image.engine_switched`).
- Image quality `low` drafts / `medium` final, never `high`. Every run MUST show an IDR cost estimate before start and record actual usage in the
  `usage_ledger`. Target: about USD 0.14 per run (2-loop cap, borderline escalation).
- Per-engine rate limiters and fallback order MUST protect quota (about 5 image requests/min).

### X. Observability and Auditability

- Every run MUST emit OTel GenAI spans to Application Insights with `jagarupa.*` attributes
  (tenant, run, engine, loop, verdict, cost, latency).
- Every final asset MUST have an audit record: brief, library assets used, rules and pack versions
  checked, model and engine versions, Guardian findings, approver, C2PA lineage.
- Golden-set evals (20 UMKM briefs incl. must-refuse) are the quality bar;
  must-refuse MUST be 100%.

### XI. Security and Privacy (UU PDP)

- Managed identity and keyless auth everywhere; the only secret exception is the hackathon MCP
  `x-api-key` in Key Vault. No keys in app settings or code.
- Dev-only exception (v2.3.0, issue #30): `JR_AUTH_MODE=keys` is allowed only in environment
  `dev` while the Owner RBAC grant is pending. Foundry, Vision, Content Safety, AI Search, Blob
  Storage and ACR may then use account keys; Cosmos DB and Key Vault stay Entra ID. Keys MUST
  NOT appear in code, git, logs, deployment outputs or client bundles; they live only as
  Container App secrets, Key Vault secrets or a gitignored local `.env`. Once the grant lands the
  environment MUST switch back to `identity` and local auth MUST be disabled again. `identity` is
  the default and the only mode allowed anywhere else.
- Guardrail layers G1 to G8 apply: input gate (Prompt Shields, moderation, `jr-id-terms`),
  `jr-guardrail` on every deployment, middleware screening of tool and MCP output, image filters,
  deterministic checks, human approval.
- Originals, outputs, Cosmos records and logs stay in Indonesia Central; processing that leaves
  Indonesia (East US 2, East US, Sweden Central) MUST be disclosed in consent text. No real people
  without consent; people photos carry consent tags. No customer data in demo.
- Demo login is a judge fallback only (fixed demo tenant `t-umkm-busari`), disabled by flag for pilot; demo sessions are read-mostly as enforced
  centrally in `internalFetch`.

### XII. English Default UI, Bahasa Supported, i18n From Day One

- English is the default UI language (before sign-in, for new tenants and as the missing-key
  fallback); Bahasa Indonesia MUST stay fully supported through the language toggle and the
  tenant's default shop language. Generated seller copy (captions, listing text) stays
  Bahasa-first, with English as an optional extra language. All UI copy MUST live in i18n message
  files for both languages from the first commit of a feature; no hard-coded strings.
- The seller app is a mobile-first PWA (3 taps, results under about 1 minute on 4G) that also
  works on desktop, using the JagaRupa pure-flat design language (spec 017).

### XIII. Frozen Contracts, Minimal Tests, Real Azure

- Contracts MUST be frozen before parallel implementation: OpenAPI, SSE event JSON Schema, asset
  record, BrandKit/rubric, rules and channel pack schemas, MCP tool schemas (flat, no `anyOf`).
- Every PR MUST run contract tests (OpenAPI diff, SSE schema, MCP `anyOf` lint) without Azure,
  plus lint and typecheck. Tests are otherwise minimal: no broad unit suites are required.
- There is no mock mode. Development runs against the real Azure `dev` environment. The Playwright
  happy-path e2e runs against `dev` only on merge to `main` and on manual dispatch, quota-safe
  (at most 1 image run).

### XIV. Writing Style: No Em Dashes

- Em dashes MUST NOT appear in code, comments, docs, commit messages, specs or UI copy.

## Product Scope (UMKM only)

- In scope: Indonesian UMKM sellers (hero demo Bu Sari, F&B sambal + keripik, 11.11 / 12.12 promo).
- Out of scope (hard-removed 2026-09-30): banks, enterprise tier, Nusantara Prima tenant, OJK/LPS
  rules, bank legal footers, co-brand bank composer, multi-step Marketing/Compliance approval,
  enterprise brand book PDF ingestion and per-tenant knowledge bases, rubric editor, B2B2C bundle.
  Reintroducing any of these requires a MAJOR constitution amendment.

## Platform and Technology Constraints

- Frontend: Next.js 16 App Router, React 19, Tailwind CSS v4, Radix / shadcn primitives, bun.
  Backend: FastAPI (Python 3.11+), Microsoft Agent Framework graph workflows (new workflow per
  run), uv. MCP server: separate Container App on `mcp` SDK v2, stateless HTTP.
- Hosting: Azure Container Apps (`ca-jr-web`, `ca-jr-api` internal ingress, `ca-jr-mcp`) via `azd`
  and resource-group-scope Bicep (AVM) into the existing `RG-RnD-JagaRupa` on subscription
  `IUR-AI-ML-9K`, single environment `dev`. Placement: app and data Indonesia Central; Foundry and
  models East US 2; Vision East US; AI Search and Foundry IQ (UMKM playbook KB only) Sweden Central. Names use prefix `jr`
  per `docs/deployment/00-conventions.md`.
- Data: Cosmos DB NoSQL serverless (hierarchical keys starting at `/tenantId`, `events` by
  `/runId` with TTL), Blob Storage, AI Search Basic, Key Vault, Application Insights.
- Auth: Microsoft Entra ID (workforce) for all users plus demo login fallback; first sign-in of an
  allowlisted user creates their UMKM owner tenant. Seeded email + password accounts (dev and
  hackathon only, `PASSWORD_LOGIN_ENABLED`) map to a tenant and role exactly like Entra users. No
  External ID, no Google sign-in, no self-service sign-up.
- Features inherited from the MII template that JagaRupa does not need (chat playground,
  examples, items/hello, App Service infra) are removed within features 001 and 002.

## Development Workflow and Quality Gates

- Every feature goes through Spec Kit: specify, clarify, plan, checklist, tasks, analyze, then
  implement. Specs live in `specs/NNN-short-name/` on a branch of the same name, merged to `main`
  by squash PR.
- Plans MUST include a Constitution Check against every principle above and justify any deviation
  in Complexity Tracking.
- A PR merges only when lint, typecheck, contract tests and the cross-tenant tests it touches are
  green. Documentation in `.agent/docs/` and `docs/` is updated with any architectural change.
- Git operations prefer the `rtk` wrapper.

## Governance

- This constitution supersedes other practices and template notes. `AGENTS.md` and `CLAUDE.md`
  carry runtime guidance and MUST stay consistent with it.
- Amendments are made by PR that updates this file, bumps the version and prepends a Sync Impact
  Report; dependent templates are updated in the same PR.
- Versioning: MAJOR for removed or redefined principles, MINOR for new principles or materially
  expanded guidance, PATCH for clarifications.
- Every `/speckit.analyze` treats a constitution conflict as CRITICAL. Reviews verify compliance.

**Version**: 2.4.0 | **Ratified**: 2026-09-30 | **Last Amended**: 2026-10-03
