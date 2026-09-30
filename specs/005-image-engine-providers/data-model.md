# Data Model: Image Engine Providers

Extends the 001 data model (Cosmos database `jr`, Indonesia Central). No new container: 002 fixed the list. All tenant-owned documents carry `tenantId` from `TenantContext`. Timestamps ISO 8601 UTC; ids ULIDs with prefixes.

## Tenant settings (extends 001 `tenants`, `type: "tenant"`)

| Field | Type | Rules |
|---|---|---|
| `settings.imageEngineDefault` | string | 001; must be in `imageEnginesAllowed`; engine id from the 002 list |
| `settings.imageEnginesAllowed` | string[] | 001; subset of the offering (FR-003), no preview engine while previews are off, no engine hidden by parity |
| `settings.imageAutoFallback` | bool | new; default from `platform.yaml images.autoFallbackDefault` (`true`) when unset; owner-only change |

Effective values (computed, not stored): `effectiveDefault` = stored default if offered and available, else `IMAGE_MODEL_DEFAULT`; `settingsNotice` = `engine_default_unavailable` or `engine_allowed_unavailable` when stored values reference engines no longer offered.

## Run image block (extends 001 `runs`, `type: "run"`)

Added only for run kinds that produce images (`image_probe` here; `campaign` in 006).

| Field | Type | Rules |
|---|---|---|
| `image.requestedEngine` | string | from input or effective default; validated at admission |
| `image.servedEngine` | string | equals requested until a fallback switch; sticky afterwards |
| `image.fallbackFrom` | string or null | engine switched away from (first switch) |
| `image.allowFallback` | bool | from input or tenant setting; effective only when `IMAGE_AUTO_FALLBACK=true` |
| `image.plan` | `RenderPlanSummary` | targets (ratio, width, height), counts per stage, iteration cap, expected refines, qualities |
| `image.estimate` | `CostEstimate` | at admission, requested engine |
| `image.actual` | `{usd, idr, credits, operations, discarded}` | at settlement |
| `image.switches` | `{from, to, reason, at}[]` | at most one entry per run (sticky) |

Credits: `credits.estimated` (001) = run kind base price + image credits (max plan). Settle amount = base + `actual.credits` capped at `reserved`.

## Image generation (`runs`, `type: "image_generation"`, `id: "g-<ulid>"`)

Schema: [contracts/image-generation.v1.schema.json](contracts/image-generation.v1.schema.json).

| Field | Type | Rules |
|---|---|---|
| `tenantId`, `runId` | string | partition, owning run |
| `operation` | enum `generate`, `edit` | |
| `stage` | enum `draft`, `refine`, `final`, `probe` | `probe` only for `image_probe` |
| `engineId`, `provider`, `model`, `modelVersion`, `deployment`, `resource`, `region` | string | from catalog at call time |
| `quality` | enum `low`, `medium`, `fixed` | from the quality policy; guard refuses above ceiling (`high` never) |
| `target` | `{width, height, ratio}` | caller target |
| `requested` | `{width, height}` | from `plan_size` |
| `delivered` | `{width, height}` | actual raw size; `sizeMismatch` bool |
| `fit` | `{method: crop or scale or crop_scale, upscalePct, soft}` | soft when upscale > 15% |
| `references` | `{count, roles[], dropped}` | roles from `product_cutout`, `style`, `mascot`, `scene`; `logo` refused |
| `masked` | bool | |
| `fallbackFrom` | string or null | engine that could not serve |
| `attempts` | int | 1 to 3 (throttle retries excluded from safety retries) |
| `waitMs`, `renderMs` | int | |
| `safety` | `{required, action, worst, categories{Hate, SelfHarm, Sexual, Violence}, source}` | `action` in `pass`, `needs_review`, `discarded`, `not_required`; `source` in `content_safety`, `builtin_filter` |
| `provenance` | `ImageProvenance` | [contracts/image-provenance.v1.schema.json](contracts/image-provenance.v1.schema.json) |
| `raw`, `working` | `{container, blob}` or null | null when discarded |
| `partials` | int | frames forwarded (blobs deleted at end) |
| `usage` | `{inputTextTokens, inputImageTokens, outputTokens, megapixels, images, source}` | `source` in `provider`, `computed`, `estimated` |
| `costUsd`, `credits` | number | actual, from pricing |
| `status` | enum `pending`, `succeeded`, `discarded`, `failed` | |
| `error` | `{code}` or null | |
| `createdAt`, `endedAt` | | |

State: `pending -> succeeded | discarded | failed`. Discarded and failed keep usage (cost was incurred) but no image refs.

## Image usage entry (`usage_ledger`, `type: "image_usage"`, `id: "iu-<ulid>"`)

`{tenantId, runId, generationId, engineId, operation, quality, requested, units: {inputTextTokens, inputImageTokens, outputTokens, megapixels, images}, contentSafetyCalls, costUsd, credits, priceTableVersion, createdAt}`. Append-only; not part of the 001 balance invariant (credits move only through 001 `reserve` and `settle`).

## Safety audit entries (`audit`)

Actions `image.safety_flagged` (severity 2) and `image.safety_discarded` (>= 4 or built-in block) with `{runId, generationId, engineId, stage, categories}`; `settings.updated` now includes `imageAutoFallback`.

## In-memory state (api, single replica)

- `EngineGate` per engine: `{rpm, effectiveRpm, concurrency, bucket, startLog[], pausedUntil, waiters (vft-ordered), lastVft[tenant], throttleLog[]}`.
- `Waiter`: `{runId, tenantId, weight, vft, enqueuedAt, position}` (weight equal for every tenant).
Not persisted; a restart fails in-flight runs through 001 recovery.

## Configuration data (not in Cosmos)

- `config/image_engines.yaml`: per engine `{id, provider, endpointKind, deploymentSetting (key in IMAGE_DEPLOYMENTS), resource (eus2 or eus), region, model, version, preview, labelKey, speedBadge (fast, standard, slow), capabilityBadges[], offeredByDefault (bool), creditMultiplier, rpmDefault, concurrency, qualityMap, builtinFilter {status: yes|no|unverified, verifiedAt, evidence}, capabilities (ImageCapabilities v1 fields), requestStyle}`. Ids: `gpt-image-2`, `gpt-image-2.5-flare`, `flux-2-pro`, `flux-1-kontext-pro`, `gpt-image-1-mini`, `gpt-image-1.5`, `mai-image-2.6-flash`.
- `config/image_pricing.yaml`: `{priceTableVersion, fxIdrPerUsd: 17900, idrRounding: 10, contentSafetyPerImageUsd: 0.00075, creditsPerQuality: {low: 0.5, medium: 1, fixed: 1}, engines: {<id>: {tokenMeters?, outputTokensPerMP?, inputTokensPerRefMP?, perImage?, perMP?, approximate}}}`.
- `config/image_parity.yaml`: `{reportId, measuredAt, engines: {<id>: {status: measured|below_bar|unmeasured, hidden, p50Ms, p95Ms, guardianPassRate?, measuredPrices?}}}` (validated against [contracts/engine-parity-report.v1.schema.json](contracts/engine-parity-report.v1.schema.json) summary section).
- `config/image_probe_scenes.yaml`: `{id, labelKey, prompt, ratios[]}`: `meja-kayu-pagi` (wooden table near a window, morning light), `kain-batik-polos` (plain batik-textured fabric backdrop, no people), `dapur-bersih` (clean kitchen counter, empty), all text-free and people-free.
- `config/platform.yaml` addition (001 file, no tier keys): `images: {quality: {draft: low, refine: medium, final: medium}, iterationCap: 2, expectedRefines: 0.5, autoFallbackDefault: true}}`, one policy for every tenant (research R4).
- App settings (002, read-only here): `IMAGE_MODELS_ENABLED`, `IMAGE_MODEL_DEFAULT`, `IMAGE_MODELS_ALLOWED_UMKM` (single allowlist), `IMAGE_MODEL_FALLBACK_ORDER`, `IMAGE_ALLOW_PREVIEW_MODELS`, `IMAGE_AUTO_FALLBACK`, `IMAGE_DEPLOYMENTS`, `IMAGE_ENDPOINTS`, `IMAGE_RATE_LIMITS_RPM`, `AZURE_CONTENT_SAFETY_ENDPOINT`, `CONTENT_SAFETY_BLOCKLISTS`.

## Value objects (api, pydantic; shapes in contracts)

- `ImageCapabilities` v1: [contracts/image-capabilities.v1.schema.json](contracts/image-capabilities.v1.schema.json).
- `RenderPlan`: `{targets: [{ratio, width, height, genRequest?}], drafts, finals, refineCap, expectedRefines, needs: {edit, mask, maxRefs}}` (callers build it; the probe builds `{1 target, drafts: 1}`).
- `ImageOp`: `{runId, stage, operation, prompt, target, references: [{role, blobRef}], mask?, maskOptional, seed?}`.
- `CostEstimate`: `{engineId, credits, idr, usd, approximate, priceTableVersion}`.
- `ImageResult` (returned by `ImageService.render`): `{generationId, engineId, workingRef, rawRef, safety, provenance, capabilities, droppedReferences}`.
