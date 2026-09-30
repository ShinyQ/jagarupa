# Research: Image Engine Providers

All Technical Context items are resolved; no NEEDS CLARIFICATION remains. Sources: `docs/research/technical/22-model-selection.md` (sections 3 to 5), `10-foundry-image-models.md`, `13-guardrails-and-safety.md`, `18-risks-and-spikes.md` (R02, R23 to R26, S1, S10, S11), `docs/research/business/09-channel-image-specs.md` section 7, `05-business-model-and-value.md` (A1 FX), specs 001 to 004.

## R1. Provider protocol and the safe wrapper

- **Decision**: `ImageProvider` is a `typing.Protocol` with `capabilities() -> ImageCapabilities`, `plan_size(target_w, target_h, gen_request=None) -> SizePlan`, `estimate_cost(op: PlannedOp) -> CostEstimate`, `generate(req) -> AsyncIterator[ImageEvent]`, `edit(req) -> AsyncIterator[ImageEvent]` (doc 22 section 4.2, extended with a `SizePlan` that carries the post-processing and `ImageEvent.usage`). `providers/registry.py` builds one adapter per enabled engine from config and app settings and ALWAYS wraps it in `SafeProvider` (`providers/safe.py`), which, for `builtin_content_filter in {no, unverified}`, screens the prompt before the call and analyzes every emitted image (partial and final) before yielding it. Adapters are private to the package; only `ImageService` gets providers from the registry.
- **Rationale**: R24 mitigation says "enforce in the provider base class"; wrapping at registry construction makes a bypass impossible and testable (a contract test iterates the registry and asserts the wrapper for every non-verified engine).
- **Alternatives**: abstract base class with a template method (adapters could still override); safety in `ImageService` only (a future caller of the registry could skip it).

## R2. Adapter surfaces

- **Decision**:
  - `aoai`: `openai.AsyncOpenAI(base_url=IMAGE_ENDPOINTS[engine] (v1 surface), api_key=<bearer token provider>)` with `azure_identity.aio` `DefaultAzureCredential` scope `https://cognitiveservices.azure.com/.default`; `images.generate(model=<deployment>, prompt, size="WxH", quality, n=1, output_format="png", stream=<caps.streaming_partials>, partial_images=<config, default 2>)`, `images.edit(image=[...], mask=..., same params)`. Usage from `response.usage` (input text, input image, output tokens).
  - `bfl`: `httpx.AsyncClient` `POST {endpoint}/providers/blackforestlabs/v1/flux-2-pro?api-version=preview` JSON `{prompt, width, height, output_format: "png", seed?, input_image, input_image_2..8 (base64)}`; accepts base64 or URL results and a polling result URL if returned (poll every 1 s up to the 120 s timeout); URLs are downloaded inside the adapter and never persisted. Kontext uses the Images API surface on `services.ai.azure.com` through the same `aoai` adapter class with `api-version=preview` when configured (`endpointKind` per engine in config), else the BFL route. Usage = megapixels computed from delivered size plus reference megapixels.
  - `mai`: `POST {endpoint}/mai/v1/images/generations` JSON `{model: <deployment>, prompt, width, height}`; edits multipart `/mai/v1/images/edits` with up to 5 images. Usage from response when present, else recorded as `unverified` with estimated tokens.
- **Rationale**: matches doc 22 section 4.2 and the 002 `endpointKind` field; one HTTP client per resource, keyless.
- **Alternatives**: Responses API image tool (less deterministic per step, doc 10); separate SDKs per vendor (none official for BFL/MAI on Foundry).
- **Verification (S1)**: exact BFL request fields and response shape, MAI arbitrary integer sizes, flare region and parameters are UNVERIFIED; adapters keep these in config (`request_style` per engine) so the day-0 spike only edits YAML.

## R3. Engine catalog and ids

- **Decision**: rewrite `config/image_engines.yaml` (created in 001) using the 002 engine ids (`gpt-image-2`, `gpt-image-2.5-flare`, `flux-2-pro`, `flux-1-kontext-pro`, `gpt-image-1-mini`, `gpt-image-1.5`, `mai-image-2.6-flash`), adding provider, `endpointKind`, capabilities (doc 22 section 3.2), label and badge keys, credit multiplier, rate and concurrency defaults, quality mapping, `builtinFilter` with verification evidence field. Offering = `IMAGE_MODELS_ENABLED` ∩ config ∩ `IMAGE_MODELS_ALLOWED_UMKM` (the single allowlist, `*` = all enabled) ∩ preview gate ∩ not hidden by parity. Availability `no_quota` comes from a startup check of deployment capacity recorded by the 002 preprovision hook output (`IMAGE_RATE_LIMITS_RPM` value 0 means no quota).
- **Rationale**: 001 used display names as ids ("FLUX.2-pro"), which conflicts with 002's app settings; 002 is the deployment source of truth, so 005 aligns 001's config and settings validation to it (demo tenants already store `gpt-image-2`, unaffected).
- **Alternatives**: keep 001 ids and map (two vocabularies, bug-prone).

## R4. Quality policy as data (single policy)

- **Decision**: `config/platform.yaml` (001, no tier keys) gains an `images` block, one policy for every tenant: `{quality: {draft: low, refine: medium, final: medium}, iterationCap: 2, expectedRefines: 0.5, autoFallbackDefault: true}`. `quality.resolve(stage)` returns the level; `quality.guard()` raises `IMAGE_QUALITY_CEILING` if a caller asks above `medium` (`high` is never requested). Engine mapping: AOAI `low|medium` direct; flare same names (its `high`, `xhigh`, `max` never used); FLUX and MAI single level (`fixed`), Kontext single level.
- **Rationale**: constitution III and IX; the 0.5 expected refine count with cap 2 reproduces doc 22 section 3.4 (image USD about 0.094 for `gpt-image-2`).
- **Alternatives**: quality chosen by callers freely (breaks the "never high" guarantee); per-tier policy (removed with the enterprise tier by the 2026-09-30 descope).

## R5. Size planning

- **Decision**: `sizing.plan(caps, target, gen_request)`:
  - `multiple_of_16`: use `gen_request` from the channel pack when given (doc 09 table), else round each edge up to a multiple of 16; if pixels below the minimum (655,360) scale both edges up proportionally then round; if aspect above `max_aspect` (3.0) generate at the max aspect with the target's long edge and center-crop; if above max pixels or long edge 3,840, scale down proportionally. Post: center crop to target (2 to 8 px typical).
  - `fixed`: choose among `fixed_sizes` the one with the closest aspect; scale to cover the target, center-crop.
  - `pixel_budget`: request the exact target when `min_edge <= edges` and `w*h <= max_pixels` (MAI native 1080x1920); else largest same-aspect size within budget; scale to the target.
  - `fit()` returns the working copy at the exact target with LANCZOS; `upscale_pct` recorded and `soft` flagged above 15%.
- **Rationale**: FR-024 to FR-027, doc 10 "channel sizes" rules; deterministic and table-testable.
- **Alternatives**: `size="auto"` (non multiple-of-16 edges, doc 10 warns against it).

## R6. Pricing, estimate and credits

- **Decision**: `config/image_pricing.yaml` holds per engine either `tokenMeters` (USD per 1M: text in, image in, cached image in, image out) plus `outputTokensPerMP` per quality and `inputTokensPerRefMP`, or `perImage`/`perMP` (`firstMP`, `extraMP`, `refMP`), plus `contentSafetyPerImage` (USD 0.00075) and `fxIdrPerUsd: 17900`, `priceTableVersion`. Seeds: `gpt-image-2` and 2.5 variants 30.00 image out, 8.00 image in, 5.00 text in, output tokens tuned so 1 MP square gives low 0.0055, medium 0.053; FLUX.2-pro 0.03 first MP + 0.015 extra + 0.015 ref MP; Kontext 0.04 flat; MAI Flash 19.00 out, 2.50 image in, 1.75 text in with estimated 2,000 output tokens per MP (marked `approximate`). Estimate = typical plan (drafts + finals + expected refines) for IDR display; credits = maximum plan (refines at cap). Credits per operation: `low 0.5`, `medium 1` times engine multiplier (`gpt-image-2` 1.0, flare 1.0, `flux-2-pro` 1.5, Kontext 1.5, MAI 1.0, mini 0.5, 1.5 1.0), rounded up per run. IDR rounded up to Rp10. Parity report prices override seeds per engine and clear `approximate`.
- **Actual cost**: AOAI from `usage` tokens times meters; FLUX from delivered and reference megapixels; MAI from `usage` when present. Actual credits = completed operations priced by the serving engine, capped at reservation.
- **Rationale**: FR-016 to FR-020; clarification Q1; doc 22 section 4.5 "static price table in code seeded from 3.3".
- **Alternatives**: live Retail Prices API calls (latency, no per-image token counts).

## R7. Pacer, concurrency and weighted-fair waiters

- **Decision**: per engine `EngineGate` with a token bucket (capacity 1, refill `rpm/60` per second so at most `rpm` starts in any 60 s window; a sliding log of start times double-checks the window), an `asyncio.Semaphore(concurrency)` (default 2, R02), and a waiter set ordered by virtual finish time `vft = max(now_v, last_vft[tenant]) + 1/weight` (start-time fair queuing with equal weight 1 for every tenant). Grants go to the smallest `vft`; within a tenant FIFO. On 429 the gate sets `paused_until = now + retry_after + jitter(0..1 s)` for all waiters; after 3 throttles in 2 minutes the effective rpm drops to the observed rate for 5 minutes. Waiters emit `status.waiting_quota {position, resource: engineId}` on enqueue and on position change (debounced 5 s).
- **Rationale**: FR-034 to FR-038, SC-004, SC-005 (with equal weights a waiting tenant gets a slot within 3 grants of becoming eligible when at most 3 tenants wait). In-memory is valid with one api replica (002).
- **Alternatives**: Redis-based limiter (not provisioned; unnecessary at one replica); FIFO (starvation by bursty tenants).

## R8. Retry, wait budget and fallback

- **Decision**: per operation `WaitBudget(45 s)`: 429 retried at most 2 times honoring `retry-after`/`retry-after-ms`; 5xx/timeout retried once (timeout 120 s per attempt, not counted in the 45 s budget which measures waiting, not rendering). When the budget is exhausted or a second 5xx/timeout occurs: if `IMAGE_AUTO_FALLBACK` and `run.image.allowFallback`, `fallback.next()` walks `IMAGE_MODEL_FALLBACK_ORDER` from the current engine and picks the first engine that is allowed for the tenant, available, not preview-gated, supports required capabilities (`needs: {edit, mask, refs>=n}` from the op, optional flags honored) and whose remaining-plan credits fit `reserved - consumed`; the switch is sticky for the run (`run.image.servedEngine`). Otherwise keep waiting with status until 180 s total for that operation, then fail `IMAGE_QUOTA_EXHAUSTED` (refund unused). Engines with `no_quota` are skipped with reason `capacity_zero`.
- **Rationale**: clarifications Q2 and Q5; doc 22 4.1 and 4.5; doc 13 section 6 (429 not a refine loop).
- **Alternatives**: automatic switch without consent (violates IX visibility and user choice).

## R9. Safety path

- **Decision**: `images/safety.py`:
  - Prompt screen (FLUX/MAI only): Content Safety `text:analyze` with blocklists `jr-id-terms,jr-brand-banned` (`CONTENT_SAFETY_BLOCKLISTS`), fail closed; severity >= 4 or blocklist hit blocks the operation (treated as a built-in-filter block for the retry rule).
  - Image analysis: shared `guardrails/image_safety.py` client (moved from 003's library pipeline) on a JPEG copy at most 4 MB and at most 2048 px long edge; worst severity 0 pass, 2 `needs_review` (stored, flag on generation and in `image.generated` event), >= 4 discard (bytes dropped in memory, never written), audit `image.safety_discarded`.
  - Built-in filter errors from AOAI (`contentFilter`, `content_policy_violation`) map to the same discard path.
  - Retry rule: first block in the run triggers one retry with the configured safer suffix ("safe, family-friendly, adults only, no people if unsure"); second block ends the run `blocked` with `guardrail.blocked {stage: G4, reasonCode: image_output_blocked, category}` and 001 full refund. Partial frames of a later-blocked operation are deleted from Blob.
  - Content Safety error or timeout (10 s): retry analysis once, then fail `IMAGE_SAFETY_UNAVAILABLE`.
- **Rationale**: constitution V thresholds (overrides doc 13's ">= 2 reject"), doc 13 section 6, R24, clarification Q3.
- **Alternatives**: analyzing only finals (violates "every output incl. drafts").

## R10. Provenance and storage

- **Decision**: raw bytes written unmodified to `raw-generations` (`runs/<runId>/<genId>.png|jpg`); `provenance.c2pa_present(bytes)` detects a manifest (PNG `caBX` chunk or JPEG APP11 JUMBF `c2pa` label) without parsing it; fitted working copy saved as PNG with XMP `Iptc4xmpExt:DigitalSourceType = http://cv.iptc.org/newscodes/digitalsourcetype/trainedAlgorithmicMedia` (PNG iTXt `XML:com.adobe.xmp`) and an `AI generated` description. Partials under `runs/<runId>/partials/<genId>-<n>.png`, deleted when the operation ends (kept only the final). The provenance summary (`image-provenance.v1`) is embedded in the generation doc and returned to callers.
- **Rationale**: doc 10 C2PA options 1 and 2 (re-sign is pilot-only); FR-050 to FR-052.
- **Alternatives**: `c2pa-python` verification (needs trust lists; out of hackathon scope).

## R11. Records and usage ledger

- **Decision**: `image_generation` docs in `runs` (`id: g-<ulid>`, HPK `/tenantId`, `/id`), queried by `runId` within the tenant partition. Run doc gains `image: {requestedEngine, servedEngine, fallbackFrom, allowFallback, estimate, actual, renderPlanSummary}`. `usage_ledger` gains `type: image_usage` (`iu-<ulid>`) entries: units, USD, CS calls, credits; credit entries stay 001-owned (`reserve`, `settle`) and the settle amount comes from `pricing.actual_credits(run)`.
- **Rationale**: 002 fixed the container list (no new container); tenant-first keys (constitution II).
- **Alternatives**: a new `generations` container (would need a 002 infra change).

## R12. API surface

- **Decision**: `GET /api/v1/image-engines` (extended `ImageEngine` with badges, availability, parity, estimate for the default plan), `POST /api/v1/image-engines/estimate` (body `RenderPlanInput`: targets with ratio and size, draft/final counts; refines derived from `platform.yaml` `images`), `GET /api/v1/image-engines/probe-scenes`, `GET /api/v1/runs/{runId}/generations`, `GET /api/v1/generations/{generationId}/link?variant=raw|fit`, `PATCH /api/v1/tenant/settings` (adds `imageAutoFallback`; owner only), `POST /api/v1/runs` with `kind: image_probe` input `{engineId, sceneId, ratio}`; image-producing kinds accept `imageEngine` and `allowFallback` in their input (validated by `ImageService.resolve_engine`). Demo allowlist adds `POST /api/v1/image-engines/estimate`.
- **Rationale**: FR-006 to FR-009, FR-057; Server Actions consume all of them (no new Route Handler).

## R13. Telemetry

- **Decision**: spans `jr.image.generate|edit` (child `jr.image.wait`, `jr.image.safety`, `jr.image.store`) with attributes from doc 22 section 4.5 plus `image.cost_usd`, `image.safety_action`, `image.stage`, `image.attempt`, `gen_ai.usage.input_tokens|output_tokens` when present, and `jagarupa.tenant|run|engine|cost_usd`. A redaction test asserts no attribute contains prompt text, base64 or URLs with `sig=`.
- **Rationale**: FR-056, constitution X.

## R14. Parity harness (S11)

- **Decision**: `uv run python -m scripts.engine_parity --engines gpt-image-2,flux-2-pro --budget 12` runs the three S11 briefs (UMKM keripik 1:1 and 9:16, UMKM sambal 4:5) through `ImageService` with fixed shot-spec prompts and library references from the demo tenant `t-umkm-busari`, records per engine latency p50/p95, units, USD per image by quality and size, 429 count, CS outcomes, and optional Guardian/Slop/fidelity metrics read from a JSON file produced by 006 when available; writes `parity-report.<date>.json` (schema `engine-parity-report.v1`). An operator reviews it and updates `config/image_parity.yaml` in a PR; the bar (Guardian pass rate more than 20 points below default or p50 above 60 s) sets `status: below_bar` with `hidden: true` (hidden for every tenant; no enterprise opt-in).
- **Rationale**: doc 18 S11, clarification Q4; review-as-PR keeps changes auditable (III).

## R15. Web components

- **Decision**: `EnginePicker` (Radix `RadioGroup` as cards on mobile, `Select` with rich items on desktop widths of the same seller PWA) fed by `getEngineCatalog()` and `estimateRenderPlan()` Server Actions, debounced 300 ms on plan change; badges are text chips (`Cepat`, `Edit presisi`, `Referensi produk (8)`, `Preview`, `Perkiraan`); IDR via 001 `formatRupiah`; `FallbackToggle` (`Switch`) pre-filled from settings; tooltip explains composite-in-code. The settings page reuses `components/tenancy/settings-form` patterns. Timeline renderers for the three new events plug into the 001 run timeline registry.
- **Rationale**: FR-014, FR-015; Fluent 2 pure flat; no new dependency.

## R16. Live verification and quota safety

- **Decision**: `.github/workflows/engines-live.yml` (manual dispatch only) runs `tests/live/test_engines_live.py`: one 1088x1088 draft per enabled engine via an `image_probe` run on a dev test tenant whose owner allowed every engine in the dev allowlist (operators set `IMAGE_MODELS_ALLOWED_UMKM=*` on dev before dispatch), asserting record, usage, safety decision for FLUX/MAI and SSE events. The merge e2e from 002 is unchanged by this feature (its self-test run uses no image operation); later features keep it at most one image operation.
- **Rationale**: FR-064, constitution XIII (quota-safe).
