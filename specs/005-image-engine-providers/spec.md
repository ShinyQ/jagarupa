# Feature Specification: Image Engine Providers

**Feature Branch**: `005-image-engine-providers`

**Created**: 2026-09-30

**Status**: Draft

**Input**: User description: "User-selectable image engine layer. `ImageProvider` protocol with capabilities(), plan_size(), estimate_cost(), generate(), edit(); adapters aoai (gpt-image-2 default `image-gpt2`, gpt-image-2.5-flare), bfl (FLUX.2-pro, optional FLUX.1-Kontext-pro), mai (MAI-Image-2.6-Flash PREVIEW in East US behind IMAGE_ALLOW_PREVIEW_MODELS). Engine catalog API with Bahasa labels (Standar, Cepat, Gaya alternatif, Eksperimental), speed/capability badges and IDR cost estimate per run; tenant default and allowlist (owner setting) and per-run selection on the Studio create screen; one quality policy (low drafts / medium final, never high); size planning (multiples of 16, then crop); per-engine rate limiter and semaphores in front of ~5 RPM quota, weighted fair queue integration, 429 backoff, fallback order IMAGE_MODEL_FALLBACK_ORDER with user consent (IMAGE_AUTO_FALLBACK) and visible `image.engine_switched` event; mandatory Content Safety image analysis for engines without a built-in filter (FLUX) on every output incl. drafts before storage/display; C2PA preservation, raw generations stored in `raw-generations`; usage capture into usage_ledger (actual tokens/images, cost); `image.*` telemetry; engine recorded on run and asset; contract test for provider capability schema; parity spike S11 output feeding the allowlist. Out of scope: workflow orchestration (006), composite-back logic (006/009)."

## Context

JagaRupa lets every run choose which image engine paints the scene (locked decision L15, constitution IX). This feature builds the engine layer every image-producing feature calls: one provider contract with three adapter families (Azure OpenAI images, Black Forest Labs, Microsoft MAI), an engine catalog the seller picks from with an IDR cost estimate, the tenant default and allowlist, the quality policy, size planning for channel ratios, quota protection in front of small per-engine rate limits, visible fallback, mandatory image safety for engines without a built-in filter, provenance and raw-output retention, and usage and cost capture. The campaign workflow that decides what to paint (Art Director, Guardian loop, composite-back, Composer) is feature 006 and later; it consumes this layer and never talks to a model API directly.

Depends on: feature 001 (tenancy from the session, the tenant `owner` role, tenant settings `imageEngineDefault` and `imageEnginesAllowed`, `GET /api/v1/image-engines` and `ENGINE_NOT_ALLOWED`, run lifecycle with `202 {runId}`, frozen run event envelope and `status.waiting_quota`, `guardrail.blocked`, credits ledger in `usage_ledger` with reserve and settle, weighted fair queue across tenants, tenant-scoped storage path helper and short-lived per-file read links, audit entries, i18n, seller PWA shell, demo policy in `internalFetch`), feature 002 (image deployments `image-gpt2`, `image-flare`, `image-flux`, `image-kontext`, `image-mai` behind `JR_DEPLOY_IMAGE_*` flags, app settings `IMAGE_MODELS_ENABLED`, `IMAGE_MODEL_DEFAULT`, `IMAGE_MODELS_ALLOWED_UMKM` (the single allowlist), `IMAGE_MODEL_FALLBACK_ORDER`, `IMAGE_ALLOW_PREVIEW_MODELS`, `IMAGE_AUTO_FALLBACK`, `IMAGE_DEPLOYMENTS`, `IMAGE_ENDPOINTS`, `IMAGE_RATE_LIMITS_RPM`, the Content Safety endpoint, the `raw-generations` container, `jr-guardrail`, api identity roles on both AI resources), feature 003 (library assets and product cutouts in `cutouts`, used as reference images by callers) and feature 004 (resolved brand object; not read by this layer but passed through by callers).

Sources of truth: `docs/research/technical/22-model-selection.md` sections 3 to 5 (catalog, capability matrix, prices, provider abstraction, workflow adaptation, allowlist, rate limiting, telemetry, shortlist, app settings), `10-foundry-image-models.md` (generate vs edit, channel sizes, quota and errors, C2PA), `13-guardrails-and-safety.md` (G2, G4, Content Safety image analysis, handling blocks), `18-risks-and-spikes.md` (R02, R23 to R26, S1, S10, S11), `docs/research/business/09-channel-image-specs.md` section 7 (generation plan: one generation per ratio), `05-business-model-and-value.md` (FX rate USD 1 = IDR 17,900, cost targets).

Terms used below:

- **Engine**: one selectable image model deployment with a public engine id: `gpt-image-2` (label Standar, default), `gpt-image-2.5-flare` (Cepat), `flux-2-pro` (Gaya alternatif), `mai-image-2.6-flash` (Eksperimental, preview), and optional `flux-1-kontext-pro`, `gpt-image-1-mini`, `gpt-image-1.5` when deployed. Ids match feature 002.
- **Provider**: the adapter family that talks to an engine's API surface: `aoai` (Azure OpenAI images), `bfl` (Black Forest Labs route), `mai` (Microsoft MAI route).
- **Capabilities**: a machine-readable description of what an engine can do (generate, edit, mask, reference image count, transparent background, size rules, quality levels, streaming partial images, built-in content filter, C2PA, rate limit, preview flag).
- **Engine catalog**: the list of engines a tenant can see and pick, with Bahasa labels, badges, availability, parity status and cost estimate.
- **Render plan**: what a run intends to render: for each target ratio the number of draft, refine and final images and edits, the iteration cap and the quality per stage. Callers (006 and later) build it; this feature prices and executes it.
- **Stage**: `draft`, `refine` or `final`. The quality policy maps each stage to a quality level.
- **Generation**: one image operation (generate or edit) against one engine, with its request, delivered images, safety result, usage and provenance.
- **Fallback**: serving an image operation with the next engine in the fallback order because the chosen engine is throttled or unavailable beyond the wait budget.
- **Parity report**: the operator measurement (spike S11) of each enabled engine's quality, latency, cost, throttling and safety results that decides whether an engine is offered or hidden.
- **Engine probe**: a small run that renders one image from a fixed, text-free probe scene with a chosen engine, used to try an engine and to smoke-test providers before the campaign workflow exists.

## Clarifications

### Session 2026-09-30

- Q: Do credits charged for a run depend on the chosen engine? → A: Yes. Reserved credits are computed from the run's render plan priced per image by stage quality and multiplied by a per-engine credit multiplier held in configuration (1.0 for Standar and Cepat, higher for costlier engines such as Gaya alternatif); settlement uses the image operations actually completed, capped at the reservation; the IDR estimate is shown next to the credits (confirmed by user 2026-09-30).
- Q: How is user consent to automatic engine fallback captured? → A: A tenant setting "Ganti mesin otomatis" (on by default) pre-fills a per-run toggle on the create screen; fallback happens only when the platform switch `IMAGE_AUTO_FALLBACK` is on and the run's toggle is on, only to engines in the tenant's allowed list, and only when the new engine's estimate for the remaining work fits the run's remaining reservation (assumed, pending user review).
- Q: Which engines get mandatory Content Safety image analysis on every output? → A: Every engine whose built-in content filter is not verified to apply to our deployment: FLUX engines (no built-in filter) and MAI (attachment of `jr-guardrail` unverified) until the verification is recorded in configuration; Azure OpenAI image engines rely on their built-in filter plus the final-asset check owned by later features (assumed, pending user review).
- Q: What happens to an engine that fails the parity bar (Guardian pass rate more than 20 points below the default engine, or p50 latency above 60 s)? → A: It is hidden from UMKM tenants and offered to enterprise tenants only as an opt-in "Eksperimental" engine; the parity result is configuration data reviewed by an operator, not an automatic runtime switch (assumed; removed by descope 2026-09-30, superseded below: the engine is hidden for every tenant).
- Q: How long may an image operation wait on a throttled engine before fallback or failure? → A: Up to 45 seconds per image operation (at most 2 retries honoring the provider's retry hint, with jitter), then fallback if consented; without consent the run keeps waiting with visible waiting-for-quota status for at most 180 seconds in total per operation, then fails with the unused reservation refunded (assumed, pending user review).

### Session 2026-09-30 (descope)

- Q: Is the banking / enterprise tier kept for the image engine layer? → A: No. It is hard removed: single UMKM product, no tier field anywhere, tenant `owner` role only, no bank tenant, no console surface.
- Q: Is `gpt-image-2.5-sunburst` (Premium, enterprise only) kept? → A: No. The engine, its `image-sunburst` deployment reference, the Premium label and the `premium` badge are removed from the catalog.
- Q: What is the image quality policy? → A: One fixed policy: `low` drafts, `medium` refine and final, never `high` (refused in code); no per-tier or enterprise quality policy.
- Q: How is the engine offering configured? → A: One allowlist `IMAGE_MODELS_ALLOWED_UMKM` intersected with the enabled engines; `IMAGE_MODELS_ALLOWED_ENTERPRISE` is removed.
- Q: What happens to an engine that fails the parity bar? → A: It is hidden for every tenant (parity status `below_bar`, `hidden: true`); there is no enterprise-only Eksperimental opt-in. `mai-image-2.6-flash` keeps the Eksperimental label as a preview engine.
- Q: Are fallback consent and other defaults per tier? → A: No. "Ganti mesin otomatis" defaults to on for every tenant; expected refines 0.5 and iteration cap 2 are single configuration values; the fair queue gives every tenant equal weight.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Pick an image engine for a run and see the cost first (Priority: P1)

On the Studio create screen, a UMKM seller (phone or desktop) sees an "Mesin gambar" selector pre-filled with the tenant default. Each option shows a Bahasa label (Standar, Cepat, Gaya alternatif, Eksperimental), a speed badge, capability badges (for example "Edit presisi", "Referensi produk", "Preview"), and the estimated cost of this run in Rupiah and credits for the planned channels. Only engines the tenant allows and the platform has deployed are selectable; the choice is sent with the run and recorded on it.

**Why this priority**: The selectable engine with an IDR estimate before start is a locked decision (L15) and a constitution rule (IX: every run shows an IDR estimate before start). Every image run needs a resolved engine.

**Independent Test**: As `t-umkm-busari`, open the create screen; verify the selector shows Standar (default), Cepat and Gaya alternatif with IDR estimates, no preview engine while previews are off; choose Cepat, start an engine probe, and verify the accepted run records `gpt-image-2.5-flare` as the requested engine with its estimate at admission (rendering itself is covered by User Story 2). Enable preview engines and add `mai-image-2.6-flash` to the allowlist in the dev configuration and verify Eksperimental appears.

**Acceptance Scenarios**:

1. **Given** a tenant with default `gpt-image-2`, **When** the owner opens the create screen, **Then** the selector is pre-filled with Standar and lists only engines that are in the tenant's allowed list and deployed, each with label, speed badge, capability badges and an IDR estimate formatted like `Rp2.520` plus credits.
2. **Given** the owner changes the planned channels (ratios), **When** the plan changes, **Then** every engine's estimate is recomputed and shown within 1 second.
3. **Given** the owner picks an engine and starts a run, **When** the run is accepted, **Then** the run records the requested engine, the served engine and the estimate (credits, IDR and USD) at admission.
4. **Given** a request names an engine that is not allowed for the tenant, not in the platform allowlist, not deployed or preview while preview engines are off, **When** the run is started, **Then** it is refused with a coded, localized reason and no credits are reserved.
5. **Given** an engine whose parity status is "not yet measured", **When** it is shown, **Then** its estimate is labeled as an approximation ("perkiraan").
6. **Given** the English toggle, **When** the selector is shown, **Then** labels, badges and tooltips appear in English from the message files, and the IDR amount keeps Rupiah formatting.

---

### User Story 2 - Every engine renders through one safe, metered provider layer (Priority: P1)

Whatever engine is chosen, image operations (generate from a scene prompt, edit with reference images and optional mask) go through the same provider contract: the size is planned for the engine's rules and then fitted to the target by crop or scale, the quality comes from the quality policy for the stage, outputs from engines without a verified built-in filter are checked by image Content Safety before anything is stored or shown, the raw output is kept unmodified with its provenance, and actual usage and cost are recorded. The engine probe exercises this path end to end before the campaign workflow exists.

**Why this priority**: The campaign workflow (006) cannot be built without it; FLUX safety (R24) and cost recording (IX) are constitution rules.

**Independent Test**: For each deployed engine, start an engine probe for a 1:1 and a 9:16 target; verify the request size follows the engine's size rule (for example 1088x1088 then crop to 1080x1080 for `gpt-image-2`), the delivered working image has the exact target size, the raw output is in the tenant's `raw-generations` location, a FLUX output has a recorded Content Safety result before it is stored, the usage ledger has an entry with engine, quality, size, units and USD cost, and the run events show progress.

**Acceptance Scenarios**:

1. **Given** a target of 1080x1920 on `gpt-image-2`, **When** the size is planned, **Then** the engine is asked for 1088x1920 and the delivered working image is center-cropped to 1080x1920; **Given** a fixed-size engine, **Then** the nearest fixed size by aspect is requested and then scaled and cropped; **Given** a pixel-budget engine, **Then** the exact target is requested when within budget, otherwise the largest same-aspect size, then scaled.
2. **Given** any tenant, **When** any image operation runs, **Then** drafts use `low`, refine and final images use `medium`, and `high` is never requested; engines without a quality setting run at their single level and the estimate reflects that.
3. **Given** an engine without a verified built-in filter (FLUX, MAI), **When** an output (draft, refine, final or streamed partial) arrives, **Then** it is analyzed by image Content Safety before storage or display; worst severity 0 passes, severity 2 is stored and shown with a "perlu ditinjau" flag, severity 4 or above is discarded, never stored or shown, and recorded as a safety event.
4. **Given** an output blocked by an engine's built-in filter or by Content Safety, **When** it is the first block in the run, **Then** the operation is retried once with a safer scene instruction; **When** it is blocked again, **Then** the run ends `blocked` with a `guardrail.blocked` event (stage G4) and the reservation is fully refunded.
5. **Given** a successful output, **When** it is stored, **Then** the raw bytes are kept unmodified (any C2PA manifest preserved) in the tenant's `raw-generations` location, a provenance record captures engine, model and version, deployment, region, provider, operation, quality, requested and delivered sizes, reference count, masked flag, safety result and whether a provenance manifest was present, and the fitted working copy carries the AI-generated source marker.
6. **Given** a completed operation, **When** usage is recorded, **Then** the tenant's usage ledger has an entry with the actual provider usage (tokens for token-billed engines, megapixels or image count for per-image engines), the computed USD cost and the credits charged, linked to the run.
7. **Given** an engine that streams partial images, **When** partial frames arrive, **Then** they are passed to the run as references (never as binary in events); **Given** an engine that does not stream, **Then** the run shows synthetic progress at least every 3 seconds while the image renders.
8. **Given** the caller asks for more reference images than an engine accepts, **When** the edit is planned, **Then** references are kept in priority order (product cutout, style reference, mascot) up to the engine's limit and the dropped count is reported to the caller.

---

### User Story 3 - Small image quotas are protected and shared fairly (Priority: P1)

Image deployments allow only about 5 requests per minute each. When several runs from several tenants need the same engine, requests are paced per engine below its configured rate, a small number run concurrently, waiting requests are served in weighted-fair order across tenants (equal weight per tenant, no tenant starved), throttling responses are retried with the provider's hint and backoff, and the waiting run shows "menunggu kuota" with its position.

**Why this priority**: R02 and R25 are high-likelihood risks; without pacing the demo and golden-set runs stall on throttling.

**Independent Test**: Start engine probes from the demo tenant `t-umkm-busari` and a second dev test tenant so that more requests than the engine rate arrive within a minute; verify no more requests than the configured rate reach the engine in any 60 second window, at most the configured concurrency are in flight, waiting runs emit waiting-for-quota events naming the engine and a position, a throttling response is retried after the hinted delay, and both tenants make progress.

**Acceptance Scenarios**:

1. **Given** an engine configured at 5 requests per minute, **When** 12 operations are requested within a minute, **Then** no more than 5 start in any rolling 60 seconds and at most the configured concurrency (default 2) are in flight.
2. **Given** operations waiting from two tenants, **When** a slot frees, **Then** the next operation is chosen by fair queuing with equal tenant weights from configuration, and each waiting tenant gets a slot within a bounded number of grants.
3. **Given** an operation waiting for a slot or a retry, **When** it waits, **Then** the run emits `status.waiting_quota` with the engine as the resource and its position when known, and waiting does not count as a refine loop.
4. **Given** the engine answers "too many requests" with a retry hint, **When** the operation retries, **Then** it waits at least the hinted time plus jitter, at most 2 retries within the 45 second wait budget, and other waiting operations for that engine are paused until the hint expires.
5. **Given** a transient server error or timeout, **When** it happens, **Then** the operation is retried once; a second failure is treated like throttling for fallback purposes.

---

### User Story 4 - Visible, consented fallback when an engine is throttled or down (Priority: P2)

If the chosen engine stays throttled or unavailable beyond the wait budget and the run allows automatic fallback, the operation moves to the next allowed engine in the platform fallback order, the run timeline says so in plain Bahasa ("Mesin diganti ke Cepat karena Standar sedang penuh") with the new estimate, and the run and every later generation record the switch. Without consent the run keeps waiting visibly, then fails with the unused credits refunded.

**Why this priority**: Keeps runs finishing under quota pressure while honoring the rule that engine switches are never silent (constitution IX).

**Independent Test**: With auto fallback on, make the default engine unavailable for a probe (for example by setting its rate to 0 in the dev configuration); verify the run switches to the next allowed engine, emits `image.engine_switched` with from, to, reason and the new estimate, and records the fallback on the run. Repeat with the run's fallback toggle off and verify no switch, visible waiting and a failure with refund after 180 seconds.

**Acceptance Scenarios**:

1. **Given** auto fallback is allowed for the run and the platform, **When** an operation exceeds the 45 second wait budget or the engine is unavailable, **Then** the next engine in `IMAGE_MODEL_FALLBACK_ORDER` that is allowed for the tenant, deployed, not preview-gated and whose estimate for the remaining work fits the remaining reservation serves the operation.
2. **Given** a switch happens, **When** it is applied, **Then** the run emits `image.engine_switched` with the from and to engines, a reason code (`throttled`, `unavailable`, `capacity_zero`), and the new estimate in credits and IDR, and the run records `imageEngineFallbackFrom`.
3. **Given** a run already switched, **When** later operations run, **Then** they use the switched engine for the rest of the run (no flip-flopping) and the switch is shown once in the timeline.
4. **Given** fallback is off for the run or for the platform, **When** the engine stays throttled, **Then** the run shows waiting status and, after 180 seconds in total for that operation, ends `failed` with code `IMAGE_QUOTA_EXHAUSTED` and the unused reservation refunded.
5. **Given** no eligible fallback engine exists, **When** fallback is needed, **Then** the run behaves as in scenario 4 and the timeline says no other engine was available.

---

### User Story 5 - Tenant owner sets the default engine, the allowed engines and fallback consent (Priority: P2)

The tenant owner opens Pengaturan > Mesin gambar, sees every offered engine with its label, badges, parity status, typical cost for a default run and availability, chooses which are allowed and which is the default, and turns "Ganti mesin otomatis" on or off. Changes are validated and audited. The owner can try an engine with an engine probe from the same screen.

**Why this priority**: Extends the 001 settings with the full catalog view and the fallback consent; runs work with defaults without it.

**Independent Test**: As the owner of a dev test tenant, allow Gaya alternatif, set it as default, turn fallback off; verify audit entries, that the create screen now pre-fills Gaya alternatif with fallback off, and that allowing a preview engine while previews are disabled, or a hidden engine, is refused.

**Acceptance Scenarios**:

1. **Given** the owner, **When** they open the engine settings, **Then** they see every offered engine, including deployed-but-not-allowed ones, with label, badges, parity status, default-run estimate and an availability note for engines that are not deployed or have no quota.
2. **Given** the owner, **When** they save a default in the allowed list, an allowed list within the offering, and the fallback consent, **Then** the settings are saved and an audit entry records old and new values.
3. **Given** a change that allows an engine hidden by the parity report, a preview engine while previews are off, or a default outside the allowed list, **When** saved, **Then** it is refused with `ENGINE_NOT_ALLOWED` and the specific reason.
4. **Given** a platform change that removes an engine from deployment or from the allowlist, **When** a tenant's saved settings reference it, **Then** the effective default falls back to the platform default (`gpt-image-2`) and the settings screen shows a notice; stored settings are not silently rewritten.
5. **Given** the owner, **When** they tap "Coba mesin" for an engine, **Then** an engine probe starts with that engine at draft quality and shows the probe image, its cost and its safety result.
6. **Given** a demo session, **When** it tries to change engine settings, **Then** the change is refused by the central demo policy; starting an engine probe is allowed like any run.

---

### User Story 6 - Operators measure engine parity and trust the telemetry (Priority: P3)

An operator runs the engine parity measurement (spike S11) on dev: the same three briefs (UMKM keripik 1:1 and 9:16, UMKM sambal 4:5) across every enabled engine, recording per engine latency (p50, p95), usage and cost, throttling, safety results and, once the campaign workflow exists, Guardian and Slop first-pass rates and product fidelity. The report is reviewed and committed as configuration that sets each engine's parity status and measured prices, which the catalog and estimates use. Every image operation emits `image.*` telemetry, and a contract test keeps every adapter's capability description valid.

**Why this priority**: Feeds real prices into the IDR preview and protects the allowlist from weak engines, but the feature works with seeded estimates before measurement.

**Independent Test**: Run the parity measurement for `gpt-image-2` and one other engine with at most the configured image budget; verify the report file validates against its schema, loading it changes the catalog's parity status and estimates, and traces for each operation carry the `image.*` attributes. Run the capability contract test without cloud access and verify it fails when an adapter's capability description is edited to an invalid value.

**Acceptance Scenarios**:

1. **Given** the parity measurement runs, **When** it completes, **Then** each enabled engine has 3 of 3 runs recorded or a recorded failure reason, with p50 and p95 latency, units and USD per image by quality and size, number of throttling responses and Content Safety outcomes.
2. **Given** a reviewed parity report is loaded, **When** an engine's Guardian pass rate is more than 20 points below the default engine or its p50 latency is above 60 seconds, **Then** that engine is hidden for every tenant.
3. **Given** measured prices exist for an engine, **When** estimates are computed, **Then** they use the measured prices instead of the seeded table and drop the "perkiraan" label.
4. **Given** any image operation, **When** it runs, **Then** its trace carries engine id, model, provider, deployment, region, operation, quality, requested and delivered size, reference count, masked flag, fallback source, estimated and actual cost, throttled flag and the tenant and run attributes, and contains no prompt text or image bytes.
5. **Given** the pull-request pipeline without cloud access, **When** it runs, **Then** it validates every adapter's capability description against the frozen capability schema, validates the new event types against the event schema, and checks that every engine with no verified built-in filter routes outputs through Content Safety.

---

### Edge Cases

- Engine deployed but quota capacity is 0 (preprovision check): shown as unavailable in the catalog, never selectable, skipped by fallback (`capacity_zero`).
- Tenant's saved default engine is no longer deployed or in the allowlist: runs use the platform default and the settings screen shows a notice (no silent rewrite).
- Request names an engine id that does not exist: refused with `ENGINE_NOT_ALLOWED` (`unknown_engine`), no credits reserved.
- Target aspect above 3:1 (for example 3:1 banner strips) or below the engine's minimum pixels: plan at the engine's limit (largest allowed aspect or minimum pixel count) and crop or downscale; upscaling above 15% is flagged as soft on the generation record.
- Engine returns an image with a different size than requested (for example not a multiple of 16): delivered image is still fitted to the exact target and the mismatch is recorded.
- Engine returns a URL instead of bytes (BFL): the adapter downloads it immediately inside the provider layer, the URL is never stored or shown.
- Content Safety service errors or times out: fail closed; the output is discarded (not stored or shown), the operation is retried once, then the run fails with `IMAGE_SAFETY_UNAVAILABLE` and the reservation is refunded.
- Output image larger than the Content Safety size limit: a reduced JPEG copy is analyzed; the original is stored only if the copy passes.
- Streamed partial frame from an engine that needs Content Safety: partial frames are analyzed like finals or not shown; frames of an operation that is later blocked are deleted.
- Fallback engine lacks a capability the operation needs (for example mask or reference count): skipped unless the caller marked the capability as optional; the caller receives the served engine's capabilities to adapt (006).
- Two operations of the same run on different engines after a switch: all later operations stay on the switched engine.
- Run cancelled while an operation waits or renders: waiting operations are removed from the limiter queue; an in-flight operation's output is discarded and its actual usage is still recorded in the ledger; credits settle per 001 cancellation rules.
- API restart mid-operation: 001 marks the run failed and refunds; limiter state is in memory and resets (single api replica).
- Preview engine enabled platform-wide, then disabled: tenants that allowed it keep it in stored settings, but it is not selectable and runs fall back to their default.
- Engine rate configured higher than the deployment's real quota: throttling responses are handled by backoff and the limiter lowers its pace to the observed limit for 5 minutes.
- Several tenants run probes during the judge demo: fair queue and limiter still apply; the Playwright happy path uses at most 1 image operation.

## Requirements *(mandatory)*

### Functional Requirements

**Engine catalog and capabilities**

- **FR-001**: The system MUST maintain an engine catalog as configuration data with, per engine: public engine id (matching feature 002), provider family, deployment name, AI resource and region, Bahasa and English label keys, speed badge, capability badges, preview flag, offering flag, credit multiplier, seeded price table, default rate and concurrency.
- **FR-002**: Each engine MUST expose a capabilities description with: engine id, provider, deployment, resource, preview, generate, edit, mask, maximum reference images, transparent background (`yes`, `no`, `unverified`), size mode (`multiple_of_16`, `fixed`, `pixel_budget`), fixed sizes, minimum edge, maximum pixels, maximum aspect, quality levels, streaming partial images, built-in content filter (`yes`, `no`, `unverified`), C2PA (`yes`, `unverified`) and requests per minute. The description MUST follow a frozen, versioned schema without schema combinators.
- **FR-003**: The offering MUST come from the single allowlist setting `IMAGE_MODELS_ALLOWED_UMKM` (where `*` means every enabled engine) intersected with the configured engines; preview engines MUST be offered only while `IMAGE_ALLOW_PREVIEW_MODELS` is on; engines hidden by the parity report MUST NOT be offered. An offered engine MUST be selectable only when it is deployed (`IMAGE_MODELS_ENABLED`) and has non-zero quota; offered engines that are not deployed or have no quota are listed with their availability but cannot be selected, allowed as default, or used by fallback.
- **FR-004**: The labels MUST be: Standar (`gpt-image-2`, default), Cepat (`gpt-image-2.5-flare`), Gaya alternatif (`flux-2-pro`), Eksperimental (`mai-image-2.6-flash`, preview); optional engines use Edit konsisten (`flux-1-kontext-pro`), Hemat (`gpt-image-1-mini`) and Klasik (`gpt-image-1.5`). All labels, badges and tooltips MUST come from the message files in Bahasa and English.
- **FR-005**: The default offering MUST be `gpt-image-2`, `gpt-image-2.5-flare`, `flux-2-pro` (plus `gpt-image-1-mini` if deployed); `mai-image-2.6-flash` is offered only when previews are on and an operator adds it to the allowlist.
- **FR-006**: The catalog read for the active tenant MUST return, per offered engine: id, label key, speed badge, capability badges, preview flag, parity status (`measured`, `unmeasured`), allowed flag, default flag, availability (`available`, `not_deployed`, `no_quota`) and the cost estimate for the default render plan. It MUST never return deployment endpoints, keys or other tenants' data.
- **FR-007**: The system MUST provide an estimate operation that, for a given render plan (target ratios and counts per stage), returns per offered engine the estimated credits, IDR and USD, and whether the estimate is an approximation.

**Selection and tenant settings**

- **FR-008**: Runs that produce images MUST accept an optional requested engine and an optional fallback consent flag; when absent, the tenant's default engine and the tenant's fallback consent setting apply.
- **FR-009**: Admission MUST validate the requested engine (exists, offered, allowed for the tenant, deployed with quota, preview gate) before credit reservation, refusing with `ENGINE_NOT_ALLOWED` or `ENGINE_UNAVAILABLE` and a reason, reserving nothing.
- **FR-010**: The tenant id MUST come only from the session; engine selection, estimates and settings MUST never accept a tenant identifier from the request.
- **FR-011**: Tenant settings MUST add "Ganti mesin otomatis" (`imageAutoFallback`), default on, next to the 001 `imageEngineDefault` and `imageEnginesAllowed`; only the tenant owner (as in 001) may change it, and every change MUST be audited.
- **FR-012**: Settings validation MUST refuse: a default outside the allowed list, an allowed engine not offered, a preview engine while previews are off, and an engine hidden by the parity report.
- **FR-013**: When a tenant's stored default is no longer offered or deployed, the effective default MUST be the platform default engine (`IMAGE_MODEL_DEFAULT`, `gpt-image-2`) and the settings screen MUST show a notice; stored settings MUST NOT be rewritten without an owner action.
- **FR-014**: The engine selector on the Studio create screen MUST be pre-filled with the tenant default, show only allowed and available engines, show label, speed badge, capability badges and the IDR estimate (Rupiah formatting) with credits, show an approximation label for unmeasured engines, include the per-run fallback toggle pre-filled from the tenant setting, and include a tooltip explaining when the workflow composites the real product in code instead of asking the model to edit it. While estimates load the selector MUST show a loading state, and if no estimate can be computed the run MUST NOT start (the create action stays disabled with a localized reason), because every run shows an estimate before start.
- **FR-015**: The selector MUST be one component on the seller surface (mobile-first PWA that also works on desktop, casual Bahasa), following the Fluent 2 pure flat design and anti-slop UI rules (no sparkle icons, no gradients, no emoji as icons); it MUST be operable by keyboard and touch, expose each option's label, badges and estimate to screen readers, and not rely on color alone for badges.

**Cost estimate and credits**

- **FR-016**: Estimates MUST be computed from the render plan: per image operation the engine's price for the planned request size and stage quality (token-billed engines by expected output and input tokens including reference images; per-image engines by image or megapixel price including reference megapixels), summed over drafts, finals and edits, plus the Content Safety analysis cost for engines that need it. The displayed IDR estimate MUST use the expected refine count from configuration (typical run); the credit reservation MUST use the iteration cap (maximum run).
- **FR-017**: Prices MUST come from configuration seeded from the published price table (doc 22 section 3.3) and MUST be replaced by measured prices from a loaded parity report when available; the FX rate MUST be configuration (seed USD 1 = IDR 17,900) and the IDR amount rounded up to the nearest Rp10.
- **FR-018**: Image credits for a run MUST be the sum over planned operations (refines counted up to the iteration cap) of the configured credits for the stage quality multiplied by the engine's credit multiplier, rounded up to a whole credit; this image component is added to the calling run kind's base price and reserved at admission through the 001 ledger.
- **FR-019**: The run MUST store at admission the requested engine, the estimate (credits, IDR, USD, approximation flag, price table version) and the render plan summary.
- **FR-020**: Settlement MUST charge credits for image operations actually completed (including operations whose output was later discarded by Content Safety or the caller), priced with the engine that served them, capped at the reservation; the remaining reservation is released. Runs ending `blocked` or failing for system or quota reasons follow 001 refund rules.

**Quality policy**

- **FR-021**: The quality per stage MUST be configuration data, never a code branch: draft `low`, refine `medium`, final `medium`.
- **FR-022**: The provider layer MUST refuse any request whose quality exceeds the quality policy for that stage (for example any `high` request) and record the refusal as an error.
- **FR-023**: Quality levels MUST be mapped to each engine's own controls (quality levels for Azure OpenAI engines; engines without a quality control run at their single level); the mapping MUST be configuration.

**Size planning**

- **FR-024**: `plan_size` MUST return, for a target width and height, the request size and the post-processing (crop or scale) per the engine's size mode: `multiple_of_16` rounds each edge up to the next multiple of 16 within the engine's pixel and aspect limits (for example 1080x1080 to 1088x1088, 1080x1920 to 1088x1920, 1200x628 to 1216x640); `fixed` picks the fixed size with the closest aspect at or above the target then scales and center-crops; `pixel_budget` requests the exact target when edges and pixels are within limits, else the largest same-aspect size within budget.
- **FR-025**: When the channel pack gives a generation request size for a ratio (doc 09 section 7), engines in `multiple_of_16` mode MUST use it; other modes MUST plan from the target.
- **FR-026**: Every delivered image MUST be returned both as the unmodified raw output and as a working copy fitted to the exact target size by center crop or scale; upscaling beyond 15% MUST be flagged on the generation record.
- **FR-027**: One generation per ratio: callers pass ratios, and the provider layer MUST NOT generate separately for targets that share a ratio and fit by crop or downscale.

**Provider operations**

- **FR-028**: Every provider MUST implement: capabilities, size planning, cost estimation, generate (scene prompt, size, quality, optional seed or style controls) and edit (scene prompt, reference images, optional mask, size, quality), and MUST report per operation the delivered images, provider usage and timing.
- **FR-029**: Three adapter families MUST exist: `aoai` for `gpt-image-2`, `gpt-image-2.5-flare` (and optional `gpt-image-1-mini`, `gpt-image-1.5`), `bfl` for `flux-2-pro` and optional `flux-1-kontext-pro`, and `mai` for `mai-image-2.6-flash` on the East US resource; all MUST authenticate with the api's managed identity (no keys).
- **FR-030**: Edit requests MUST respect the engine's maximum reference images by keeping references in caller priority order (product cutout, style reference, mascot), MUST refuse a mask on engines without mask support unless the caller marked the mask optional, and MUST report dropped references to the caller.
- **FR-031**: Adapters MUST never send a logo to an image engine as a reference (callers tag reference roles; the layer refuses role `logo`), MUST always pass an explicit size, and MUST append the base-image instruction that the image contains no text, letters, logos or watermarks.
- **FR-032**: Engines that stream partial images MUST forward up to the configured number of partial frames to the caller as stored references; engines that do not stream MUST produce synthetic progress events at least every 3 seconds during rendering.
- **FR-033**: The layer MUST expose the served engine's capabilities to callers so the workflow can adapt (composite-in-code when no mask, reference-as-text when no reference support); workflow decisions themselves are out of scope.

**Rate limiting, queue and backoff**

- **FR-034**: Each engine MUST have a request pacer at its configured requests per minute (`IMAGE_RATE_LIMITS_RPM`) and a concurrency limit (configuration, default 2) in the api; no engine MUST receive more requests than its configured rate in any rolling 60 seconds.
- **FR-035**: Operations waiting for an engine slot MUST be granted in weighted-fair order across tenants using the equal tenant weights of the 001 fair queue configuration; within a tenant, first come first served.
- **FR-036**: While an operation waits for a slot or a retry, the run MUST emit `status.waiting_quota` with the engine id as the resource and the position when known; waiting MUST NOT count as a refine loop.
- **FR-037**: On a throttling response the operation MUST wait at least the provider's retry hint plus jitter, retry at most 2 times within a 45 second wait budget, and pause other waiting operations for that engine until the hint expires; after repeated throttling the pacer MUST lower its pace to the observed rate for 5 minutes.
- **FR-038**: On a transient server error or timeout (client timeout at least 120 seconds per operation) the operation MUST be retried once; a second failure counts as unavailability for fallback.

**Fallback**

- **FR-039**: Automatic fallback MUST happen only when the platform switch `IMAGE_AUTO_FALLBACK` is on and the run's fallback consent is on.
- **FR-040**: The next engine MUST be the first in `IMAGE_MODEL_FALLBACK_ORDER` after the current one that is allowed for the tenant, available, not preview-gated, supports the operation's required capabilities, and whose estimate for the remaining planned work fits the remaining reservation.
- **FR-041**: A switch MUST emit `image.engine_switched` with from engine, to engine, reason code (`throttled`, `unavailable`, `capacity_zero`) and the new estimate (credits and IDR); the run MUST record `imageEngine` (served), `imageEngineRequested` and `imageEngineFallbackFrom`; all later operations of the run MUST use the switched engine.
- **FR-042**: Without consent or without an eligible engine, the run MUST keep waiting with visible status for at most 180 seconds in total per operation and then end `failed` with code `IMAGE_QUOTA_EXHAUSTED`, refunding the unused reservation.

**Image safety**

- **FR-043**: Every output from an engine whose built-in content filter is `no` or `unverified` (FLUX engines, MAI) MUST be analyzed by image Content Safety before storage or display, including drafts, refines, finals and streamed partial frames; the provider base behavior MUST enforce this so no adapter can bypass it.
- **FR-044**: For these engines, the scene prompt MUST be screened by text moderation and the `jr-id-terms` and `jr-brand-banned` blocklists before the call (fail closed).
- **FR-045**: Content Safety results MUST be interpreted per the constitution: worst category severity 0 passes; 2 stores the output with a `needs_review` flag shown to the user and passed to callers so export requires a human confirmation; 4 or above discards the output (never stored or shown) and records a safety event.
- **FR-046**: A block by an engine's built-in filter (prompt or output) or a Content Safety discard MUST trigger at most one automatic retry with a safer scene instruction for that operation (counts as a refine loop for callers); a second block MUST end the run `blocked` with `guardrail.blocked` (stage G4, category) and a full refund per 001. The system MUST never loop to work around a filter.
- **FR-047**: Content Safety errors or timeouts MUST fail closed: discard the output, retry the analysis once, then fail the run with `IMAGE_SAFETY_UNAVAILABLE` and refund the unused reservation.
- **FR-048**: Every safety decision (engine, stage, categories, severities, action) MUST be recorded on the generation record and, for flags and discards, as an audit entry, without storing discarded image bytes.
- **FR-049**: An engine's built-in filter status MUST be configuration; changing MAI to verified requires recording the verification (date and evidence) in configuration.

**Provenance, storage and records**

- **FR-050**: Raw outputs MUST be stored unmodified in the tenant's `raw-generations` location (per-tenant prefix) under the run, preserving any C2PA manifest; working copies MUST carry the IPTC `DigitalSourceType` trained algorithmic media marker.
- **FR-051**: Each generation MUST have a record with: generation id, tenant, run, engine id, model and version, provider, deployment, region, operation, stage, quality, requested and delivered sizes, reference count and roles, masked flag, fallback source, safety result, C2PA manifest presence, raw and working references, timing, usage and cost. The record MUST be tenant-partitioned and retrievable only by the owning tenant.
- **FR-052**: The system MUST provide a provenance summary per generation (engine, model version, deployment, region, C2PA presence, safety result, raw reference) in a frozen schema that later features copy onto the asset record, so every final asset records its engine.
- **FR-053**: Reading generation images MUST use the 001 per-file short-lived read links issued after a tenant check.

**Usage, cost and telemetry**

- **FR-054**: Every completed operation, including ones whose output was discarded, MUST write a usage entry to the tenant's usage ledger with run, generation, engine, operation, quality, size, provider units (input and output tokens, image count or megapixels), USD cost computed from the price table, Content Safety calls and credits charged.
- **FR-055**: The run's result MUST include actual image cost (USD and IDR) and the estimate so later dashboards can compare them.
- **FR-056**: Every image operation MUST emit a trace span with `image.model`, `image.engine_id`, `image.provider`, `image.deployment`, `image.region`, `image.operation`, `image.quality`, `image.size_requested`, `image.size_delivered`, `image.reference_count`, `image.masked`, `image.fallback_from`, `image.cost_usd_est`, `image.cost_usd`, `image.throttled`, `image.safety_action`, provider usage attributes when available, and `jagarupa.tenant`, `jagarupa.run`, `jagarupa.engine`. Traces MUST NOT contain prompt text, image bytes, URLs with tokens or personal data.

**Engine probe**

- **FR-057**: The system MUST provide an engine probe run kind that renders one image with a chosen engine from a fixed catalog of text-free, people-free probe scenes (no free prompt), at draft quality and a chosen supported ratio, through the full path (admission, credits, fair queue, pacer, safety, storage, usage, events), and returns the working image reference, cost and safety result.
- **FR-058**: The tenant owner MUST be able to start an engine probe from the engine settings screen; demo sessions may start probes (a run start is already on the demo allowlist).

**Parity**

- **FR-059**: The system MUST provide an operator-run parity measurement on dev that runs the three S11 briefs across every enabled engine within a configured image budget and writes a report (per engine: runs completed, p50 and p95 latency, units and USD per image by quality and size, throttling count, Content Safety outcomes, and, when supplied by the campaign workflow, Guardian and Slop first-pass rates and product fidelity pass rate).
- **FR-060**: A reviewed parity report MUST be loadable as configuration that sets each engine's parity status and measured prices; engines failing the bar (Guardian pass rate more than 20 points below the default engine or p50 above 60 seconds) MUST be hidden for every tenant.

**Contracts and tests**

- **FR-061**: The capability schema, catalog and estimate API responses, the new event payloads (`image.engine_switched`, `image.partial`, `image.generated`), the generation record, the provenance summary and the parity report MUST be frozen contracts; event types MUST extend the 001 event schema additively.
- **FR-062**: Pull-request CI MUST, without cloud access, validate every adapter's capabilities against the schema, validate the catalog and estimate responses and new event examples, run the size planning table tests, and fail if any engine with a `no` or `unverified` built-in filter can return an image without a Content Safety decision.
- **FR-063**: Cross-tenant negative tests MUST prove tenant A cannot read tenant B's generation records, raw or working images, usage entries or estimates, and cannot pass a tenant id to any engine operation.
- **FR-064**: Real-Azure verification MUST run one generate per enabled engine against dev on manual dispatch (not on every merge) and the merge happy path MUST use at most one image operation.

**Documentation**

- **FR-065**: Architecture, AI integration and deployment docs MUST be updated to describe the engine layer, settings, pacing, fallback, safety path, telemetry attributes and parity process, and the 001 engine configuration ids MUST be aligned with the 002 engine ids.

### Key Entities *(include if feature involves data)*

- **Engine** (configuration): id, provider, deployment, resource and region, labels and badges, offering flag, preview, credit multiplier, prices, rate, concurrency, quality mapping, built-in filter status, parity status.
- **Engine capabilities**: frozen description of what an engine supports (FR-002).
- **Engine catalog entry** (per tenant view): engine plus allowed, default, availability, parity status and estimate.
- **Render plan**: target ratios and sizes, counts per stage, iteration cap, stage qualities; produced by callers, priced and executed here.
- **Cost estimate**: credits, IDR, USD, approximation flag, price table version, per engine.
- **Tenant image settings**: default engine, allowed engines (001) plus auto-fallback consent (new).
- **Run image fields**: requested engine, served engine, fallback source, fallback consent, estimate, actual image cost.
- **Generation**: one generate or edit operation with request, delivered images (raw and working references), safety result, provenance, usage and cost; belongs to one run and one tenant.
- **Provenance summary**: the per-generation subset copied onto asset records by later features.
- **Image usage entry** (usage ledger): provider units, USD, Content Safety calls and credits per operation.
- **Parity report**: per engine measured quality, latency, cost, throttling and safety; reviewed and loaded as configuration.
- **Safety event**: engine, stage, categories, severities and action for flagged or discarded outputs.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: The owner sees every selectable engine with label, badges and a Rupiah estimate within 1 second of opening the create screen, and estimates update within 1 second of changing channels.
- **SC-002**: 100% of runs that produce images record requested engine, served engine and a pre-start estimate; 100% of runs whose served engine differs from the requested one show exactly one visible switch notice.
- **SC-003**: 100% of outputs from engines without a verified built-in filter have a safety decision recorded before they are stored or shown; zero images with severity 4 or above are ever stored or displayed.
- **SC-004**: In a burst of 12 image operations within one minute against one engine, no rolling 60 second window exceeds the configured engine rate, and no operation fails solely because of throttling while an eligible, consented fallback exists.
- **SC-005**: When runs from several tenants wait for the same engine, each waiting tenant receives a slot within 3 grants of becoming eligible.
- **SC-006**: Zero image requests at `high` quality are made, verified over all traces of a test day.
- **SC-007**: 100% of completed image operations have a usage entry with provider units and USD cost; after parity prices are loaded, the pre-run IDR estimate is within 30% of the recorded actual image cost for at least 80% of runs.
- **SC-008**: Before parity measurement, the estimate for `gpt-image-2` with the UMKM default plan (2 `low` drafts, 1 `medium` final, iteration cap 2) is within 10% of the doc 22 per-run image cost (about USD 0.094, IDR 1,690), keeping the run near the USD 0.14 target.
- **SC-009**: Delivered working images match the exact target size for 100% of the doc 09 generation plan ratios on every enabled engine.
- **SC-010**: Enabling an optional engine (for example FLUX.1-Kontext-pro) requires only its deployment flag and configuration entry, with no change to calling workflow code.
- **SC-011**: Cross-tenant tests show zero reads of another tenant's generations, images, usage or estimates.
- **SC-012**: The parity measurement completes for each enabled engine within the configured image budget (at most 3 briefs per engine) in under 45 minutes of operator time.

## Assumptions

- Feature 002 provisioned the image deployments, app settings, Content Safety access and `raw-generations`; `gpt-image-2.5-flare` availability in East US 2 is unverified and that engine simply stays out of the catalog if not deployed.
- The api runs as a single replica (002), so per-engine pacing, concurrency and wait queues live in memory; a restart resets them and 001 fails in-flight runs with a refund.
- Callers (006 and later) own the render plan, prompts from validated shot specs, reference selection, composite-back and the final-asset Content Safety check (G7); this layer never builds prompts from free text.
- Seeded prices are estimates from doc 22 section 3.3 (token counts and MAI output tokens unverified) until the parity report replaces them; the UI labels unmeasured estimates as approximations.
- Credit values per stage quality and engine credit multipliers are configuration defaults proposed in the plan; business pricing may change them without code changes.
- Reference images passed by callers are library assets already screened at ingest (003); this layer does not re-screen inputs.
- `gpt-image-2` transparent background is unverified; cutouts always come from segmentation (003), never from an engine.
- Raw generations, working copies and generation records are retained with the run's tenant data under the platform retention of 001 and 002; partial frames are deleted when their operation ends; deletion of runs and tenants is owned by later features.
- Engine probe scenes are text-free and people-free so they are safe for demo tenants and cheap (one draft-quality image).
- The Studio create screen itself (brief form, SKU, channels) is delivered by 006; this feature delivers the engine selector component and the seller settings screen, and the engine probe gives an independent path to exercise the layer before 006.

## Out of Scope

- Workflow orchestration, Art Director shot specs, Guardian and Slop Detector loops, deciding when to edit versus composite (feature 006).
- Composite-back of original product pixels, Composer text and logo rendering, channel export and final-asset Content Safety (features 006 and 009).
- Plans, pricing pages and payment for credits; brand health dashboards showing estimate versus actual (later features).
- New model deployments, quota requests and infrastructure changes (feature 002 and operations).
- Re-signing composed assets with C2PA (pilot only).
- Showing engines outside Microsoft Foundry.
