# Implementation Plan: Brand Health Dashboard

**Branch**: `013-brand-health-dashboard` | **Date**: 2026-09-30 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/013-brand-health-dashboard/spec.md`

## Summary

Turn the evidence that features 001 to 012 already record into a brand health dashboard. A new read-only `health` api slice computes tenant aggregates on request from Cosmos (`runs`: run, guardian_verdict, composed_asset, image_generation, rule_confirmation; `usage_ledger`: credits and usage entries; `approvals`; `audit` refusal and safety actions) with tenant-prefixed partition queries, reduces them with metric definitions held in versioned YAML, and caches results in-process for 5 minutes per tenant and filter set (single api replica). The console gets "Kesehatan Brand" (`/console/health`, desktop, filters in the address, drill-down from rules to runs, assets and audit records, CSV/Excel/PDF export through the template `export-utils`), a four-card strip on the console home, and an eval tile that reads 016 eval summaries through the frozen `eval-summary.v1` contract (platform partition `_platform` of `tenants`). The seller home gets a mobile health card (credits, assets made, "X dari Y aset lolos", money saved estimate). MII operators on `PLATFORM_OPS_ALLOWLIST` get `/ops/health` with aggregates only across tenants and tiers, engine quota usage and month-to-date cost against the configured budget (mirroring `budget-jr-dev`), plus the filled `wb-jr-dev` workbook. The only write paths are audit entries (`health.exported`, `health.ops_viewed`, `health.ops_refused`) and the additive 008 pre-check refusal audit (`rules.precheck_refused`) that makes refusals countable.

## Technical Context

**Language/Version**: Python 3.12 (uv) for `services/api`; TypeScript 5 with Next.js 16 App Router and React 19; JSON Schema 2020-12 and OpenAPI 3.1 for contracts; KQL for the workbook.

**Primary Dependencies**: api: `azure-cosmos` (aio, existing 001 repositories), `cachetools` (TTL LRU), `pydantic` v2 (response models generated to match the schemas), `pyyaml`, existing 001 `TenantContext`, 010 `AuditService`, 005 price tables. Web: existing design system (`components/ui/stat-card.tsx`, `components/charts/lazy.tsx` wrappers `ChartLine`, `ChartBar`, `ChartDonut`, `ChartSparkline`, `components/data/data-table-shell.tsx`, `pagination-bar.tsx`, `components/layout/page-container.tsx`, `page-header.tsx`), `lib/export-utils.ts` (jspdf, jspdf-autotable, xlsx already in the template), next-intl (001), lucide icons.

**Storage**: Read-only on Cosmos `jr` containers `runs`, `usage_ledger`, `approvals`, `audit`, `brands`, `tenants`. New document type `eval_summary` in `tenants` partition `_platform` (written by 016; a small `scripts/publish_eval_summary.py` validates and writes for testing). New audit actions in `audit` (tenant partitions and `_platform` for operator actions). No new container, no rollup store. Config YAML in `services/api/config/`: `health_metrics.yaml`, `value_model.yaml`, `ops_budget.yaml`.

**Testing**: PR, no Azure: contract tests (OpenAPI snapshot including 12 health paths, flat lint, schema and example validation, audit patch, config validation, workbook lint), reducer tests on recorded record fixtures (parser inputs, not a runtime mode), cross-tenant negative suite using the 001 recording Cosmos double (every query carries the session tenant prefix; foreign ids return not found; cache keys isolate tenants; exports contain only the caller's rows), operator access tests (non-allowlisted, demo, enterprise Admin, missing header, header without allowlist), i18n parity, em dash check. Live on `dev` only (manual dispatch and merge to `main`): `scripts/health_live_check.py` compares dashboard values with direct queries for both demo tenants; Playwright happy path extended with one console health view and the seller card (no extra image runs).

**Target Platform**: `ca-jr-api` (internal ingress, 1 replica, Indonesia Central), `ca-jr-web`; desktop Chromium and Edge for console and operator view; mid-range Android Chrome for the seller card.

**Project Type**: Web application (Next.js at repo root, FastAPI in `services/api`, workbook JSON in `infra/monitoring`).

**Performance Goals**: tenant page p95 under 3 s cold and under 1 s cached for 90 days at pilot scale (about 1,500 runs per tenant per month); seller card within 2 s after home content on 4G; operator overview under 10 s cold for up to 50 tenants (cached 15 minutes).

**Constraints**: tenant only from the session; operator scope only from the signed session flag plus the api allowlist; no tenant content in operator responses; read-only (GET) operations; single api replica (in-process cache acceptable); no new instrumentation (016 owns standards); flat schemas; Bahasa first; pure flat Fluent 2 UI; no em dashes.

**Scale/Scope**: 9 user stories, 54 FRs; 12 api GET paths (9 tenant, 3 operator); console pages: health overview, rule occurrences; console home strip; seller home card; operator page; 3 config files; 1 new platform doc type; 4 audit actions; 1 workbook.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| # | Principle | How this plan complies | Status |
|---|---|---|---|
| I | BFF Boundary and Thin Proxies | All data through Server Actions in `lib/actions/health/` and `lib/actions/ops-health/` via `internalFetch`; no Route Handler needed (no streaming, no URL consumer); export files are built in the browser from data returned by a Server Action; browser never calls FastAPI or Cosmos; no long work (computations are bounded reads, no background job needed). | Pass |
| II | Tenancy From the Token | Tenant from `TenantContext`; every Cosmos query uses the session tenant as HPK prefix; filter ids validated against the tenant's own option lists (foreign ids are not found); cache key includes tenant id; exports scoped; cross-tenant negative tests on every operation, cache and export. Operator scope is a separate platform scope from the signed session flag plus the api allowlist, returns aggregates only (no content), accepts no tenant id in any request (only tier and engine filters; per-tenant partitions are enumerated server-side from `tenants`), and is audited (justified in Complexity Tracking). | Pass |
| III | Rules as Data, Code Before Models | Metric definitions, fidelity and safety rule id lists, targets, value model and budgets are versioned YAML; rule titles and severities come from packs and localized rule messages; no tier branch in code (tier only selects which sections the tier's data supports, driven by config and data presence; approvals and eval sections return `TIER_NOT_ALLOWED` via the same capability table used by 010 and 012). No model calls. | Pass |
| IV | Real Product Fidelity (Composite-Back) | Read-only; fidelity pass rate reports the existing `SLP-C09`/`PROD-01`/`PROD-02` outcomes and excludes non-generated subjects (food delivery real photos). | Pass |
| V | Brand Guardian Order | Read-only; first-pass and final metrics follow the two-stage Guardian (in-loop loop 0, final gate); loops exhausted count as not compliant (no silent pass). | Pass |
| VI | Exact Text Is Typeset, Never Generated | No generation; not affected. | Pass |
| VII | Anti AI-Slop by Construction | Slop score trend with 60/75 lines and bands; UI uses Fluent 2 pure flat design system blocks, no gradients, glows, sparkle icons or emoji icons; seller card is simple and mobile-first per doc 20 UI guidance. | Pass |
| VIII | Channel Packs Are the Output Contract | Channel filter options come from the channel pack catalog; no change to packs. | Pass |
| IX | Model and Cost Ceilings | No model use. Shows IDR and USD actual cost from `usage_ledger` versus the admission estimate, per engine, supporting the per-run cost targets (UMKM about USD 0.14, enterprise hero at most about 1.7). | Pass |
| X | Observability and Auditability | Health computations emit spans (tenant, tier, section, cache hit, record counts, duration); workbook `wb-jr-dev` filled with doc 08 rows; exports and operator views audited; pre-check refusals now audited so refusals are countable; eval tile shows must-refuse correctness against the 100% target from the golden set. | Pass |
| XI | Security and Privacy (UU PDP) | No new secrets (allowlist is not a secret); managed identity unchanged; aggregates stay in Indonesia Central; operator view has no content, no member identities, no images; exports carry only aggregates and ids the tenant already owns; demo sessions never get operator access and remain read-only. | Pass |
| XII | Bahasa First, i18n From Day One | All copy in `messages/{id,en}.json` (`health.*`, `healthCard.*`, `ops.*`, `errors.*`) from the first commit; locale-aware Rp and USD formatting; seller card mobile-first; console and operator desktop-first. | Pass |
| XIII | Frozen Contracts, Minimal Tests, Real Azure | Contracts frozen in Phase 1 (OpenAPI fragment, response schemas, eval summary, config, audit patch, workbook lint); PR contract and cross-tenant tests without Azure; live checks on `dev`; no mock mode (recorded fixtures only feed reducers in tests); quota-safe (no image runs added). | Pass |
| XIV | Writing Style: No Em Dashes | Specs, copy, config and code checked by the repo em dash check. | Pass |

Post-design re-check (after Phase 1): unchanged, all Pass. Justified interpretations are recorded in Complexity Tracking.

## Project Structure

### Documentation (this feature)

```text
specs/013-brand-health-dashboard/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/           # Phase 1 output (OpenAPI fragment, schemas, audit patch, workbook, error codes, examples)
├── checklists/          # requirements.md, tenancy-and-metrics.md
└── tasks.md             # Phase 2 output (/speckit.tasks)
```

### Source Code (repository root)

```text
contracts/
├── health/{health-snapshot.v1,eval-summary.v1,health-config.v1}.schema.json, examples/
├── audit/audit-entry.v1.schema.json            # + 013 actions (patch merged)
└── openapi/api.snapshot.json                   # + 12 health paths

services/api/
├── app/
│   ├── api/v1/{brand_health.py, ops_brand_health.py}   # thin GET routes
│   ├── health/
│   │   ├── models.py              # pydantic response models (match schemas)
│   │   ├── query.py               # HealthQuery parse, normalize, option validation
│   │   ├── config.py              # load and validate health_metrics, value_model, ops_budget
│   │   ├── cache.py               # HealthCache (TTLCache, single flight, refresh throttle)
│   │   ├── sources.py             # tenant-prefixed projected Cosmos queries per record type
│   │   ├── reducers/{quality.py, refusals.py, safety.py, cost.py, credits.py, latency.py, engines.py, rules.py, approvals.py, value.py, percentiles.py}
│   │   ├── service.py             # HealthService (tenant sections, seller card, export dataset)
│   │   ├── eval_tile.py           # read and validate eval_summary docs
│   │   ├── ops.py                 # require_platform_ops, OperatorHealthService
│   │   └── telemetry.py           # jr.health.* spans
│   ├── rules/precheck.py          # 008 additive: PrecheckRefusalAudit on BLOCKER refusal
│   └── core/errors.py             # + 013 codes
├── config/{health_metrics.yaml, value_model.yaml, ops_budget.yaml}
├── scripts/{health_live_check.py, publish_eval_summary.py, validate_health_config.py}
└── tests/{contract,health,tenancy}/, tests/fixtures/health/

app/
├── (console)/console/health/page.tsx                    # overview with filters
├── (console)/console/health/rules/[ruleId]/page.tsx     # occurrences drill-down
├── (console)/console/page.tsx                           # + health strip (4 cards)
├── (seller)/app/page.tsx                                # + seller health card (Suspense)
└── (ops)/ops/{layout.tsx, health/page.tsx}              # operator area (ops flag required)
components/health/   # filter-bar, summary-row, quality-trends, slop-bands, fidelity-card, refusals-card, safety-card, cost-section, engine-table, rules-table, occurrence-table, approvals-section, value-tile, eval-tile, export-menu, metric-definitions-sheet, seller-health-card, small-n-hint
components/ops/      # ops-summary, tier-table, tenant-table, engine-quota-table, budget-card, workbook-link
lib/actions/health/      # get-tenant-health, get-options, get-engines, list-rules, list-occurrences, get-approvals, get-seller-card, get-eval, get-export-dataset
lib/actions/ops-health/  # get-overview, list-tenants, get-export-dataset
lib/health/{format.ts, query-params.ts, export.ts}       # locale formatting, searchParams codec, export-utils adapter
lib/auth/            # + platformOps flag at Entra staff sign-in (allowlist)
lib/api-client/internal-fetch.ts   # + X-JR-Platform-Ops for /api/v1/ops/* when flagged
lib/nav/             # console "Kesehatan Brand"; ops nav
messages/{id,en}.json    # health.*, healthCard.*, ops.*, errors.*

infra/
├── monitoring/wb-jr.workbook.json     # placeholder replaced (doc 08 rows)
└── hooks/postprovision.d/70_ops_workbook_url.py   # writes OPS_WORKBOOK_URL to azd env
docs/deployment/{00-conventions.md, 08-observability-and-operations.md}, .agent/docs/{architecture,backend,brand-guidelines}.md
```

**Structure Decision**: Follow the 001 to 012 vertical slices: a new read-only `health` api slice with reducers per metric family; one additive hook in the 008 pre-check path; console, seller and a new `(ops)` route group on the web side reusing the console shell. No new service, container app or Cosmos container.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|---|---|---|
| Justified interpretation of II: operator area reads aggregates across tenant partitions | Feature requires MII ops to see quota, cost and quality across tenants; tenant surfaces stay token-scoped | A platform tenant with an ops role would mix platform identity into tenant memberships and the switcher; workbook only lacks credits, approvals and ledger cost |
| In-process cache instead of a shared cache | Single api replica (00-conventions) makes it correct and cheap | Redis adds a resource and a secret; rollup docs add a second source of truth and backfill |
| Side-effecting GET for export (audit write) | Demo sessions are read-mostly and only allowlisted POSTs pass `internalFetch`; exports must still be audited | A POST export would need a demo allowlist change for a read operation |
| Recorded record fixtures in PR reducer and tenancy tests | Constitution requires contract and cross-tenant tests on every PR without Azure; fixtures only feed reducers and the 001 recording double | Live-only tests would not run on PRs; this is not a runtime mock mode |
