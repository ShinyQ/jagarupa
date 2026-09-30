# Research: 013 Brand Health Dashboard

All Technical Context unknowns are resolved below. Format: Decision, Rationale, Alternatives considered.

## R1. Aggregation strategy: on-request from operational records plus in-process cache

- **Decision**: A `health` api slice computes each section with tenant-partitioned Cosmos queries (HPK prefix `/tenantId`, `type` filter, `createdAt` range, projected fields only) over `runs` (`run`, `guardian_verdict`, `composed_asset`, `image_generation`, `rule_confirmation`), `usage_ledger` (`credit_balance`, `credit_entry`, `image_usage`, `text_usage`, playbook knowledge usage), `approvals` (`approval_request`, only to count seller-approved assets), `audit` (`audit_entry` refusal and safety actions, `asset_audit_record` ids only) and reduces in Python. Results are cached in an in-process TTL LRU (`cachetools.TTLCache`, 512 entries) keyed by `sha256(tenantId | sectionSet | normalizedQuery | configVersion)`; TTL 300 s tenant, 900 s operator. Sections are computed concurrently with `asyncio.gather` and a per-tenant single-flight lock so concurrent identical requests compute once.
- **Rationale**: Clarification 2. Pilot scale (doc 09: about 1,500 runs per month per tenant, about 20 docs per run) is at most about 100k small projected docs for a 90-day period, well within serverless Cosmos for an occasional dashboard; `ca-jr-api` runs 1 replica (00-conventions), so an in-process cache is correct. No new store, no backfill, no drift between rollups and records.
- **Alternatives**: Nightly rollup docs (stale, backfill and schema migration cost, second source of truth); Cosmos change feed materialized views (needs another worker and lease container); App Insights as the source (30-day retention, sampling, no credits or seller approvals).

## R2. RU and latency budget

- **Decision**: Query only projected fields; cap each section at 20,000 documents per tenant query with continuation (hard stop plus a "data terpotong" flag if exceeded); run guardian and findings queries with `stage` filters; use `COUNT`/`SUM` aggregate queries inside the partition for pure counts (credit entries, approvals by state). Target p95 3 s cold, 1 s warm (SC-002). Warn span attribute when a computation exceeds 5 s (FR-051).
- **Rationale**: Serverless RU cost per query is proportional to docs read; single-partition-prefix queries on HPK avoid fan-out.
- **Alternatives**: Full document reads (more RU, larger payloads); SQL `GROUP BY` for everything (limited in Cosmos across HPK with ORDER BY and continuation).

## R3. Metric source map (definitions as configuration)

- **Decision**: `services/api/config/health_metrics.yaml` (versioned, `definitionsVersion`) declares each metric id, sources, filters, formula name (from a small registry of reducers), unit, direction, targets and the fidelity rule ids (`SLP-C09`, `PROD-01`, `PROD-02`, `MKT-ALL-04`, `MKT-SHP-04`), safety sources (audit actions `image.safety_flagged`, `image.safety_discarded`, `g1.blocked`; Guardian findings `gate: safety`), refusal sources (`g1.blocked`, `rules.precheck_refused`), platform outcome codes excluded from quality rates, cache windows and period limits. Reducers are code; which records feed them is data.
- **Rationale**: Constitution III spirit (definitions change without deploys), FR-052 ("definisi metrik" shown on the dashboard from the same file).
- **Alternatives**: Hard-coded constants (every tweak is a deploy); a full expression language (overkill, hard to test).

## R4. First-pass, final and loop definitions from stored verdicts

- **Decision**: First pass = exists `guardian_verdict` with `stage: in_loop`, `loop: 0`, `attempt: 1` whose `verdict == pass` for the run's first candidate (lowest `candidateId` order recorded in the verdict). Final = every final-stage verdict (latest `attempt` per `subjectId`) has `verdict == pass`. Loops = `run.campaign.loopsUsed`. Completed = run `state in {succeeded, blocked}` or `failed` with a non-platform outcome (list in config). Rubric and slop = final-stage `score` and `slopScore` per subject, daily mean over subjects.
- **Rationale**: Clarification 7 and doc 16 metric table; 007 stores both stages with loop and attempt, so no new fields are needed.
- **Alternatives**: Derive from SSE events (TTL 7 days); from `campaign_result.findingsSummary` (no loop 0 information).

## R5. Refusals need a durable record

- **Decision**: Add audit action `rules.precheck_refused` `{kind: campaign, ruleIds[], severities[], packVersions[]}` written by the 008 pre-check path when a BLOCKER refuses admission (additive patch, same audit writer, no text). Input gate refusals already write `g1.blocked`. Refusal rate denominator = refusals plus admitted campaign runs.
- **Rationale**: 001 data model states refused admissions create no run doc and only `g1.blocked` is audited; 008 pre-check refusals left no durable trace. Clarification 5.
- **Alternatives**: Count from traces (30-day retention, sampling); create a "refused" run doc (breaks 001 invariant that refused admissions create no run).

## R6. Cost: ledger is the truth, per-entry FX

- **Decision**: Actual cost per run = sum of `costUsd`/`usd` over the run's usage entries (`image_usage`, `text_usage`, 008 playbook knowledge usage when tied to a run); IDR = sum of `usd * fxIdrPerUsd(priceTableVersion)` looked up from `config/image_pricing.yaml` history (a `priceTables` map keyed by version, which 005 already versions); text entries without a price table version use the current table's rate and are flagged. Estimate = `run.image.estimate` plus any 006 run-level estimate (`campaign.estimate` if present), compared as USD. A run is "incomplete cost" when it ended `succeeded` or `blocked` without any `image_usage` entry.
- **Rationale**: Constitution IX (actual usage in `usage_ledger`), 005 FR-055 ("so later dashboards can compare them"), 007 records every Guardian call in the ledger (007 plan IX row).
- **Alternatives**: `campaign_result.costActual` (not present for non-campaign kinds or partial runs); App Insights `jagarupa.cost_usd_est_total` (estimate, sampled).

## R7. Latency

- **Decision**: End-to-end = `run.endedAt - run.createdAt` for completed campaign runs; queue wait = `startedAt - createdAt`; render latency per engine = `image_generation.renderMs`; percentiles by nearest-rank on the in-memory sample.
- **Rationale**: Doc 16 target "p50 under 60 s end to end per asset"; records already carry the timestamps.
- **Alternatives**: t-digest (unneeded at this scale).

## R8. Engine attribution and quota usage

- **Decision**: Images attribute to `image_generation.engineId` (the engine that served the call); runs to `run.image.servedEngine` (final); fallbacks = `len(run.image.switches)`; throttled = `image_generation` with `attempts > 1` (005 counts throttle retries in `attempts`) and queue wait from `waitMs`; operator peak requests per minute = max count of `image_generation.createdAt` per minute bucket per engine versus the configured RPM from `IMAGE_RATE_LIMITS_RPM` / `image_engines.yaml`.
- **Rationale**: Spec FR-029, FR-045; 005 records these fields.
- **Alternatives**: Azure Monitor `ModelRequests` metrics (no tenant split; stays in the workbook).

## R9. Operator identity and scope

- **Decision**: New app setting `PLATFORM_OPS_ALLOWLIST` (comma-separated Entra ID object ids of MII staff; Key Vault not required, not a secret) read by both web and api. At Entra ID sign-in (the only sign-in besides demo login), the web sets `platformOps: true` in the signed session when the object id is on the list; demo sessions never get it. The web tier sends `X-JR-Platform-Ops: 1` only from the signed session; the api re-checks the user id against its own copy of the allowlist and refuses with `OPS_FORBIDDEN` otherwise. Operator users need no tenant membership: an operator not on the seller allowlist is routed from the 001 "no access yet" page to `/ops/health`. Operator endpoints never accept a tenant id (only `plan` and `engineId` filters; tenant partitions are enumerated server-side from `tenants`); they return aggregates computed by the same per-tenant reducers (tenant snapshots are computed per tenant partition and summarized), with a projection that drops all content fields.
- **Rationale**: Clarification 1; constitution II keeps tenant data scoping from the token for tenant surfaces, and the operator area never exposes tenant content, so it is a platform scope, not a tenant impersonation. Two independent checks (web and api) defend against header spoofing even though api ingress is internal.
- **Alternatives**: Special `platform` tenant with an `ops` role (mixes platform identity into tenant memberships and switcher); Entra app roles (needs app registration changes on a shared directory; can be adopted later behind the same flag).

## R10. Eval summary contract and storage

- **Decision**: Freeze `contracts/health/eval-summary.v1.schema.json`. 016 writes docs `type: eval_summary`, `id: ev-<evalRunId>` into Cosmos `tenants` container partition `tenantId: "_platform"` (precedent: 008 `_platform` partition for platform packs). The dashboard reads the latest 5 by `completedAt` with `status in {complete, partial}` and validates each with the schema (pydantic model generated from it); invalid docs are skipped with a warning span. Targets live in `health_metrics.yaml`, not in the summary, so the dashboard judges met/not met consistently.
- **Rationale**: Clarification 3 and FR-032..035; doc 16 keeps `results.jsonl` as the source of truth, and 016 will produce the summary from it; the summary carries no tenant or run ids so it is safe to show to every seller tenant.
- **Alternatives**: Read Blob `results.jsonl` directly (per-brief content includes demo run ids and images; heavier parsing); a new `evals` container (infra change for a handful of docs).

## R11. Kappa and A/B statistics

- **Decision**: 016 computes; the contract carries `agreement {kappa, rawAgreement, n, labelSource: judge|human|judge_and_human}` and `abTest {winRate, ciLow, ciHigh, method: wilson95, comparisons, raters, baseline}`; the tile shows values with n and CI and marks kappa at least 0.6 and win rate above 60% (doc 20). If `ciLow` is below 0.5 the tile adds "belum signifikan".
- **Rationale**: Doc 20 requires honest CIs; computing statistics in the dashboard would duplicate 016.
- **Alternatives**: Dashboard recomputes from raw ratings (out of scope, 016 owns data).

## R12. Value model

- **Decision**: `services/api/config/value_model.yaml` `{version, sourceNote, verified: false, baselineIdrPerAsset: 35000}`; method text in i18n with placeholders. Floors at zero.
- **Rationale**: Clarification 4; the baseline is unverified and labelled (the enterprise labor model was removed by the 2026-09-30 descope).
- **Alternatives**: Hours saved only (less tangible for sellers).

## R13. Budget

- **Decision**: `services/api/config/ops_budget.yaml` `{version, platform: {name: budget-jr-dev, monthlyUsd: 150, thresholds: [50, 80, 100]}, tenants: {<tenantId>: {monthlyUsd}}}` (optional entries); month-to-date from ledger with `Asia/Jakarta` month; forecast = mtd / elapsedDays * daysInMonth. Tenant quota usage = credits settled this month divided by (credits settled this month plus credits available), because 001 models plans as credit grants in the ledger rather than a fixed monthly allowance.
- **Rationale**: Clarification 6; doc 09 budget values; Cost Management lag.
- **Alternatives**: Cost Management query API (extra role for the api identity, 8 to 72 h lag).

## R14. Frontend composition and export

- **Decision**: Seller dashboard page `app/(seller)/app/health/page.tsx` (RSC, mobile-first single column, multi-column from the desktop breakpoint) calls Server Actions in `lib/actions/health/` via `internalFetch`; sections are client components under `components/health/` using `StatCard`, lazy chart wrappers from `components/charts/lazy.tsx` (`ChartLine`, `ChartBar`, `ChartDonut`, `ChartSparkline`), `DataTableShell` plus `PaginationBar`, `PageContainer`/`PageHeader`. Filters in `searchParams` (Next 16 async `searchParams`). Export: a Server Action fetches `GET /api/v1/brand-health/export` (sheet data plus audit write) and the client builds files with `lib/export-utils.ts` (`exportMultipleToCsv`, `exportMultipleToExcel`, `exportMultipleToPdf`); CSV multi-sheet export produces a zip-free set of files named per sheet (existing helper behavior). Seller card: `components/health/seller-health-card.tsx` on `app/(seller)/app/page.tsx`, loaded via Suspense so the home never waits, with "Lihat detail" to the dashboard. Operator: `app/(ops)/ops/health/page.tsx` with a desktop ops shell (no tenant switcher).
- **Rationale**: Constitution I (Server Actions default, no URL needed), mandated design building blocks, template export utils.
- **Alternatives**: BFF Route Handlers (no URL needed); server-side file generation (duplicates export-utils).

## R15. Workbook

- **Decision**: Replace the 002 placeholder `infra/monitoring/wb-jr.workbook.json` with the doc 08 section 5 rows and queries Q1 to Q15 adapted to parameters `TimeRange`, `Tenant`, `Engine` (no tier, descope 2026-09-30); attribute access uses `coalesce(customDimensions["jagarupa.tenant_id"], customDimensions["jagarupa.tenant"], customDimensions["jagarupa.tenant.id"])` (and likewise run id) because 001 to 011 used variants; 016 will normalize. Deployed by the existing 002 Bicep module; the operator view links to it via `OPS_WORKBOOK_URL` (web app setting, derived in postprovision).
- **Rationale**: FR-047, FR-048; no new instrumentation.
- **Alternatives**: Azure dashboards (less flexible); Grafana (new resource).

## R16. i18n and formatting

- **Decision**: `messages/{id,en}.json` namespaces `health.*`, `healthCard.*`, `ops.*`, `errors.*`; Rp via the 001 formatter; USD `Intl.NumberFormat` with 3 decimals below 1 and 2 above; percentages 0 decimals on cards, 1 decimal in tables.
- **Rationale**: Constitution XII, FR-042.

## R17. Tests (minimal, constitution XIII)

- **Decision**: PR, no Azure: contract tests (OpenAPI fragment in snapshot, flat lint, `eval-summary.v1` and `health-snapshot.v1` example validation, audit patch), reducer golden tests on recorded record fixtures (fixtures are parser inputs, not a runtime mock), cross-tenant negative suite with the 001 recording Cosmos double (asserts every query carries the session tenant partition prefix and brand ids of other tenants return 404), operator access tests (non-allowlisted, demo and tenant owner refused), cache key isolation test, i18n parity, em dash check. Live on `dev` (manual and merge to `main`): `scripts/health_live_check.py` compares dashboard values with direct queries for `t-umkm-busari` and a second test seller tenant; no image runs.
- **Rationale**: Constitution II and XIII.
