# Implementation Plan: Campaign Planner

**Branch**: `014-campaign-planner` | **Date**: 2026-09-30 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/014-campaign-planner/spec.md`

## Summary

Add a campaign planner ("Rencana Promo") for UMKM sellers on top of the 006 campaign engine. A versioned `moment_calendar.yaml` (frozen schema, validated in CI) holds Indonesian selling moments with `fixed`, `monthly_window` and `configured` date rules; Hijri and lunar dates come only from per-year configured entries with a `verified` flag. A new `planner` api slice resolves moment occurrences in the tenant's time zone, stores plans (`campaign_plan`, items embedded, max 24) in the `runs` container, builds one CampaignBrief per item (moment x product, channels, shared series look, `candidateCount: 1`), estimates each item with the 006/005 estimate and runs G1 and the 008 pre-check at confirmation. A single in-process `PlanDispatcher` (60 s tick, durable state on the plan, single api replica) admits due items one at a time through the normal 006 admission on behalf of the plan owner, so credits are reserved per item, the 001 fair queue and 005 rate limiters apply unchanged, and at most 1 plan item runs per tenant (only when the tenant is idle) and `PLANNER_GLOBAL_MAX_INFLIGHT` (default 1) platform wide. Item states are reconciled from run terminal callbacks and 010 approval states; live progress reuses the existing run events SSE. A code-only series check (Pillow color metrics plus 007 fingerprints) reports consistency and near-duplicates as advice. Reminders are 010 in-app notifications with deterministic ids for dedupe. The web side adds mobile-first planner pages under `/app/planner` with Server Actions only.

## Technical Context

**Language/Version**: Python 3.12 (uv) for `services/api`; TypeScript 5 with Next.js 16 App Router and React 19; JSON Schema 2020-12 and OpenAPI 3.1 for contracts.

**Primary Dependencies**: api: existing 001 `TenantContext`, `RunService`, `FairQueue`, credit ledger, `input_gate`; 006 `CampaignAdmission`, `campaign/plan.py` estimate, campaign options; 005 `ImageService.estimate` and `resolve_engine`; 007 output fingerprint repository and CIEDE2000 helper; 008 `RulesPrecheck`; 010 `NotificationService`, `AuditService`, approval repository; 011 style memory (`find_similar_assets` scope `approved`); `pyyaml`, `pydantic` v2, `zoneinfo` (stdlib), `Pillow` and `numpy` (already used by 006/007). Web: design system (`PageContainer`, `PageHeader`, `StatCard`, `DataTableShell`, Radix sheet, tabs, toggle group), next-intl, existing `use-run-events.ts` hook and 006 timeline renderers.

**Storage**: Cosmos `jr/runs` (HPK `/tenantId,/id`): new doc type `campaign_plan` (`pl-`) with embedded items (`pi-`), `seriesCheck` cache and `nextDueAt`; run docs gain `campaign.plan` linkage. Cosmos `jr/tenants`: `planner_settings` (id `planner-settings`) and `custom_moment` (`cm-`). Cosmos `jr/approvals`: 010 `notification` docs with new kinds (deterministic ids). Cosmos `jr/audit`: 4 new actions. Config YAML in `services/api/config/`: `moment_calendar.yaml`, `planner.yaml`. No new container, no Blob writes.

**Testing**: PR, no Azure: contract tests (OpenAPI snapshot with 20 planner operations, all 014 schemas and examples valid, calendar YAML valid against `moment-calendar.v1`, merged CampaignBrief, notification and audit patches keep earlier examples valid, no `anyOf`/`oneOf` lint, no new run event types), occurrence resolver tests on the calendar data (fixed, monthly window, configured, missing year, time zones, year boundary), dispatcher tests with the 001 recording Cosmos double and a fake clock (one item per tenant, idle rule, global cap, idempotent claim, waiting credits, retry once), series check metric tests on small fixture images (test inputs, not a runtime mode), cross-tenant negative suite, demo policy tests, i18n parity, em dash check. Live on `dev` (manual and merge to `main` only): `tests/live/test_planner_live.py` confirms a 1-item plan with "Buat sekarang" on manual dispatch only (one image run); the Playwright happy path creates, estimates, confirms (scheduled, far window) and cancels a plan with no image run.

**Target Platform**: `ca-jr-api` (internal ingress, 1 replica, Indonesia Central) running the dispatcher and reminder job; `ca-jr-web`; mid-range Android Chrome (360 px) first, desktop Chromium and Edge.

**Project Type**: Web application (Next.js at repo root, FastAPI in `services/api`).

**Performance Goals**: calendar view under 1 s (resolved from in-memory calendar plus 2 small tenant docs); plan create with 24 items under 2 s; estimate for 24 items under 3 s (parallel 006 estimates, cached price tables); confirm with G1 and pre-check for 24 items under 8 s; dispatcher tick under 2 s for 100 active plans; series check under 5 s for 24 items (cached by input hash); 12-item plan terminal within 60 min at 5 images per minute.

**Constraints**: tenant only from the session (dispatcher uses the plan owner's re-resolved membership); no bypass of fair queue, credits or rate limiters; no new run event type; no model calls in planner code paths (the item runs call models through 006); Hijri and lunar dates never computed; flat schemas; single api replica (in-process dispatcher lock); Bahasa first; pure flat Fluent 2 UI; no em dashes; quota-safe CI (0 extra image runs on PR, e2e adds none).

**Scale/Scope**: 7 user stories, 58 FRs; 20 api operations; 5 seller pages (calendar, new plan wizard, plan detail, planner settings, custom moments); 2 config files; 1 new Cosmos doc type in `runs`, 2 in `tenants`; 3 notification kinds; 4 audit actions; pilot scale about 50 tenants, at most 3 active plans each, 24 items per plan.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| # | Principle | How this plan complies | Status |
|---|---|---|---|
| I | BFF Boundary and Thin Proxies | All planner reads and mutations are Server Actions in `lib/actions/planner/` via `internalFetch`; no new Route Handler (live item progress reuses the existing `app/api/v1/runs/[id]/events` SSE proxy); thin FastAPI router `api/v1/planner.py`; generation is the existing background campaign run (202 per item); the dispatcher and reminder job are background tasks, never request work. | Pass |
| II | Tenancy From the Token | Tenant from `TenantContext`; plans and items in `/tenantId` partitions; ids of other tenants return `NOT_FOUND`; item briefs validated against the tenant's products, presets and references; run plan linkage set only server-side; the dispatcher resolves the plan owner's membership on every admission and stops for suspended tenants; per-tenant fairness kept (1 plan item per tenant, only when idle, credits reserved at admission and settled at the end); cross-tenant negative suite (FR-049). The dispatcher's cross-partition "due plans" query is a system scan like 001 recovery (Complexity Tracking). | Pass |
| III | Rules as Data, Code Before Models | Moments, dates, windows, lead times, reminder offsets, limits and series check weights are versioned YAML with frozen schemas; unverified dates carry `verified: false` and are labelled "perkiraan"; pre-check uses 008 packs unchanged; BLOCKER blocks confirmation, MAJOR needs a recorded per-item confirmation; no tier anywhere. | Pass |
| IV | Real Product Fidelity (Composite-Back) | Items run the unchanged 006 workflow (composite-back, food delivery real photo only, marketplace cutout on white); the planner never touches product pixels. | Pass |
| V | Brand Guardian Order | Every item passes the unchanged 007 gates (loop cap 2, borderline escalation); the series check is advice and never changes verdicts; each item needs its own 010 seller approval; no approve-all, no auto-publish. | Pass |
| VI | Exact Text Is Typeset, Never Generated | Promo prices, periods and labels flow into the 006 brief and are typeset by the 009 Composer; moment names never go to the image engine; halal toggle stays governed by 004 certificates. | Pass |
| VII | Anti AI-Slop by Construction | No free prompt box; shot specs still validated by 006; one brand style preset per series (preset from the Brand Kit); sameness handled by 007 `SLP-C08` plus the plan-level near-duplicate check (doc 20 technique 20); UI follows Fluent 2 pure flat with no sparkle icons, gradients or emoji icons. | Pass |
| VIII | Channel Packs Are the Output Contract | Channels offered from the 006 options and 009 channel pack catalog; items pass channels unchanged to the Composer. | Pass |
| IX | Model and Cost Ceilings | No new model use; items use `candidateCount: 1` (cheaper than N = 4), quality `low`/`medium` unchanged; per-item and total IDR and credit estimate before confirmation; credits reserved per item at admission; usage recorded by the item runs in `usage_ledger`; plan items throttled to protect the 5 images per minute quota (R02). | Pass |
| X | Observability and Auditability | `jr.planner.*` spans with `jagarupa.tenant`, `jagarupa.plan`, `jagarupa.run`, outcome; audit actions `plan.confirmed`, `plan.edited`, `plan.cancelled`, `plan.item_cancelled`; item run audit records reference plan, item and calendar version. | Pass |
| XI | Security and Privacy (UU PDP) | No new secrets or identities; data stays in Indonesia Central; custom moment names and occasion labels pass G1 and never reach traces or notifications; demo sessions limited (3 items, 1 active plan) through an explicit allowlist extension, custom moments and settings refused for demo. | Pass |
| XII | Bahasa First, i18n From Day One | All copy in `messages/{id,en}.json` (`planner.*`, `moments.*`, `errors.PLAN_*`, `notifications.*`) from the first commit; mobile-first agenda (360 px) and desktop month grid; locale-aware dates and Rupiah. | Pass |
| XIII | Frozen Contracts, Minimal Tests, Real Azure | Contracts frozen in Phase 1 (OpenAPI fragment, calendar, plan, estimate, series check, settings, custom moment schemas, 3 additive patches); PR contract, resolver, dispatcher and cross-tenant tests without Azure; live test and e2e on `dev` only; no mock mode; e2e adds no image run. | Pass |
| XIV | Writing Style: No Em Dashes | Spec, contracts, config, copy and code checked by `scripts/check-no-em-dash.sh`. | Pass |

Post-design re-check (after Phase 1): unchanged, all Pass. Justified interpretations are recorded in Complexity Tracking.

## Project Structure

### Documentation (this feature)

```text
specs/014-campaign-planner/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/           # Phase 1 output (OpenAPI fragment, schemas, patches, error codes, examples)
├── checklists/          # requirements.md, scheduling-credits-tenancy.md, ux-calendar.md
└── tasks.md             # Phase 2 output (/speckit.tasks)
```

### Source Code (repository root)

```text
contracts/
├── planner/{moment-calendar.v1,calendar-view.v1,campaign-plan.v1,plan-estimate.v1,series-check.v1,planner-settings.v1,custom-moment.v1}.schema.json, examples/
├── campaign/campaign-brief.v1.schema.json      # + 014 patch merged (occasions, occasionLabel, candidateCount)
├── approval/notification.v1.schema.json        # + 014 kinds merged
├── audit/audit-entry.v1.schema.json            # + 014 actions merged
└── openapi/api.snapshot.json                   # + 20 planner operations

services/api/
├── app/
│   ├── api/v1/planner.py                       # thin routes
│   ├── planner/
│   │   ├── models.py                           # pydantic: Plan, PlanItem, SeriesLook, Occurrence, Settings, CustomMoment
│   │   ├── calendar.py                         # load + validate moment_calendar.yaml, version
│   │   ├── occurrences.py                      # resolve occurrences per range and time zone (fixed, monthly_window, configured)
│   │   ├── settings.py                         # planner settings + custom moments service (G1 on names)
│   │   ├── briefs.py                           # item brief builder (occasion mapping, defaults, series look, N = 1)
│   │   ├── service.py                          # PlanService: create, edit (etag), confirm, cancel, start now, retry
│   │   ├── estimate.py                         # per-item 006 estimate, totals, coverage, staleness key
│   │   ├── precheck.py                         # G1 + 008 pre-check per item, MAJOR confirmations
│   │   ├── dispatcher.py                       # PlanDispatcher tick: due query, idle check, global cap, claim, admit
│   │   ├── reconcile.py                        # run terminal hook + approval state -> item state, retry policy
│   │   ├── series_check.py                     # code metrics + 007 fingerprints, cache by input hash
│   │   ├── reminders.py                        # reminder job: moment_upcoming, plan_items_waiting, plan_item_attention
│   │   ├── repository.py                       # campaign_plan docs (runs), settings and custom moments (tenants)
│   │   └── telemetry.py                        # jr.planner.* spans
│   ├── campaign/admission.py                   # + origin=plan, candidateCount, plan linkage, revisionOf -> plan item link
│   ├── campaign/plan.py                        # + honor candidateCount (<= profile nDefault, 006 FR-038 still reduces)
│   ├── approval/notifications.py               # + 3 kinds, create_if_absent(deterministic id)
│   ├── runs/service.py                         # + terminal callback registry (planner subscribes)
│   └── core/errors.py                          # + planner codes
├── config/{moment_calendar.yaml, planner.yaml}
├── scripts/{validate_moment_calendar.py, seed_demo_plan.py, run_planner_reminders.py}
└── tests/{contract,planner,tenancy}/, tests/live/test_planner_live.py

app/(seller)/app/planner/
├── page.tsx                  # calendar (month/quarter agenda, desktop grid)
├── new/page.tsx              # wizard: moments -> products -> channels -> look -> review/confirm
├── [planId]/page.tsx         # plan detail: items by moment, states, live item, series check, cancel
├── settings/page.tsx         # time zone, province, reminders
└── moments/page.tsx          # custom moments
components/planner/           # moment-agenda, month-grid, moment-chip, occurrence-sheet, wizard-steps, product-picker (reuses 006),
                              # channel-picker (reuses 006), series-look-card, item-card, item-brief-sheet, estimate-summary,
                              # coverage-note, precheck-list, plan-progress, live-item-panel, series-check-card, cancel-dialog, review-nav
lib/actions/planner/          # calendar, settings, custom-moments, plans (create, get, list, patch, delete), estimate, precheck,
                              # confirm, cancel, item-start-now, item-cancel, item-retry, series-check
lib/demo/demo.config.ts       # + planner POST/PATCH/DELETE allowlist, demo plan limits
lib/nav/                      # seller nav "Rencana"
messages/{id,en}.json         # planner.*, moments.*, notifications.planner.*, errors.PLAN_*
e2e/planner.spec.ts           # merge-only: create, estimate, confirm scheduled, cancel (0 image runs)
docs: .agent/docs/{architecture,backend,folder-structure}.md, docs/architecture/overall-flow.md (planner flow)
```

**Structure Decision**: One new `planner` vertical slice in the api and one seller route section on the web, following 001 to 013. The planner composes existing services (006 admission and estimate, 008 pre-check, 010 notifications and audit, 007 fingerprints) through their public service interfaces and adds three small additive hooks (run terminal callback, admission origin and linkage, notification kinds). No new container app, container, queue or scheduler service.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|---|---|---|
| Justified interpretation of II: dispatcher and reminder job run cross-partition system queries (active and due `campaign_plan` docs; tenants with reminders) and act for the plan owner | Scheduled work has no live user request; each admission re-resolves the owner's membership and uses that tenant only | Per-request scheduling cannot start items when the seller is offline; a separate scheduler service adds infra without benefit at pilot scale |
| In-process dispatcher (single api replica) | 00-conventions fixes `ca-jr-api` at max 1 replica with an in-memory run registry; plan state is durable so restarts only delay | Container Apps Jobs or a queue add resources and identities; Durable Functions is a new platform |
| Additive changes to 006 admission, 010 notifications and 001 run service | Planner items must be ordinary campaign runs (credits, queue, Guardian, approval unchanged) | A separate "batch" run kind would duplicate the workflow and bypass the tested admission path |
| Fixture images in PR series check tests | Constitution requires tests without Azure; fixtures only feed metric functions | Live-only metric tests would not run on PRs; not a runtime mock mode |
