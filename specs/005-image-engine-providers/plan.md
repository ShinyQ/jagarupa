# Implementation Plan: Image Engine Providers

**Branch**: `005-image-engine-providers` | **Date**: 2026-09-30 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/005-image-engine-providers/spec.md`

## Summary

Build the image engine layer every image-producing feature calls. A new `images` slice in the api defines the `ImageProvider` protocol (`capabilities()`, `plan_size()`, `estimate_cost()`, `generate()`, `edit()`) with three adapter families: `aoai` (OpenAI SDK on the Azure OpenAI v1 endpoint with an Entra token provider: `gpt-image-2` default `image-gpt2`, `gpt-image-2.5-flare`, `gpt-image-2.5-sunburst`, optional `gpt-image-1-mini`, `gpt-image-1.5`), `bfl` (JSON over `httpx` to the Black Forest Labs provider route: `flux-2-pro`, optional `flux-1-kontext-pro`) and `mai` (JSON generate, multipart edit on the East US resource: `mai-image-2.6-flash`, preview). One `ImageService.render()` entry point wraps every call with: engine resolution and tier quality policy (data), size planning then fit (multiples of 16, fixed, pixel budget), a per-engine token-bucket pacer plus semaphore whose waiters are granted in weighted-fair order across tenants, 429 backoff with the retry hint inside a 45 s wait budget, consented fallback along `IMAGE_MODEL_FALLBACK_ORDER` with a visible `image.engine_switched` event, mandatory Content Safety image analysis for engines whose built-in filter is `no` or `unverified` (FLUX, MAI) enforced in the base wrapper, raw output kept unmodified in `raw-generations` (C2PA preserved) plus a fitted working copy with the IPTC AI marker, a tenant-partitioned generation record with a frozen provenance summary, usage and USD cost entries in `usage_ledger`, and `image.*` OTel spans. The engine catalog API (extending 001 `GET /api/v1/image-engines`) returns Bahasa label keys, speed and capability badges, availability, parity status and IDR estimates; `POST /api/v1/image-engines/estimate` prices a render plan; tenant settings gain `imageAutoFallback`. Web: an engine picker component (seller and console variants) for the Studio create screen (hosted by 006), engine settings pages with "Coba mesin" (run kind `image_probe`), and timeline renderers for the new events. An operator parity script (S11) writes a reviewed report loaded as configuration. Decisions: [research.md](research.md).

## Technical Context

**Language/Version**: Python 3.12 (uv) for the api; TypeScript 5 with Next.js 16 App Router and React 19 for web; JSON Schema 2020-12 and OpenAPI 3.1 for contracts.

**Primary Dependencies**: Api (existing, no new packages): `openai` (AsyncOpenAI with `azure_ad_token_provider` via `azure-identity` `get_bearer_token_provider`), `httpx` (BFL and MAI REST), `azure-ai-contentsafety` (from 003, promoted to a shared guardrail module), Pillow (fit, crop, XMP/IPTC write), `pydantic`, `pyyaml`, `azure-cosmos`, `azure-storage-blob`, `azure-monitor-opentelemetry`, FastAPI. Web: existing `next-intl`, Radix/shadcn primitives (`Select`, `RadioGroup`, `Tooltip`, `Switch`, `Badge`), `components/ui`, `lib/hooks/use-run-events.ts`, `lib/i18n` Rupiah formatter.

**Storage**: Cosmos `jr/runs` (HPK `/tenantId`, `/id`): run doc gains `image` block; new `image_generation` documents in the same container (tenant-first). `jr/usage_ledger`: new `image_usage` entries next to 001 credit entries. `jr/audit`: `image.safety_flagged`, `image.safety_discarded`, `settings.updated` (with `imageAutoFallback`). `jr/events`: new event types. Blob `raw-generations` via the 001 path helper (UMKM `raw-generations/<tenantId>/runs/<runId>/<genId>.<ext>`, enterprise `ent-<tenantId>/raw-generations/runs/...`), working copies under the same run folder (`<genId>.fit.<ext>`), partial frames under `partials/`. Configuration YAML in `services/api/config/`.

**Testing**: PR (no Azure): pytest contract tests (capabilities schema for every adapter, catalog and estimate responses against OpenAPI snapshot, event patch and examples, generation and provenance schemas, parity report schema, flat lint), size planning table test over the doc 09 generation plan, pricing golden test (doc 22 section 3.4 within 10%), quality policy test (no `high` for UMKM), limiter test (rate window, concurrency, weighted-fair grants using an injected clock), safety enforcement test (every engine with filter `no`/`unverified` returns no image without a safety decision), cross-tenant tests (generations, images, usage, estimates), i18n parity. Real Azure: `tests/live` generate-per-engine smoke (manual dispatch) and the parity script; the merge e2e stays at 1 image operation.

**Target Platform**: `ca-jr-api` (1 vCPU / 2 GiB, 1 replica, internal ingress) and `ca-jr-web` on Azure Container Apps (Indonesia Central); Foundry `ai-jr-eus2-*` (East US 2: `image-gpt2`, `image-flare`, `image-sunburst`, `image-flux`, `image-kontext`, `image-mini`, `image-gpt15`, Content Safety) and Vision `ai-jr-eus-*` (East US: `image-mai`). Mid-range Android Chrome and iOS Safari (picker, settings), desktop Chromium/Edge (console).

**Project Type**: Web application (Next.js at repo root, FastAPI in `services/api`).

**Performance Goals**: catalog read p95 under 300 ms (config in memory, one tenant read); estimate p95 under 200 ms (pure computation); picker shows options within 1 s of opening; pacer overhead negligible versus 10 to 60 s image latency; synthetic progress every 3 s for non-streaming engines; parity run under 45 minutes operator time.

**Constraints**: browser never calls FastAPI, Foundry or Blob except per-blob 15 min read links; tenant only from the session; single api replica so pacing is in memory; about 5 RPM per AOAI image deployment (FLUX.2-pro 15, Kontext 6, MAI 6); client timeout 120 s per operation; Content Safety limits 4 MB and 50 to 7200 px (JPEG copy for analysis); UMKM never `high`; logo never sent as reference; no text in base images (prompt suffix); no mock mode; quota-safe CI (1 image op on merge, per-engine smoke only on manual dispatch).

**Scale/Scope**: hackathon: 2 demo tenants plus a handful of pilot testers; up to 8 engines in config, 4 to 5 deployed; about 10 to 20 image operations per campaign run; 6 user stories, 65 FRs, 2 settings pages (seller, console), 1 picker component, 4 api operations plus run kind `image_probe`, 3 new event types, 1 operator script.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| # | Principle | How this plan complies | Status |
|---|---|---|---|
| I | BFF Boundary and Thin Proxies | Catalog, estimate, settings, generations and probe start are Server Actions in `lib/actions/images/` via `internalFetch`; probe progress, partial frames and engine switches stream through the existing `app/api/v1/runs/[id]/events` SSE (resumable, 200 s close). No new Route Handler. Probe and generation images are shown through per-blob read links (same justified interpretation as 003 and 004). Providers run only in the api with managed identity; no endpoint, deployment key or token reaches the client (catalog returns ids and labels only). Probe runs are background jobs returning `202 {runId}`. | Pass (justified interpretation) |
| II | Tenancy From the Token | No tenant id in bodies, queries, paths, events or responses; `TenantContext` from 001 drives settings, catalog, estimate and every `ImageService` call; generation docs in `runs` with pk `/tenantId` first; Blob paths via `blob_paths.resolve(ctx, "raw-generations", ...)`; read links after tenant check; limiter fairness keyed by tenant from the context. Cross-tenant negative tests for generations list and read, image links, usage entries, estimates and probe starts. Credits reserved at admission (image component) and settled at end through the 001 ledger; engine waiters served by weighted fair order. | Pass |
| III | Rules as Data, Code Before Models | Engine catalog, tier offering, quality per stage, credits per quality, engine multipliers, prices, FX, expected refines, rates, concurrency, filter status, parity status and probe scenes are YAML or app settings; tier differences are values (`tiers.yaml images`), the service never branches on tier. Size planning, pricing and safety interpretation are deterministic code. | Pass |
| IV | Real Product Fidelity (Composite-Back) | The layer never promises product pixels: `transparent_background` is not used for cutouts (segmentation path from 003), references are passed in caller priority with product cutout first, masks refused on engines without mask support unless optional, and capabilities are exposed so 006 composites in code. Composite-back itself stays in 006/009. | Pass |
| V | Brand Guardian Order | No Guardian verdicts here. Content Safety thresholds exactly as V (0 pass, 2 `needs_review`, 4+ discard as BLOCKER); FLUX and MAI outputs analyzed on every output including drafts and partial frames before storage or display, enforced in `SafeProvider` so adapters cannot bypass it; one safer retry then `guardrail.blocked` G4. Exposes stage (`draft`, `refine`, `final`) so 006 can apply loop caps. | Pass |
| VI | Exact Text Is Typeset, Never Generated | Every prompt gets the no-text, no-letters, no-logos, no-watermarks suffix; reference role `logo` is refused by the layer; probe scenes are text-free. | Pass |
| VII | Anti AI-Slop by Construction | No free prompt box: probe uses a fixed scene catalog; callers pass prompts built from validated shot specs (006). Picker and settings UI follow Fluent 2 pure flat: text badges, no sparkle or emoji icons, no gradients; engine labels in plain Bahasa. | Pass |
| VIII | Channel Packs Are the Output Contract | Size planning uses channel pack `gen_request` sizes for multiple-of-16 engines and plans from targets otherwise; one generation per ratio. Raw outputs keep C2PA; working copies write IPTC `DigitalSourceType = trainedAlgorithmicMedia`; export stripping stays in 009. | Pass |
| IX | Model and Cost Ceilings | Engine user-selectable behind `ImageProvider`, default `gpt-image-2`, tenant default and allowlist, preview engines only with `IMAGE_ALLOW_PREVIEW_MODELS`; switches always emit `image.engine_switched`; UMKM `low` drafts / `medium` refine and final, never `high` (refused in code); enterprise `medium` loops / `high` final; IDR estimate before start stored on the run; actual usage in `usage_ledger`; per-engine pacers and fallback order protect about 5 RPM. No text model is called here. | Pass |
| X | Observability and Auditability | Spans `jr.image.generate`, `jr.image.edit`, `jr.image.safety`, `jr.image.wait` with the full `image.*` attribute set plus `jagarupa.tenant`, `tier`, `run`, `engine`, `cost`; provenance summary per generation (engine, model version, deployment, region, C2PA presence, safety, raw ref) for the 006/009 audit record; audit entries for safety flags and discards and settings changes. Parity metrics recorded per engine for the golden-set per-engine view (L9). | Pass |
| XI | Security and Privacy (UU PDP) | Managed identity for Foundry (both regions), Content Safety, Cosmos, Blob; no keys. G2 `jr-guardrail` stays on every deployment (002); G4 built-in filter plus mandatory Content Safety for FLUX/MAI; prompt screening (text moderation plus `jr-id-terms`, `jr-brand-banned`) before FLUX/MAI calls; fail closed on safety errors. Raw and working images stay in Indonesia Central; image processing in East US 2 and East US (MAI) is covered by the 001/003 disclosure and named in the engine tooltip for MAI. Probe scenes contain no people. Demo: settings changes refused; estimate allowlisted as read-like; probes allowed as run starts. | Pass |
| XII | Bahasa First, i18n From Day One | Labels, badges, tooltips, switch reasons, waiting text, errors and probe scene names in `messages/{id,en}.json` from the first commit; Rupiah formatting from the 001 formatter; seller casual register, console formal. | Pass |
| XIII | Frozen Contracts, Minimal Tests, Real Azure | Capabilities, catalog and estimate (OpenAPI fragment), event patch, generation and provenance, parity report and error codes frozen in Phase 1; PR runs contract, flat lint, sizing, pricing, policy, limiter, safety-enforcement and cross-tenant tests without Azure; live per-engine smoke on manual dispatch and parity script against `dev`; no mock mode (test doubles are fixtures only, as in 001). | Pass |
| XIV | Writing Style: No Em Dashes | Specs, copy and code checked by `scripts/check-no-em-dash.sh` (001) and the spec grep before commit. | Pass |

Post-design re-check (after Phase 1): unchanged, all Pass; the justified interpretation (I, read links) and the inherited test-fixture practice are recorded below.

## Project Structure

### Documentation (this feature)

```text
specs/005-image-engine-providers/
├── plan.md              # This file
├── research.md          # Phase 0 decisions
├── data-model.md        # Entities, config files, state
├── quickstart.md        # Validation guide
├── contracts/           # Frozen contracts (see contracts/README.md)
├── checklists/          # requirements, safety-cost-tenancy, ux-i18n
└── tasks.md             # /speckit.tasks output
```

### Source Code (repository root)

```text
app/
├── (seller)/app/settings/engines/page.tsx     # "Mesin gambar": allowed, default, fallback consent, Coba mesin
└── (console)/console/settings/engines/page.tsx

components/images/                             # engine-picker (seller + console variants), engine-option,
                                               # engine-badges, cost-estimate, fallback-toggle,
                                               # engine-settings-form, engine-probe-dialog, generation-thumb,
                                               # timeline renderers: engine-switched, image-partial, image-generated
lib/
├── actions/images/                            # catalog, estimate, settings (extends tenancy), probe, generations
├── types/images.ts                            # generated from OpenAPI
├── demo/demo.config.ts                        # allowlist: POST /api/v1/image-engines/estimate (read-like)
└── nav/                                       # settings sub-entry "Mesin gambar"
messages/{id,en}.json                          # images.*, errors.IMAGE_*, errors.ENGINE_*

contracts/
├── images/{image-capabilities.v1,image-generation.v1,image-provenance.v1,engine-parity-report.v1}.schema.json
├── images/examples/*.json
├── events/run-event.v1.schema.json            # + image.engine_switched, image.partial, image.generated
├── events/examples/image.*.json
└── openapi/api.snapshot.json

services/api/
├── app/
│   ├── api/v1/engines.py                      # catalog (extended), estimate, probe scenes (thin)
│   ├── api/v1/generations.py                  # list per run, read link (thin)
│   ├── images/
│   │   ├── capabilities.py                    # ImageCapabilities v1 (pydantic), RenderPlan, ImageOp, ImageEvent
│   │   ├── catalog.py                         # config + app settings + parity -> offering, availability, labels
│   │   ├── pricing.py                         # price tables, estimate, credits, FX, reconciliation from usage
│   │   ├── quality.py                         # stage -> quality via resolved tier profile; ceiling guard
│   │   ├── sizing.py                          # plan_size per size mode, fit (crop/scale), upscale flag
│   │   ├── limiter.py                         # token bucket + semaphore + weighted-fair waiters + 429 pause
│   │   ├── fallback.py                        # eligibility, next engine, switch record
│   │   ├── safety.py                          # prompt screen, image analysis, severity policy, retry rule
│   │   ├── provenance.py                      # C2PA presence probe, IPTC/XMP writer, provenance summary
│   │   ├── repository.py                      # image_generation docs (runs container, tenant-first)
│   │   ├── storage.py                         # raw, fit, partial paths via tenancy.blob_paths; read links
│   │   ├── usage.py                           # image_usage entries in usage_ledger
│   │   ├── telemetry.py                       # jr.image.* spans, image.* attributes, redaction
│   │   ├── service.py                         # ImageService.render / estimate / resolve_engine (public API for 006)
│   │   └── providers/{base,safe,registry,aoai,bfl,mai}.py
│   ├── guardrails/image_safety.py             # shared Content Safety client (moved from 003 library/pipeline/safety.py)
│   ├── tenancy/service.py                     # settings: imageAutoFallback + parity-aware validation
│   ├── runs/kinds/image_probe.py
│   └── core/errors.py                         # + ENGINE_UNAVAILABLE, IMAGE_* codes
├── config/
│   ├── image_engines.yaml                     # rewritten with 002 engine ids, capabilities, labels, rates
│   ├── image_pricing.yaml                     # seeded doc 22 3.3 prices, FX, credits per quality, CS cost
│   ├── image_parity.yaml                      # reviewed S11 report summary (status, measured prices)
│   ├── image_probe_scenes.yaml                # fixed text-free, people-free scenes (id, en)
│   └── tiers.yaml                             # + images: {quality, expectedRefines, iterationCap, autoFallbackDefault}
├── scripts/{engine_parity,engine_burst}.py    # operator S11 harness -> report JSON; pacing burst check
└── tests/{contract,images,tenancy}/ + tests/live/test_engines_live.py

.github/workflows/engines-live.yml             # manual dispatch: one generate per enabled engine on dev
```

**Structure Decision**: Follow the 001/003/004 vertical slices: a new `images` slice in the api (thin routes in `api/v1`, logic in `app/images`, adapters under `providers/`), one run kind for the probe, Server Actions in `lib/actions/images`, UI in `components/images`. `ImageService` is the only public entry point for later features (006, 009, 012): they build a `RenderPlan` and call `render()`; no feature calls a provider directly. Contracts go to the repo-level `contracts/` directory. No Bicep change: 002 already provisions deployments, settings, Content Safety access and `raw-generations`.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| I (interpretation): the browser loads probe and generation images through per-blob, read-only, 15-minute links issued by the api | Constitution II prescribes short-lived per-blob SAS; 001 built the helper; 002 set Blob CORS to `GET, HEAD` from the web origin only; images are 1 to 4 MB | Proxying bytes through the BFF doubles egress on 4G and loads the single api replica; no list, write or delete access reaches the browser |
| Test doubles for Cosmos, Blob and provider HTTP in `services/api/tests` (inherited from 001, 003, 004) | Contract, limiter, safety-enforcement and cross-tenant tests must run on every PR without Azure (XIII) | Doubles are fixtures only, never a runtime mode; the same paths run live against `dev` in the manual per-engine smoke and the parity script |
