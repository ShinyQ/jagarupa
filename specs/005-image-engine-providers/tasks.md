# Tasks: Image Engine Providers

**Input**: Design documents from `/specs/005-image-engine-providers/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md; features 001 to 004 merged (tenancy, settings, run lifecycle, SSE, credits and fair queue, blob path helper and read links, Content Safety client from 003, `dev` image deployments and `IMAGE_*` settings from 002).

**Tests**: Mandatory per constitution XIII and II: contract tests (capabilities, generation, provenance, parity schemas, OpenAPI snapshot, event additions, flat lint, i18n parity) and the cross-tenant negative suite. Other tests are minimal and chosen for risk: size planning table, pricing golden, quality ceiling, limiter window and fairness, safety enforcement. Live checks run against `dev` on manual dispatch only; the merge e2e is unchanged. No mock mode.

**Organization**: Tasks are grouped by user story so each story can be implemented and demonstrated independently.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: US1 to US6 from spec.md

## Path Conventions

Web app at repo root (`app/`, `components/`, `lib/`, `messages/`), api in `services/api/`, shared contracts in `contracts/`, workflows in `.github/workflows/`.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Frozen contracts, configuration and copy.

- [X] T001 [P] Copy frozen contracts into the repo: `contracts/images/{image-capabilities.v1,image-generation.v1,image-provenance.v1,engine-parity-report.v1}.schema.json` and `contracts/images/examples/*.json` from `specs/005-image-engine-providers/contracts/`
- [X] T002 [P] Apply `specs/005-image-engine-providers/contracts/run-event.images.patch.json` to `contracts/events/run-event.v1.schema.json` (3 enum entries, 3 if/then blocks in order, 3 `$defs`) and add `contracts/events/examples/image.{engine_switched,partial,generated}.json`
- [X] T003 [P] Rewrite `services/api/config/image_engines.yaml` with the 002 engine ids and every field in data-model.md (provider, endpointKind, capabilities per doc 22 section 3.2, label and badge keys, credit multiplier, rpm and concurrency defaults, quality map, `builtinFilter` with `status: unverified` for `mai-image-2.6-flash` and `no` for FLUX engines, requestStyle)
- [X] T004 [P] Create `services/api/config/image_pricing.yaml` (seed prices from doc 22 section 3.3, `fxIdrPerUsd: 17900`, `idrRounding: 10`, `contentSafetyPerImageUsd: 0.00075`, `creditsPerQuality`, `priceTableVersion: seed-2026-09-29`), `services/api/config/image_parity.yaml` (all engines `unmeasured`), `services/api/config/image_probe_scenes.yaml` (3 text-free, people-free scenes) and extend `services/api/config/platform.yaml` (001, no tier keys) with an `images` block (single quality policy, iteration cap 2, expected refines 0.5, auto fallback default `true`) per research R4
- [X] T005 [P] Add i18n keys to `messages/id.json` and `messages/en.json`: `images.engine.*` (Standar, Cepat, Gaya alternatif, Eksperimental, Edit konsisten, Hemat, Klasik), `images.badge.*`, `images.speed.*`, `images.tooltip.*` (composite-in-code, MAI East US processing), `images.estimate.*` (perkiraan, loading, unavailable), `images.fallback.*` (toggle, switch notice with from/to/reason, no engine available), `images.progress.rendering`, `images.waiting.*`, `images.safety.needs_review`, `images.probe.scene.*`, `images.settings.*` (notices, availability), `errors.ENGINE_UNAVAILABLE`, `errors.IMAGE_*`, `errors.PROBE_SCENE_UNKNOWN`, extended `errors.ENGINE_NOT_ALLOWED` reasons; Bahasa written natively (casual seller register)
- [X] T006 Add error codes from `specs/005-image-engine-providers/contracts/error-codes.md` to `services/api/app/core/errors.py`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Capability models, catalog, pricing, quality policy, sizing, storage and record plumbing, engine resolution at admission, probe run kind skeleton, contract and isolation harness. Blocks every user story.

- [X] T007 [P] Contract test `services/api/tests/contract/test_image_schemas.py`: all 005 schemas are valid 2020-12, examples validate, generation example's provenance validates against `image-provenance.v1`, parity example validates, no `anyOf`, `oneOf`, `allOf`
- [X] T008 [P] Extend `scripts/lint-mcp-schemas.mjs` to lint `contracts/images/*.json` and `scripts/check-i18n.mjs` to require `images.engine.*`, `images.badge.*` and `images.probe.scene.*` for every id in `services/api/config/image_engines.yaml` and `image_probe_scenes.yaml`, and `errors.<CODE>` for every code in `specs/005-image-engine-providers/contracts/error-codes.md`
- [X] T009 [P] Implement `ImageCapabilities` v1, `RenderPlan`, `ImageOp`, `ImageEvent`, `SizePlan`, `CostEstimate`, `ImageResult` pydantic models in `services/api/app/images/capabilities.py`
- [X] T010 [P] Implement `services/api/app/images/sizing.py` (`plan()` for `multiple_of_16`, `fixed`, `pixel_budget`, channel `gen_request` precedence, min pixels, max aspect, max long edge; `fit()` center crop or scale with LANCZOS, `upscalePct`, `soft` above 15%) per research R5
- [X] T011 [P] Sizing table test `services/api/tests/images/test_sizing.py` over every doc 09 section 7 ratio for `gpt-image-2`, `flux-2-pro`, `mai-image-2.6-flash`, `gpt-image-1-mini`, asserting request sizes (1088x1088, 1088x1360, 1088x1920, 1216x640, 1504x1504, 1440x1808, 2000x1008) and exact fitted targets
- [X] T012 [P] Implement `services/api/app/images/quality.py` (resolve stage quality from `platform.yaml` `images`, engine quality map, `IMAGE_QUALITY_CEILING` guard) and test `services/api/tests/images/test_quality_policy.py` (never `high` for any stage, a `high` request is refused, policy injected as data)
- [X] T013 Implement `services/api/app/images/catalog.py`: load `image_engines.yaml` and `image_parity.yaml`, parse `IMAGE_MODELS_ENABLED`, `IMAGE_MODELS_ALLOWED_UMKM` (single allowlist), `IMAGE_ALLOW_PREVIEW_MODELS`, `IMAGE_DEPLOYMENTS`, `IMAGE_ENDPOINTS`, `IMAGE_RATE_LIMITS_RPM`, `IMAGE_MODEL_FALLBACK_ORDER`, `IMAGE_AUTO_FALLBACK`; compute the offering, availability (`not_deployed`, `no_quota`), parity status and the `hidden` flag; fail fast on unknown ids in settings
- [X] T014 Implement `services/api/app/images/pricing.py` (token-meter and per-image/per-MP pricing, Content Safety cost, typical versus maximum plan, credits per quality times engine multiplier rounded up, IDR rounded up to Rp10, parity price override, actual cost from usage) per research R6; normalize render plans so targets sharing a ratio are generated once and fitted by crop or downscale (FR-027)
- [X] T015 [P] Pricing golden test `services/api/tests/images/test_pricing.py`: `gpt-image-2` UMKM default plan within 10% of USD 0.094; FLUX.2-pro 1088x1920 about USD 0.06 per image; credits reserve uses the iteration cap; IDR rounding; approximate flag cleared by a parity override
- [X] T016 [P] Implement `services/api/app/images/storage.py` (raw, fit and partial paths via `tenancy.blob_paths.resolve(ctx, "raw-generations", ...)`, write, delete partials, read link via 001 `issue_read_sas`)
- [X] T017 [P] Implement `services/api/app/images/repository.py` (`image_generation` documents in `runs`, tenant-first HPK, create, update status, list by run within the tenant partition, get by id with tenant check)
- [X] T018 [P] Implement `services/api/app/images/usage.py` (`image_usage` entries in `usage_ledger`) and `services/api/app/images/provenance.py` (C2PA presence probe for PNG `caBX` and JPEG APP11 JUMBF, XMP `DigitalSourceType` writer for working copies, provenance summary builder)
- [X] T019 Implement `ImageService.resolve_engine()` and `ImageService.estimate()` in `services/api/app/images/service.py` (requested or effective default, offering, allowlist, availability, preview gate, parity-hidden; `ENGINE_NOT_ALLOWED` reasons and `ENGINE_UNAVAILABLE`)
- [X] T020 Register run kind skeleton `services/api/app/runs/kinds/image_probe.py`: input validation (`ImageProbeInput`, scene and ratio from `image_probe_scenes.yaml`, `PROBE_SCENE_UNKNOWN`), admission hook calling `resolve_engine`, credits = base price 0 + image credits for a 1-draft plan, write `run.image` block (requested engine, allowFallback, plan summary, estimate) before `run.accepted`
- [X] T021 Extend `services/api/app/runs/service.py` admission so image-producing kinds call `resolve_engine` before credit reservation and store `run.image` (shared hook for 006 kinds), and add `imageEngine`/`allowFallback` to the kind input base model in `services/api/app/runs/kinds/base.py`
- [X] T022 [P] Cross-tenant harness additions in `services/api/tests/tenancy/test_images_isolation.py` (fixtures for two tenants with generations, usage entries and blobs) used by later story tests

**Checkpoint**: catalog, pricing, sizing, quality policy, records and engine resolution ready; stories can start.

---

## Phase 3: User Story 1 - Pick an image engine for a run and see the cost first (Priority: P1)

**Goal**: Catalog and estimate APIs plus the engine picker with Rupiah estimates, pre-filled default and per-run fallback toggle.

**Independent Test**: As `t-umkm-busari`, the picker shows Standar (default), Cepat and Gaya alternatif with IDR estimates and no Eksperimental; a probe start with Cepat records `gpt-image-2.5-flare` and its estimate at admission; a disallowed engine is refused without reservation.

- [X] T023 [P] [US1] Contract test `services/api/tests/contract/test_engines_api.py`: `GET /api/v1/image-engines`, `POST /api/v1/image-engines/estimate`, `GET /api/v1/image-engines/probe-scenes` responses match `openapi.images.yaml` schemas and the regenerated `contracts/openapi/api.snapshot.json`
- [X] T024 [US1] Extend `services/api/app/api/v1/engines.py` (thin): catalog with badges, availability, parity status, allowed and default flags, default-plan estimate, `effectiveDefault`, `autoFallback`, `autoFallbackPlatform`, `settingsNotice`; add estimate and probe-scenes routes; regenerate `contracts/openapi/api.snapshot.json` with `scripts/export_openapi.py`
- [X] T025 [P] [US1] Cross-tenant and admission tests in `services/api/tests/tenancy/test_images_isolation.py`: estimates and catalog use only the session tenant; a tenant id in body or query is rejected; engine refusals reserve no credits and create no run
- [X] T026 [P] [US1] Server Actions `lib/actions/images/catalog.ts` (`getEngineCatalog`, `estimateRenderPlan`, `listProbeScenes`) via `internalFetch`, types in `lib/types/images.ts` generated from the snapshot; add `POST /api/v1/image-engines/estimate` to the demo allowlist in `lib/demo/demo.config.ts`
- [X] T027 [P] [US1] Components `components/images/{engine-badges,cost-estimate,fallback-toggle}.tsx` (text chips, Rupiah via 001 formatter, "perkiraan" label, loading and unavailable states, Switch pre-filled from catalog)
- [X] T028 [US1] Component `components/images/engine-picker.tsx` with `components/images/engine-option.tsx`: seller component (RadioGroup cards on mobile, Select with rich items on desktop widths, casual copy), pre-filled with `effectiveDefault`, only allowed and available engines, debounced estimate refresh on plan change (300 ms), composite-in-code tooltip, keyboard and screen-reader labels, `onChange({imageEngine, allowFallback, estimate})`, exposes `canStart=false` when no estimate
- [X] T029 [US1] Create page `app/(seller)/app/settings/engines/page.tsx` hosting the picker with a "Mulai uji" action that starts an `image_probe` run through a minimal `lib/actions/images/probe.ts` (`startEngineProbe`), so selection and admission recording are demonstrable before 006 adds the Studio create screen

**Checkpoint**: US1 demonstrable: catalog, estimates, selection recorded at admission.

---

## Phase 4: User Story 2 - Every engine renders through one safe, metered provider layer (Priority: P1)

**Goal**: Adapters, safe wrapper, `ImageService.render`, storage, provenance, usage, events and the probe execution.

**Independent Test**: A probe per deployed engine for 1:1 and 9:16 produces exact-size working images, raw outputs in `raw-generations`, Content Safety decisions for FLUX/MAI before storage, usage entries and progress events.

- [X] T030 [P] [US2] Contract test `services/api/tests/contract/test_capabilities_registry.py`: for every engine in `image_engines.yaml` the registry adapter's `capabilities().model_dump()` validates against `image-capabilities.v1` and matches config; editing a capability to an invalid value fails; enabling `flux-1-kontext-pro` through `image_engines.yaml` and settings alone builds a working registry entry with no code change (SC-010)
- [X] T031 [P] [US2] Safety enforcement test `services/api/tests/images/test_safety_enforcement.py`: every registry provider for an engine with `builtinFilter` `no` or `unverified` is wrapped by `SafeProvider`; with a stub transport returning an image, no image is yielded without a safety decision; severity 2 yields `needs_review`, 4 discards without writing bytes, analysis error fails closed after one retry
- [X] T032 [P] [US2] Implement `services/api/app/images/providers/base.py` (`ImageProvider` Protocol, request and response types, shared HTTP error mapping to throttled, unavailable, content_filter, bad_request)
- [X] T033 [P] [US2] Implement `services/api/app/images/providers/aoai.py` (AsyncOpenAI on the v1 endpoint with Entra bearer token provider, generate and edit with explicit size, quality mapping, streaming partial images, usage capture, content filter error mapping, Kontext Images API style when configured)
- [X] T034 [P] [US2] Implement `services/api/app/images/providers/bfl.py` (httpx JSON to the BFL route, reference images base64 up to capability limit, base64 or URL or polling result, immediate download, megapixel usage)
- [X] T035 [P] [US2] Implement `services/api/app/images/providers/mai.py` (JSON generate, multipart edit up to 5 images on the East US endpoint, usage when present else estimated)
- [X] T036 [US2] Implement `services/api/app/guardrails/image_safety.py` by moving the 003 Content Safety client from `services/api/app/library/pipeline/safety.py` (update 003 imports) and `services/api/app/images/safety.py` (prompt screen with blocklists, JPEG copy at most 4 MB and 2048 px, severity policy, safer-retry rule, fail closed) per research R9
- [X] T037 [US2] Implement `services/api/app/images/providers/safe.py` (`SafeProvider` wrapper: prompt screen before call, analyze every partial and final before yielding) and `services/api/app/images/providers/registry.py` (build adapters from catalog, always wrap non-verified engines, reject role `logo` references, append the no-text suffix, enforce explicit size)
- [X] T038 [US2] Implement `ImageService.render()` core in `services/api/app/images/service.py`: quality resolution and ceiling guard, size planning, reference trimming by priority with dropped count, provider call, partial frame storage and `image.partial` events, synthetic `run.progress` every 3 s for non-streaming engines, safety decisions with audit entries `image.safety_flagged` and `image.safety_discarded`, raw and fit storage, provenance, generation record, usage entry, `image.generated` event, one safer retry then `guardrail.blocked` G4, cancellation handling (discard in-flight output, record usage)
- [X] T039 [US2] Implement `services/api/app/images/telemetry.py` (spans `jr.image.generate|edit|wait|safety|store`, full `image.*` and `jagarupa.*` attribute set, redaction) and wire it into `render()`
- [X] T040 [US2] Implement probe execution in `services/api/app/runs/kinds/image_probe.py` (build a 1-target, 1-draft render plan from the scene, call `render()` at stage `probe` with draft quality, return result `{generationId, costIdr, safetyAction}`) and settlement through `pricing.actual_credits`
- [X] T041 [US2] Extend 001 settlement in `services/api/app/credits/ledger.py` callers so image-producing kinds settle `base + actual image credits` capped at the reservation and write `run.image.actual`
- [X] T042 [P] [US2] Implement `services/api/app/api/v1/generations.py` (thin: list per run, read link for fit, raw or partial) and Server Actions `lib/actions/images/generations.ts`
- [X] T043 [P] [US2] Cross-tenant tests in `services/api/tests/tenancy/test_images_isolation.py`: tenant A cannot list B's generations, get B's links (404), or see B's usage entries; blob paths never cross tenants
- [X] T044 [P] [US2] Timeline renderers `components/images/timeline/{image-partial,image-generated}.tsx` registered in the 001 run timeline (read link fetch, "perlu ditinjau" flag, synthetic progress text, graceful fallback to the final image when a replayed partial frame was already deleted) and `components/images/generation-thumb.tsx`
- [X] T045 [US2] Telemetry redaction test `services/api/tests/images/test_telemetry_redaction.py` (no prompt text, base64 or `sig=` URL in any span attribute)

**Checkpoint**: US2 demonstrable via probes on every deployed engine.

---

## Phase 5: User Story 3 - Small image quotas are protected and shared fairly (Priority: P1)

**Goal**: Per-engine pacer, concurrency, weighted-fair waiters, 429 backoff and waiting status.

**Independent Test**: A burst of 7 to 12 operations from the demo tenant and a dev test tenant never exceeds the engine rate in any 60 s window, respects concurrency, emits waiting events with engine and position, and both tenants progress.

- [X] T046 [P] [US3] Limiter test `services/api/tests/images/test_limiter.py` with an injected clock: rolling-window bound, concurrency bound, weighted-fair grant order (weights 1 and 3, UMKM slot within 3 grants), pause on retry hint, lowered pace after repeated throttling and recovery after 5 minutes, cancellation removes a waiter
- [X] T047 [US3] Implement `services/api/app/images/limiter.py` (`EngineGate`: token bucket plus start log, semaphore, vft-ordered waiters keyed by tenant with equal weights, pause until, adaptive effective rpm, position callbacks) per research R7
- [X] T048 [US3] Integrate the gate into `ImageService.render()` in `services/api/app/images/service.py`: acquire before each attempt, `status.waiting_quota {position, resource: engineId}` on enqueue and debounced position changes, 429 retries (max 2, retry hint plus jitter) within the 45 s wait budget, one retry on 5xx or timeout (120 s client timeout), waiting excluded from refine loop counters
- [X] T049 [P] [US3] Operator burst script `services/api/scripts/engine_burst.py` (N probes across given tenants on one engine, prints start timestamps per 60 s window, in-flight maximum, waiting events and 429s)

**Checkpoint**: US3 demonstrable with the burst script on dev.

---

## Phase 6: User Story 4 - Visible, consented fallback when an engine is throttled or down (Priority: P2)

**Goal**: Consent-gated fallback along the platform order with a sticky switch and a visible event.

**Independent Test**: With fallback on and the default engine at capacity 0, a probe switches to the next allowed engine with `image.engine_switched`; with fallback off it waits visibly and fails with `IMAGE_QUOTA_EXHAUSTED` and a refund after 180 s.

- [X] T050 [P] [US4] Fallback test `services/api/tests/images/test_fallback.py`: eligibility (platform switch, consent, allowlist, availability, preview gate, required capabilities, remaining reservation), sticky switch, reason codes, no-eligible path, 180 s bound with injected clock
- [X] T051 [US4] Implement `services/api/app/images/fallback.py` (next engine along `IMAGE_MODEL_FALLBACK_ORDER`, remaining-plan credit check, switch record) per research R8
- [X] T052 [US4] Integrate fallback into `ImageService.render()` in `services/api/app/images/service.py`: on budget exhaustion or unavailability switch (emit `image.engine_switched` with new estimate, update `run.image.servedEngine`, `fallbackFrom`, `switches`), otherwise wait up to 180 s then fail `IMAGE_QUOTA_EXHAUSTED` with refund
- [X] T053 [P] [US4] Timeline renderer `components/images/timeline/engine-switched.tsx` (plain Bahasa from/to/reason with new estimate, shown once) registered in the 001 run timeline

**Checkpoint**: US4 demonstrable with the quickstart fallback steps.

---

## Phase 7: User Story 5 - Tenant owner sets the default engine, the allowed engines and fallback consent (Priority: P2)

**Goal**: Seller settings page with the full offered catalog, fallback consent, validation, audit and "Coba mesin".

**Independent Test**: As the owner of a dev test tenant allow Gaya alternatif, set it default and turn fallback off; audit entries exist; the picker pre-fills Gaya alternatif with fallback off; preview or parity-hidden engines are refused; demo sessions cannot change settings but can start probes.

- [X] T054 [P] [US5] Contract and validation test `services/api/tests/tenancy/test_engine_settings.py`: `imageAutoFallback` in `TenantSettingsPatch`, default `true` when unset, owner-only, refusal reasons (`default_not_allowed`, `not_offered`, `preview_disabled`, `parity_hidden`), audit entry with old and new values, demo refusal, effective default and `settingsNotice` when stored engines become unavailable
- [X] T055 [US5] Extend `services/api/app/tenancy/service.py` and `services/api/app/tenancy/models.py`: `imageAutoFallback` with default `true` (owner-only change), catalog-driven validation (parity-aware), effective default and notice computation, audit `settings.updated` including the new field; align stored-id validation with the 002 engine ids
- [X] T056 [P] [US5] Server Action `lib/actions/images/settings.ts` (`updateEngineSettings` via the 001 settings endpoint)
- [X] T057 [P] [US5] Component `components/images/engine-settings-form.tsx` (offered catalog with allowed checkboxes, default radio, availability and parity notes, fallback consent switch, notices, owner-only editing) and replace the engine fields of the 001 `components/tenancy/settings-form.tsx` with a link to the new page (single home for engine settings); finish `components/images/engine-probe-dialog.tsx` (scene and ratio pickers, starts probe, shows run timeline, image via read link, cost and safety)
- [X] T058 [US5] Extend the engines pages from T029 with the settings form and probe dialog (role-gated) plus navigation entry "Mesin gambar" under settings in `lib/nav/`

**Checkpoint**: US5 demonstrable on the seller surface (mobile and desktop).

---

## Phase 8: User Story 6 - Operators measure engine parity and trust the telemetry (Priority: P3)

**Goal**: S11 parity harness, reviewed report loading, live per-engine smoke.

**Independent Test**: A parity run for `gpt-image-2` plus one engine writes a schema-valid report; loading its summary changes parity status and estimates; the capability contract test fails on an invalid capability.

- [X] T059 [P] [US6] Parity loader test `services/api/tests/images/test_parity_config.py`: `config/image_parity.yaml` validates against the summary part of `engine-parity-report.v1`; the bar sets `below_bar` with `hidden: true` (hidden for every tenant); measured prices override seeds
- [X] T060 [US6] Implement parity loading and bar evaluation in `services/api/app/images/catalog.py` and `services/api/app/images/pricing.py` (status, hidden flag, measured prices, `approximate=false`)
- [X] T061 [US6] Implement `services/api/scripts/engine_parity.py` (3 S11 briefs across selected engines through `ImageService` on the demo tenant `t-umkm-busari`, image budget guard, p50/p95, units and USD by quality and size, 429 count, Content Safety outcomes, optional Guardian/Slop/fidelity metrics from a 006 JSON file, report JSON validated against `engine-parity-report.v1`)
- [X] T062 [P] [US6] Live smoke `services/api/tests/live/test_engines_live.py` (one probe per enabled engine on a dev test tenant allowed every engine in the dev allowlist: generation record, usage entry, safety decision for FLUX/MAI, SSE events) and manual-dispatch workflow `.github/workflows/engines-live.yml` (OIDC as `sp-jr-gh-dev`, never on push). Done: live smoke gated by `JR_LIVE_IMAGES=1`; the workflow is not added because the 002 CI workflow guard allows OIDC only in `deploy.yml`, dispatch wiring and the run are tracked in #40; parity and burst runs on dev in #39

**Checkpoint**: US6 complete; parity results can feed the allowlist.

---

## Phase 9: Polish & Cross-Cutting Concerns

- [X] T063 [P] Update `.agent/docs/ai-integration.md`, `.agent/docs/architecture.md` and `.agent/docs/backend.md` with the images slice, `ImageService` API for 006, pacing, fallback, safety path and telemetry attributes; update `docs/deployment/08-observability-and-operations.md` with the per-engine throttling alert query and fallback runbook using `IMAGE_MODEL_FALLBACK_ORDER`
- [X] T064 [P] Align 001 artifacts with the 002 engine ids: update `specs/001-platform-foundation/data-model.md` configuration note and the seeding script `services/api/scripts/seed_demo_tenants.py` defaults (`imageAutoFallback: true`)
- [X] T065 [P] Add `.agent/memory/2026-09-30.md` entry and index line in `.agent/memory/README.md`
- [ ] T066 (needs Azure, #38) Run quickstart sections 1 to 5 against `dev` (at most 10 image operations), record measured latency and cost in the PR description, then run `scripts/check-no-em-dash.sh`, `bun run lint`, `bun run typecheck`, `uv run ruff check app`

---

## Dependencies & Execution Order

- Phase 1 then Phase 2 block everything. T006 before T019 and T020; T009 before T010, T012, T013; T013 and T014 before T019; T019 before T020 and T021.
- US1 (Phase 3) needs Phase 2 only. US2 (Phase 4) needs Phase 2; T036 and T037 before T038; T038 before T040. US3 (Phase 5) needs T038. US4 (Phase 6) needs T048. US5 (Phase 7) needs US1 components and pages (T027 to T029) and T040 for the probe dialog. US6 (Phase 8) needs T038 and T060.
- Polish after the stories it documents.

## Parallel Opportunities

- Setup: T001 to T005 in parallel.
- Foundational: T007, T008, T009 in parallel; then T010, T011, T012, T015, T016, T017, T018, T022 in parallel.
- US2: adapters T032 to T035 in parallel with tests T030, T031; T042 to T044 in parallel after T038.
- US1 web tasks (T026, T027) in parallel with US2 api work.

## Implementation Strategy

- MVP: Phases 1 and 2, then US2 with `gpt-image-2` only, then US1 and US3 (default engine plus one alternative is the Must scope in the synthesis). US4 and US5 next; US6 once 006 can supply Guardian metrics (latency, cost and safety parity can run earlier).
- Ship the default engine first; other engines are configuration once their adapters pass the capability contract test and a live probe.
