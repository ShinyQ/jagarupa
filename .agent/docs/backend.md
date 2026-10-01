# Api Service (FastAPI)

Last updated: 2026-09-30 (feature 013 health slice)

`services/api/` is the internal JagaRupa api. Browsers never reach it; the Next.js web tier calls it through `internalFetch` with a verified caller token. See also `services/api/README.md`.

## 1. Layout (vertical slices)

| Path | Responsibility |
| --- | --- |
| `main.py` | `create_app()`: lifespan (telemetry, `Services.from_cosmos`, restart recovery), request-id middleware, error handlers, `/health` and `/api/v1` routers. `/docs` only outside production. |
| `app/services.py` | Composition root: Cosmos repositories plus tenancy, credits, queue, gate and run services. Tests pass in-process doubles of the same repository protocols; there is no runtime mock mode. |
| `app/core/` | `config.py` (pydantic settings and model guardrails), `caller_auth.py` (web caller token verification), `errors.py` (stable error codes and envelope), `ids.py`, `telemetry.py` (OTel spans with `jagarupa.*` attributes only) |
| `app/tenancy/` | `context.py` (`TenantContext` dependency, demo write allowlist), `models.py`, `repository.py`, `service.py` (identity resolve, allowlist provisioning, demo seeding, settings), `allowlist.py`, `audit.py`, `blob_paths.py` |
| `app/runs/` | `models.py`, `service.py` (admission, execution, cancel), `events.py` (event store), `sse.py`, `registry.py` (in-process job registry), `recovery.py`, `repository.py`, `kinds/` (`base.py` protocol, `self_test.py`) |
| `app/credits/` | `ledger.py` (grant, reserve, settle, refund, adjust), `repository.py`, `pricing.py` (plan and price config) |
| `app/queue/fair_queue.py` | Weighted fair queue across tenants |
| `app/library/` | Smart Asset Library (feature 003): `models.py` (LibraryAsset v1, views), `ports.py` (repository, blob, search and AI protocols, `LibraryDeps`), `config.py` (`config/library.yaml`), `repository.py` (Cosmos `assets`), `storage.py` (Blob via `blob_paths`, 15 min read links), `search/` (`query_builder.py` tenant-bound filters, `client.py` AI Search, `documents.py`), `service.py` (batches, edits, consent, products, duplicates, delete, `find_similar`), `reconciler.py` (60 s loop: stale index, purges, batch expiry, vector retries), `ai/` (Content Safety, `chat` verbalizer with `chat-fallback`, Vision vectors, `embed`, rembg segmenter), `pipeline/` (Agent Framework ingest workflow: normalize, safety, metrics, verbalize, embed, segment, quality, dedupe, cluster, index) |
| `app/runs/kinds/library_ingest.py` | Run kind `library_ingest` (0 credits) wrapping the ingest workflow |
| `app/brand/` | Auto Brand Kit (feature 004): `models.py`, `schemas.py` (frozen `contracts/brand` validators, vendored copy in `contracts/`), `catalogs.py` (`config/brand/*.yaml`), `repository.py` (Cosmos `brands`), `storage.py` (Blob `brandkits`, 15 min read links), `service.py` (status, suggestions, drafts and edits, confirm, versions, rollback, `resolve`, regulated, auto-start), `color.py` / `palette.py` / `logo.py` / `lut.py` (code-first kit), `rubric.py`, `validator.py`, `regulated.py`, `brandbook.py` + `templates/`, `ai.py` + `prompting.py` + `prompts/` (two structured calls), `pipeline/` (Agent Framework kit workflow), `reconciler.py` (5 min) |
| `app/runs/kinds/brand_kit.py` | Run kind `brand_kit` (0 credits) with admission hooks (eligibility, 1 active, 24 h cap, draft replace) |
| `app/images/` | Image engine layer (feature 005): `capabilities.py` (value objects), `catalog.py` (offering, availability, parity, settings validation), `pricing.py`, `quality.py`, `sizing.py`, `limiter.py`, `fallback.py`, `safety.py`, `provenance.py`, `repository.py` (`image_generation` in `runs`), `usage.py` (`image_usage` in `usage_ledger`), `storage.py` (`raw-generations`), `telemetry.py`, `scenes.py`, `service.py` (`ImageService`), `providers/` (`base`, `safe`, `registry`, `aoai`, `bfl`, `mai`) |
| `app/runs/kinds/image_probe.py` | Run kind `image_probe` (base 0 + image credits of a one-draft plan) |
| `app/channels/` | Channel packs (feature 009): `catalog.py` (versioned `config/channel_packs.yaml`, 33 packs in 6 groups, CH-001 to CH-027, open items), `models.py`, `checks/` (code evaluators per CH family, vision parts delegated), `provider.py` (008 `channel_checks` provider), `validation.py` (`validate_channel_spec`), `wiring.py` |
| `app/composer/` | Composer (feature 009): `planner.py` (per-channel plan and render), `crop.py`, `packshot.py` (Mode A), `real_photo.py` (food), `grade.py` (LUT, vignette, sharpen, grain), `typeset.py` (vendored OFL fonts), `layout.py` (templates, safe zones, text budget, contrast), `contrast.py`, `marks.py` (logo, halal mark), `encode.py` (sRGB JPEG quality search, XMP provenance, read-back), `safety.py`, `postfix.py`, `handoff.py` (007 input), `hook_impl.py`, `export.py` (listing pack, links, ZIP), `repository.py`, `storage.py`, `events.py`, `telemetry.py`; config `composer.yaml`, `composer_layouts.yaml`, `post_fix_ops.yaml` |
| `app/guardian/` | Brand Guardian and Slop Detector (feature 007): `engine.py` (phases, short-circuit, idempotent store), `hooks_impl.py` (in-loop and final gate hooks), `aggregate.py`, `applicability.py`, `definition.py` / `calibration.py` (YAML rules as data), `checks/code/*` and `checks/text/*`, `vision/*` (first pass, borderline final judge, sanitizing), `safety.py`, `clients/` (Vision Read and embeddings), `evidence.py`, `repository.py` (`guardian_verdict` in `runs`, `output_fingerprints` in `brands`), `report.py`, `telemetry.py`; config `config/{slop_detector,guardian_calibration,guardian_gates,guardian_messages,guardian_criteria,guardian_text}.yaml`; models `models/{yunet_face,palm_detector}.onnx`; script `scripts/calibrate_guardian.py` |
| `app/planner/` | Campaign planner (feature 014): `calendar.py` (versioned `config/moment_calendar.yaml`, validated at load), `config.py` (`config/planner.yaml`), `occurrences.py` (fixed, monthly window, configured dates in the tenant time zone), `models.py` (contract models), `repository.py` (`campaign_plan` in `runs`, `planner_settings` and `custom_moment` in `tenants`), `core.py`, `briefs.py` (item briefs, series look, `candidateCount: 1`), `estimate.py` (006 quote per item, coverage, `estimateKey`), `precheck.py` (G1 and rules hook), `service.py` (`PlanService`), `settings.py` (calendar view, settings, custom moments), `dispatcher.py` (`PlanDispatcher`, 60 s tick, in lifespan), `reconcile.py` (run terminal callback, approvals, missed windows, calendar drift, revision link), `reminders.py`, `notify.py`, `series_check.py` + `series_metrics.py`, `ports.py` (notifications, approvals, style refs, fingerprints), `facade.py` |
| `app/health/` | Brand health dashboard (feature 013, read only): `query.py` (period, brand, channel and engine filters; Asia/Jakarta days, max 90), `config.py` (`config/{health_metrics,value_model,ops_budget}.yaml`, validated at startup), `sources.py` (tenant-prefixed Cosmos reads on `runs`, `usage_ledger`, `approvals`, `audit`; `eval_summary` in partition `_platform` of `tenants`), `reducers/` (quality, latency, percentiles, credits, refusals, safety, scope), `service.py`, `eval_tile.py`, `cache.py` (in-process TTL: 300 s per tenant and filter set, 900 s operator; valid because the api runs one replica), `ops.py` (`require_platform_ops`), `telemetry.py` (span `jr.health.<section>`) |
| `app/api/v1/brand_health.py`, `app/api/v1/ops_brand_health.py` | 8 seller GETs under `/api/v1/brand-health` and 3 operator GETs under `/api/v1/ops/brand-health` |
| `app/guardrails/input_gate.py` | G1 input gate protocol and default allow-all gate (fail closed) |
| `app/guardrails/input_gate.py` | G1 input gate protocol and default allow-all gate (fail closed); the decision carries internal `blocklist_hits` (never serialized) |
| `app/guardrails/image_safety.py` | Shared Content Safety client (image and text with blocklists), used by 003 ingest and 005 images |
| `app/db/cosmos.py` | One async Cosmos client (keyless), container specs |
| `config/platform.yaml` | Plans (`free`, `demo`: weight, `maxActiveRuns`, `maxQueuedRuns`, `grantCredits`) and `runKindPrices` |
| `config/image_engines.yaml`, `image_pricing.yaml`, `image_parity.yaml`, `image_probe_scenes.yaml` | Image engine catalog, seeded prices, reviewed parity summary, probe scenes; `platform.yaml` `images` holds the quality policy |
| `scripts/` | `export_openapi.py`, `seed_demo_tenants.py`, `sync_cosmos.py`, `engine_parity.py`, `engine_burst.py` |
| `tests/` | `contract`, `tenancy`, `runs`, `credits`, `queue` suites; `doubles.py` and `conftest.py` |

## 2. Api Surface

All `/api/v1/*` routes require the caller token and `X-JR-*` headers (see [authentication.md](authentication.md)). Frozen in `contracts/openapi/api.snapshot.json`.

| Method and path | Operation | Notes |
| --- | --- | --- |
| `GET /health` | `health` | Liveness |
| `POST /api/v1/identity/resolve` | `resolveIdentity` | Sign-in only: upsert user, provision allowlisted seller, return active tenant |
| `GET /api/v1/me` | `getMe` | User, active tenant, roles, permissions, demo flag |
| `GET /api/v1/tenant` | `getTenant` | Active tenant and settings |
| `PATCH /api/v1/tenant/settings` | `updateTenantSettings` | `imageEngineDefault`, `imageEnginesAllowed`, `imageAutoFallback`, `locale` (owner, audited, catalog and parity aware) |
| `GET /api/v1/image-engines` | `listImageEngines` | Offered engines with badges, availability, parity status, allowed/default flags and the default-plan estimate; `effectiveDefault`, `autoFallback`, `settingsNotice` |
| `POST /api/v1/image-engines/estimate` | `estimateRenderPlan` | Credits, IDR and USD per offered engine for a render plan (demo allowed) |
| `GET /api/v1/image-engines/probe-scenes` | `listProbeScenes` | Fixed probe scenes |
| `GET /api/v1/runs/{runId}/generations` | `listRunGenerations` | Generation summaries (404 for other tenants) |
| `GET /api/v1/generations/{generationId}/link` | `getGenerationLink` | 15 min read link (`fit`, `raw`, `partial`) |
| `GET /api/v1/credits` | `getCredits` | Balance and recent entries of the active tenant |
| `GET /api/v1/runs` | `listRuns` | Recent runs of the active tenant |
| `POST /api/v1/runs` | `createRun` | `202 {runId}`; kinds `self_test`, `brand_kit`, `image_probe` |
| `GET /api/v1/runs/{runId}` | `getRun` | 404 for other tenants |
| `POST /api/v1/runs/{runId}/cancel` | `cancelRun` | `RUN_NOT_CANCELLABLE` once ended |
| `GET /api/v1/runs/{runId}/events` | `streamRunEvents` | Resumable SSE (`Last-Event-ID`) |
| `POST /api/v1/audit/demo-refusal` | `recordDemoRefusal` | Demo sessions only; records a web-tier refusal |
| `POST /api/v1/library/batches` | `createLibraryBatch` | Declare 1 to 30 files; caps, types, sizes and content-hash dedupe before any bytes move |
| `PUT /api/v1/library/batches/{batchId}/files/{assetId}` | `putLibraryFile` | Raw bytes streamed through the BFF; re-hash, sniff, GPS/serial EXIF strip, store original |
| `POST /api/v1/library/batches/{batchId}/commit` | `commitLibraryBatch` | `202 {runId}`: run kind `library_ingest` |
| `GET /api/v1/library/assets` | `listLibraryAssets` | Record paging, or hybrid semantic search with `q` (tenant filter injected) |
| `GET/PATCH/DELETE /api/v1/library/assets/{assetId}` | `getLibraryAsset`, `updateLibraryAsset`, `deleteLibraryAsset` | `If-Match` on writes; delete refused for demo |
| `POST /api/v1/library/assets/{assetId}/reingest`, `PUT .../consent`, `POST .../safety-confirm`, `POST .../duplicate-override`, `GET .../similar` | see `contracts/openapi/api.snapshot.json` | Consent attestation, safety confirm, duplicate overrides, "Mirip ini" |
| `GET /api/v1/library/skus`, `POST /api/v1/library/skus/merge`, `PATCH /api/v1/library/skus/{skuId}`, `POST .../split` | products | Rename, cover, merge, split (audited) |
| `GET /api/v1/library/limits` | `getLibraryLimits` | Caps and usage |

Error envelope: `{ "error": { "code", "message", "details" } }`. Codes and statuses (`app/core/errors.py`, `specs/001-platform-foundation/contracts/error-codes.md`): `UNAUTHENTICATED` 401, `NO_ACCESS` / `TENANT_FORBIDDEN` / `ROLE_FORBIDDEN` / `DEMO_READ_ONLY` 403, `NOT_FOUND` 404, `VALIDATION_ERROR` / `INPUT_BLOCKED` / `ENGINE_NOT_ALLOWED` 422, `INSUFFICIENT_CREDITS` 402, `QUEUE_FULL` 429, `RUN_NOT_CANCELLABLE` 409, `RUN_HISTORY_EXPIRED` 410, `G1_UNAVAILABLE` 503, `INTERNAL_ERROR` 500.

Feature 007 adds `GET /api/v1/runs/{runId}/guardian` (`getGuardianReport`, guardian-report.v1; 409 `GUARDIAN_REPORT_UNAVAILABLE` before the first verdict) and `GET /api/v1/runs/{runId}/guardian/evidence-link?verdictId=&ref=` (`getGuardianEvidenceLink`, 15 min read link; 404 `GUARDIAN_EVIDENCE_NOT_FOUND`); reads, demo allowed.
Feature 004 adds `GET /api/v1/brand`, `GET /brand/catalog`, `GET /brand/kit/suggestions`, `GET|POST|PATCH|DELETE /brand/kit/draft`, `POST /brand/kit/draft/confirm`, `GET /brand/kit/versions`, `GET /brand/kit/versions/{n}`, `POST /brand/kit/versions/{n}/rollback`, `GET /brand/kit/versions/{n}/brandbook`, `GET /brand/resolved`, `GET|PUT /brand/regulated` (see `specs/004-auto-brand-kit/contracts/openapi.brand.yaml`). Kit runs use `POST /api/v1/runs` with `kind: brand_kit`.

Feature 013 adds read-only brand health routes (see `specs/013-brand-health-dashboard/contracts/openapi.health.yaml`):

| Method and path | Operation | Notes |
| --- | --- | --- |
| `GET /api/v1/brand-health` | `getTenantHealth` | Tenant snapshot for a period and filters (summary, series, slop bands, fidelity, refusals, safety, cost, credits, latency, money saved estimate) |
| `GET /api/v1/brand-health/options` | `getHealthFilterOptions` | Brands, channels and engines of the active tenant |
| `GET /api/v1/brand-health/engines` | `getHealthEngines` | Per-engine quality, latency and cost |
| `GET /api/v1/brand-health/rules`, `GET .../rules/{ruleId}/occurrences` | `listHealthRules`, `listHealthRuleOccurrences` | Rule drill-down to runs, assets and audit records of the same tenant |
| `GET /api/v1/brand-health/card` | `getSellerHealthCard` | Seller home card (credits, assets made, "X dari Y aset lolos", money saved) |
| `GET /api/v1/brand-health/eval` | `getHealthEval` | Eval tile from the 016 `eval_summary` (`reportUrl` removed for tenant callers) |
| `GET /api/v1/brand-health/export` | `getHealthExportDataset` | Rows for the browser-built CSV, Excel and PDF export; audited `health.exported` |
| `GET /api/v1/ops/brand-health`, `GET .../tenants`, `GET .../export` | `getOperatorHealth`, `listOperatorTenantHealth`, `getOperatorHealthExportDataset` | Operator only (see section 9) |

All health routes are GET, so demo sessions may read them. Error codes: `HEALTH_PERIOD_INVALID` / `HEALTH_FILTER_INVALID` 422, `HEALTH_COMPUTE_TIMEOUT` 503, `OPS_FORBIDDEN` 403.

## 3. Cosmos DB Layout

Database `jr` (serverless, local auth disabled, keyless access via `AZURE_COSMOS_ENDPOINT`):

| Container | Partition key | Contents |
| --- | --- | --- |
| `tenants` | `/tenantId` | Tenant and membership docs |
| `users` | `/userId` | User docs, provisioning claims |
| `runs` | `/tenantId,/id` | Run docs |
| `events` | `/runId` | Run events `<runId>:<seq>`, TTL 7 days |
| `usage_ledger` | `/tenantId,/id` | Credit balance and entries |
| `audit` | `/tenantId,/id` | Tenant creation, settings changes, G1 blocks, demo refusals, `library.*` actions |
| `assets` | `/tenantId,/id` | `library_asset`, `sku_cluster`, `library_batch` docs (feature 003) |

Containers are provisioned by feature 002 (Bicep). `scripts/sync_cosmos.py` checks names, partition keys and TTL and creates missing containers only with control-plane rights. The template containers (chat, threads, thread files, agents, `chat_usage`, `user_directory`) are gone.

Feature 004: container `brands` (HPK `/tenantId,/id`) holds `brand` (one per tenant, id derived from the tenant), `brand_kit_version` (`bkv-<brandId>-<n>`, immutable), `brand_kit_draft` (`bkd-<ulid>`) and `brand_regulated` (`reg-<brandId>`). Kit files live in Blob `brandkits` under `<tenantId>/brandkits/<brandId>/{drafts/<draftId>,v<n>}/`.

## 4. Run Lifecycle, Credits, Queue

- **Admission** (`RunService.admit`): permission `runs.start`, G1 gate, queue placement check, credit reservation, run doc `queued`, `run.accepted`, return `202`. A background task waits for a queue slot, executes the kind, settles or refunds credits and writes exactly one terminal event.
- **Events**: persisted before delivery with monotonic `seq`; live subscribers receive them after persistence. Envelope `v, id, runId, seq, type, ts, data`, payload at most 16 KB. Types: `run.accepted`, `run.started`, `run.progress`, `status.waiting_quota`, `run.succeeded`, `run.failed`, `run.cancelled`, `guardrail.blocked`.
- **SSE**: replay `seq > Last-Event-ID`, live tail, 15 s ping, `retry: 1000`, close at terminal or `RUN_STREAM_MAX_SECONDS` (200 s).
- **Restart recovery**: runs left `queued` or `running` are refunded and failed with `SYSTEM_RESTART` at startup.
- **Credits**: ETag-guarded balance `{available, reserved}` plus append-only entries; reconciliation invariant `available == grants + adjusts - settles - open reservations`, never negative.
- **Fair queue**: virtual-time weighted fair queuing, `RUN_GLOBAL_CONCURRENCY` global slots, per-plan weight and caps (`QUEUE_FULL`), waiting position events. In-process (single replica).
- **Adding a run kind**: implement the `kinds/base.py` protocol (`validate_input`, `estimate_credits`, `gate_text`, execute), register it, add a price in `platform.yaml`, extend the `kind` enum and the contracts.

## 5. Settings Guardrails

`app/core/config.py` refuses to start when `CHAT_REASONING_EFFORT` is `max`, when a Sol effort (`JUDGE_`, `FALLBACK_REASONING_EFFORT`) is above `high`, or when any deployment references `gpt-6-astra`. `require_runtime()` fails fast without `AZURE_COSMOS_ENDPOINT`, `AZURE_TENANT_ID`, `API_AUDIENCE` and `API_TRUSTED_CALLER_OIDS` (`JR_EXPORT_OPENAPI=1` skips it for snapshot export and CI).

## 6. Rules Packs and Compliance Engine (feature 008)

| Path | Responsibility |
| --- | --- |
| `rules_packs/` | Pack YAML (`global/`, `category/`, `reg/`, `seed/tenants/`), `selection.yaml` (mirrors 004 `category_packs.yaml`), `_normalization.yaml`, `global/slop-detector.v1.yaml` |
| `app/rules/models.py`, `validate.py` | Pydantic models of `contracts/rules/*`; pack validation (schema, evaluator params, ids, tighten-only, blocklist flags, em dashes) |
| `app/rules/store.py`, `publish.py` | `PackStore` over Cosmos `rules_packs` (HPK `/tenantId,/id`, `_platform` partition, `_meta.publishSeq` poll 60 s, fail closed with `RULES_UNAVAILABLE`); immutable publish and the generated `jr-id-terms` section |
| `app/rules/resolve.py`, `selection.py` | Selection by business category, merge global > category > tenant > brand, tighten-only `ruleExtensions`, 004 banned groups into lexicons, Asia/Jakarta date status and notice windows, unresolved channel packs (`RUL-PACK-01`), fingerprint |
| `app/rules/engine.py`, `evaluators/` | Stage filter and deterministic evaluators (`lexicon`, `brief_compare`, `profile_halal[_mandatory]`, `profile_registration`, `required_disclaimer`), `llm_text`, `vision`, `delegated`; rule results for every rule, required disclaimers, directives, vision rules, generation constraints |
| `app/rules/llm.py` | LLM pass on copy (`chat` xhigh, one `chat-fallback` high retry, 45 s, `rules-llm-judgment.v1`, verbatim span check, MAJOR cap, skipped on BLOCKER, `RUL-LLM-01` when unavailable) |
| `app/rules/hook_impl.py` | `RulesHookImpl`, registered in `Services._wire_rules` when a pack store is wired |
| `app/rules/confirmations.py`, `views.py`, `app/api/v1/rules.py` | MAJOR confirmations (owner, reason, `final`), run rules view, active rules and pack versions |
| `app/rules/slop.py` | `SlopDefinitionProvider` backed by pack `global/slop-detector` (file fallback), `get_slop_provider()` for 007 |
| `app/rules/playbook/` | `PlaybookRetriever` (Foundry IQ `kb-umkm-playbook`, cited guidance on findings) and the "Tanya aturan" ask service |
| `scripts/publish_rules_packs.py` | Validate, dry run, publish, `--write-blocklists`; run by post-provision step `infra/hooks/postprovision.d/50-rules-packs.py` |

Hook methods (`app/campaign/hooks/base.py`; 006 signatures unchanged): `precheck(ctx, brief, brand) -> list[PrecheckFinding]`, `copy_checks(ctx, copy, brief, brand) -> CopyRules`, and additive `resolve(ctx, brand, brief, at=None)`, `text_checks(ctx, texts, brief, brand, stage) -> CopyRules`, `vision_rules(ctx, brand, brief, stage)`, `generation_constraints(ctx, brand, brief)`, `channel_checks(ctx, composed, brand)`. `CopyRules.document` is the full copy-rules.v1. The 007 Guardian consumes `copy_checks` in its text phase (playbook citations kept per rule id, stored as `playbookCitations` on the verdict document and joined onto text findings of the guardian report as "Panduan JagaRupa" chips) and `vision_rules(ctx, brand, run brief, stage)` in its vision phase: each pack vision rule joins the first-pass and final-judge catalogs (`app/guardian/checks/text/rules_bridge.py` `pack_vision_rules`), and judge findings on it keep the pack severity, message key and `verified` flag and fail the matching `rules_hook` gate of `config/guardian_gates.yaml`. Reference images (`referenceAsset`, for example `halal_mark_official`) are not attached to the judge yet.

Run records: `run_rules_snapshot` (`rrs-<runId>` in `runs`, written at the brand step with event `rules.resolved`), `campaign.rules` on the run (pack versions, fingerprint, pre-check findings), copy findings on `campaign_copy.ruleFindings`, confirmations as `rule_confirmation` docs. Pre-check returns `PrecheckResultV8` (`packVersions`, `rulesFingerprint`, `adviceLabel`, `confirmRequiredFingerprints`). Admission refuses with `CLAIM_BLOCKED`, `CLAIM_CONFIRMATION_REQUIRED`, `CONFIRMATION_REASON_INVALID` and `RULE_NOT_OVERRIDABLE`.

## 6b. Approval and Audit (feature 010)

Slices `app/approval/` (workflow, eligibility, service, clearances, revision, notifications, approved assets, hook, wiring) and `app/audit/` (canonical, repository, service, verify, record builder, export, retention). Routers: `api/v1/approvals.py` (run approval, approval, decisions, clearances, revision prefill, audit export), `api/v1/audit.py` (records, record, chain verify), `api/v1/notifications.py`, `api/v1/ops_audit.py` (platform operators: `X-JR-Platform-Ops: 1` plus `PLATFORM_OPS_ALLOWLIST`, tenant id from the path, every call writes `audit.ops_accessed`; refusals write `audit.ops_refused` with `{reason}` only in partition `_platform`). The `audit` container has no update or delete path except the chain head replace (`tests/contract/test_audit_contracts.py`).

014 planner ports registered by 010 (`app/approval/planner_ports.py`): `approvals`, `notifications`, and the wrapped `CampaignKind.revision_resolver` for `revisionOf: ap-...`.

Interfaces for later features: `AuditService.append(ctx, action, target, before, after, *, doc_type, body, doc_id)`, `ChainVerifier.verify(ctx, mode)`, `ApprovalService.for_run/get/decide/clear`, metric `jr.approval.lead_time` and spans `jr.approval.*` / `jr.audit.*`.

## 7. Tests

`uv run pytest -q` runs without Azure using repository doubles:

- `tests/contract`: OpenAPI snapshot diff, event schema validation (examples and self-test events), config guardrails.
- `tests/tenancy`: cross-tenant isolation (runs, credits, blob paths, repository guard), revocation, provisioning, settings; `test_live_cosmos.py` is marked `live`.
- `tests/runs`, `tests/credits`, `tests/queue`: lifecycle, ledger invariants under concurrency, fairness.
- `tests/rules` (008): resolution, must-refuse and benign UMKM fixtures, halal dates, no-tier lint, copy and OCR checks (LLM stubbed at the chat transport), gate coverage, versioning, confirmations; `tests/contract/test_rules_contracts.py` and `test_pack_catalog.py` for the 008 contracts.

`JR_LIVE_TESTS=1 uv run pytest -q -m live` repeats the guarantees against the real `dev` Cosmos once feature 002 provisions it.

## 8. Eval and Observability (feature 016)

- Slice `app/eval/` (runner, scheduler, judge, metrics, summary publisher, repository over Cosmos `tenants` partition `_platform` and `runs` partition `t-jr-eval`, operator guard `ops_guard.py`), golden set `evals/golden/v1/`, telemetry helpers `app/telemetry/`.
- Operator routes (allowlist `PLATFORM_OPS_ALLOWLIST`, refusal `EVAL_FORBIDDEN` plus audit `eval.access_refused`): `/api/v1/ops/eval` (runs, summaries, gates), `/api/v1/ops/studies` (blind A/B/C preference studies), `/api/v1/ops/calibration` (calibration set builder), `/api/v1/ops/traces/{runId}` (Log Analytics by operation id, allowlisted columns, 500 span cap, `TRACE_EXPIRED` after 30 days). Public rater routes `/api/v1/study/*` (invite token only). OpenAPI source: `specs/016-eval-and-observability/contracts/openapi.eval.yaml`.
- Settings: `EVAL_TENANT_ID`, `EVAL_SCHEDULE_CRON`, `EVAL_SCHEDULE_TZ`, `EVAL_MAX_IMAGE_CALLS`, `EVAL_MAX_USD`, `EVAL_MAX_DURATION_S`, `EVAL_FOUNDRY_ENABLED`, `EVAL_JUDGE_DEPLOYMENT`, `EVAL_SENSITIVE_DATA`, `CODE_VERSION` (baked into the image), `LOG_ANALYTICS_WORKSPACE_ID`, `PLATFORM_OPS_ALLOWLIST`.
- Scripts: `eval_gate_offline` (CI, no Azure), `eval_gate_wait` (CD), `seed_eval_tenant`, `lint_telemetry_attributes`, `gen_telemetry_attributes --check`. Tests: `tests/eval`, `tests/telemetry`, `tests/contract/test_alert_rules.py`.

## 9. Brand Health (feature 013)

- **Scope**: the `health` slice never writes business data. It recomputes aggregates on request from records features 001 to 011 already write, always with the session tenant as partition prefix (the recording Cosmos double asserts this in `tests/health`), and reduces them with metric definitions in `config/health_metrics.yaml` (`definitionsVersion` is returned with every snapshot). The money saved estimate uses `config/value_model.yaml`; the operator budget mirrors `budget-jr-{env}` through `config/ops_budget.yaml`.
- **Cache**: in-process TTL cache keyed by tenant plus normalized filters (300 s tenant, 900 s operator, forced refresh throttled by `refreshMinSeconds`). Keys never mix tenants. The single api replica keeps it coherent; revisit before scaling out.
- **Eval tile**: reads the latest `eval_summary` (`ev-<evalRunId>`, schema `eval-summary.v1`, written by 016) from partition `_platform` of `tenants`; missing summaries render an empty tile, never an error.
- **Operator scope**: `/api/v1/ops/*` requires `X-JR-Platform-Ops: 1` (sent by `internalFetch` only when the signed session has `platformOps`). Every operator guard (`app/health/ops.py` for brand health, `app/eval/ops_guard.py` for 016, `api/v1/ops_audit.py` for 010) re-checks the caller user id against `Settings.platform_ops_ids` (the one `PLATFORM_OPS_ALLOWLIST` setting, lower-cased); brand health refuses with `OPS_FORBIDDEN`. Operators need no tenant membership, operator routes never accept a tenant id (only `plan` and `engineId` filters), tenants are enumerated server side (skipping `excludedTenantIds` of `config/health_metrics.yaml`, the eval tenant `t-jr-eval`), and the projection drops every content field. Views and refusals are audited as `health.ops_viewed` and `health.ops_refused` in partition `_platform` of `audit`.
- **Audit**: `health.exported` (seller export) and the 008 pre-check refusal `rules.precheck_refused` (additive) make exports and refusals countable.
- **Telemetry**: each section runs in span `jr.health.<section>`; App Insights data feeds only the operator workbook `wb-jr-{env}` (doc 08 section 5), never the seller numbers.
- **Live check**: `scripts/health_live_check.py` compares dashboard values with direct Cosmos queries on `dev` (step "Brand health live check (013)" in `.github/workflows/deploy.yml`, OIDC only, no image runs).
