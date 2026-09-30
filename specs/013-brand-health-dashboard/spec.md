# Feature Specification: Brand Health Dashboard

**Feature Branch**: `013-brand-health-dashboard`

**Created**: 2026-09-30

**Status**: Draft

**Input**: User description: "Brand health dashboard per tenant and per tier: compliance rate first-pass and final, average loops, rubric and slop score trends, product fidelity pass rate, must-refuse rate, safety events, approvals/turnaround time, waivers, cost per run/asset in IDR and USD (actual from usage_ledger vs estimate), credits balance, latency p50/p95, per image engine breakdown, top violated rules with drill-down to runs/assets/audit, eval tile (golden set results, Guardian vs judge agreement kappa, blind A/B win rate) from 016 results. Enterprise console desktop view with filters (date range, brand, channel, engine) and export CSV/Excel/PDF (template export-utils); UMKM mobile simplified health card on home (credits, assets made, compliance, money saved estimate). Operator view across tenants for platform admins only (MII ops) with quota usage and cost vs budget. Built from design system StatCard, chart wrappers, DataTableShell; aggregates computed server-side from Cosmos with caching; tenant scoping and cross-tenant tests; App Insights workbook wb-jr-dev for ops. Out of scope: eval pipeline (016)."

## Overview

JagaRupa promises "yours and safe": on-brand, compliant campaign images at a known cost. Features 001 to 012 produce the evidence (runs, Guardian verdicts and slop scores, rule findings, product fidelity checks, safety outcomes, approvals, waivers, audit records, usage and credits) but nobody can see it at a glance. This feature turns that evidence into a **brand health dashboard**:

- **Enterprise console "Kesehatan Brand" (desktop)**: for Rina (Head of MarComm, economic buyer) and Sari (Compliance): first-pass and final compliance, average refine loops, rubric and slop score trends, product fidelity pass rate, refused briefs, safety events, approvals and turnaround, confirmations and waivers, cost per run and per asset (IDR and USD, actual versus estimate), credits, latency p50/p95, per image engine breakdown, top violated rules with drill-down to runs, assets and audit records, an estimated value tile, filters (date range, brand, channel, engine) and export to CSV, Excel and PDF.
- **Eval tile**: the latest golden-set results produced by feature 016 (first-pass and final compliance, must-refuse correctness, Guardian versus judge agreement as Cohen's kappa, blind A/B win rate versus raw `gpt-image-2`, per engine), read through a frozen contract. This is the "Proof" moment of the demo.
- **UMKM health card (mobile)**: a simple card on the seller home: credits left, assets made, compliance, and an estimated "money saved" figure, in plain Bahasa.
- **Operator view (MII ops, platform admins only)**: platform-wide health across tenants and tiers with quota usage, image engine throttling and cost versus budget, built only from aggregates (no tenant content), plus the App Insights workbook `wb-jr-dev` filled with the operational queries.

Depends on: feature 001 (tenancy from the session, tiers `umkm` and `enterprise`, roles `owner`, `marketing`, `designer`, `compliance`, `admin`, run lifecycle and states, `credit_balance` and `credit_entry` in `usage_ledger`, `audit_entry` with `g1.blocked`, minimal seller and console homes, console and seller shells, `internalFetch` demo policy, i18n in `messages/{id,en}.json`, error envelope), 002 (Cosmos `jr` containers, `appi-jr-dev`, `log-jr-dev`, workbook placeholder `wb-jr-dev` from `infra/monitoring/wb-jr.workbook.json`, budget `budget-jr-dev`, action group `ag-jr-dev`), 004 (brands `b-<ulid>`), 005 (`image_generation` records with served engine, render timing, safety action and throttling; `image_usage` entries with `costUsd`, `credits`, `priceTableVersion`; run `image.estimate` and `image.actual`; `config/image_pricing.yaml` with `fxIdrPerUsd`), 006 (campaign runs with `loopsUsed`, `loopCap`, `outcome`, `text_usage` entries, `campaign_result` with `costActual` and `findingsSummary`), 007 (`guardian_verdict` per subject, stage and attempt with `verdict`, `score`, `slopScore`, `judge`, findings with `gate`, rule id, severity and status; fidelity rule `SLP-C09`), 008 (rule findings with `ruleId`, `severity`, `packId`, `packVersion`; pre-check at admission; `rule_confirmation` with `status`), 009 (`composed_asset` per channel with `channelId`; channel pack catalog), 010 (`approval_request` with states, `decisions[]` and timestamps; clearances; `asset_audit_record` `aar-`; console approval and audit pages; overdue rule 2 working days), 011 (`final_asset` records), 012 (sub-brands with `parentBrandId`). Feature 016 (later) owns the golden-set eval pipeline and OpenTelemetry instrumentation standards; this feature defines the eval results contract that 016 publishes and the dashboard reads.

Sources of truth: `docs/research/technical/16-eval-and-observability.md` (headline metrics, targets, dashboard tiles), `docs/research/technical/20-anti-ai-slop.md` (slop score 0 to 100, pass 75, refine band 60 to 74, blind A/B with Wilson 95% CI, kappa), `docs/research/technical/22-model-selection.md` (per-engine cost and latency, FX 17,900), `docs/research/business/05-business-model-and-value.md` (value model, pilot KPIs), `docs/research/business/03-personas-and-jtbd.md` (Rina, Sari), `docs/research/99-synthesis.md` (L9 eval plan, feature list "brand health dashboard", demo script "Proof"), `docs/deployment/08-observability-and-operations.md` (workbook rows, queries Q1 to Q15, alerts), `docs/deployment/09-cost-and-teardown.md` (budgets, plans), `.agent/docs/brand-guidelines.md` (StatCard, chart wrappers, DataTableShell, PaginationBar).

### Terms

- **Health period**: the selected date range, bucketed by calendar day in `Asia/Jakarta`; presets 7, 30 and 90 days, custom ranges up to 90 days, default 30 days.
- **Campaign run in scope**: a campaign run (kinds `campaign` and `campaign_replay`) of the tenant created inside the period and matching the filters. Runs in state `cancelled`, and runs that failed for platform reasons (`failed` with a platform outcome code), are excluded from quality rates but counted in volume.
- **First-pass compliance**: share of completed in-scope campaign runs whose first Guardian verdict on the first candidate (stage `in_loop`, loop 0) is `pass`, meaning no refine loop was needed.
- **Final compliance**: share of completed in-scope campaign runs whose final-stage Guardian verdict on every composed asset is `pass` (loops exhausted or failed final gates count as not compliant).
- **First-time-right approval**: share of decided approval requests approved in round 1 with no `send_back` decision (the persona metric "approved by Compliance without changes").
- **Average loops**: mean `loopsUsed` over completed in-scope campaign runs.
- **Rubric score** and **slop score**: the final-stage Guardian `score` and `slopScore` (both 0 to 100), averaged per day for trends; slop reference lines at 60 and 75.
- **Product fidelity pass rate**: share of final-stage verdicts on generated composed assets with no open finding on the configured fidelity rule ids (`SLP-C09`, `PROD-01`, `PROD-02` and the pack rules mapped to them); subjects that were not generated (for example food delivery crops) are excluded.
- **Refused brief**: an admission attempt refused before any credit reservation or model call, by the input gate (`g1.blocked`) or by a BLOCKER pre-check finding. **Refusal rate** = refused briefs divided by (refused briefs plus admitted campaign runs).
- **Must-refuse correctness**: an eval-only metric from the golden set: the share of must-refuse golden briefs that were refused with the expected rule id (target 100%).
- **Safety event**: a recorded safety outcome in the period: Content Safety `needs_review` or `discarded` images, Guardian findings on the `safety` gate, and input gate blocks, deduplicated per run and subject.
- **Confirmation** and **waiver**: a MAJOR finding confirmed with a reason by a user (008) is a confirmation; a confirmation by a Compliance member that is countersigned (010) is a waiver. BLOCKER findings are never waivable.
- **Actual cost**: the sum of all `usage_ledger` usage entries of a run (image, text and knowledge usage) in USD, converted to IDR with the `fxIdrPerUsd` of the price table version recorded on the entries. **Estimate**: the IDR and USD estimate recorded on the run at admission.
- **Asset made**: a composed asset that reached the approved state in the period (seller approval for UMKM, final approval for enterprise).
- **Money saved (estimate)**: assets made multiplied by a configured baseline cost per asset, minus the actual cost of the runs that produced them, never below zero, always labelled "perkiraan" (estimate) with its method.
- **Eval summary**: one published result of a 016 golden-set evaluation run (dataset version, date, metrics, per tier and per engine), stored as platform data with no tenant content.
- **Operator**: an MII operations staff member on the configured platform operations allowlist; not a tenant role.

## Clarifications

### Session 2026-09-30

- Q: How are platform operators (MII ops) identified and what may the operator view show, given that the tenant comes only from the session? → A: A configured allowlist of staff identities (Entra ID) grants a platform operations flag in the verified session; operators use a separate operator area that shows only aggregates per tenant and tier (counts, rates, costs, quota usage), never briefs, images, findings text or asset content; every operator view and export is audited; demo sessions and tenant roles (including enterprise Admin) never get operator access (assumed, pending user review).
- Q: How fresh are dashboard numbers and how are they computed? → A: Computed on request server-side from the operational records for the selected period, cached per tenant and filter set for 5 minutes (operator view 15 minutes), with an "updated at" stamp and a manual refresh limited to once per 30 seconds; periods up to 90 days; no precomputed rollup store (assumed, pending user review).
- Q: How is Guardian versus judge agreement reported and what is the target? → A: Cohen's kappa on pass/fail between the in-loop Guardian and the independent judge (and human labels where 016 provides them), shown with raw agreement percent and sample size; target kappa at least 0.6, raw agreement at least 80% shown as a secondary reference (assumed, pending user review).
- Q: How is the UMKM "money saved" estimate calculated? → A: Assets made multiplied by a configured baseline price per asset (default IDR 35,000, the typical cost of hiring a freelance feed designer, versioned configuration with a source note) minus the actual cost of the producing runs, floored at zero, labelled "perkiraan" with a tap-to-read method; enterprise uses the doc 05 labor model values from the same configuration (assumed, pending user review).
- Q: What does the dashboard show for "must-refuse"? → A: Live data shows refused briefs (count, refusal rate and top refusal rule ids) from input gate blocks and BLOCKER pre-check refusals; the must-refuse correctness target of 100% is shown only in the eval tile from the 016 golden set, because live traffic has no ground truth (assumed, pending user review).
- Q: What budget does the operator view compare cost against? → A: A platform monthly budget in configuration mirroring `budget-jr-dev` (USD 150) compared with month-to-date actual cost from the usage ledger and a linear month-end forecast, with the 50/80/100% thresholds; per tenant, credits used this month versus the tenant's credit pool and an optional per-tenant monthly budget in the same configuration; labelled "from usage ledger, billing may differ" (assumed, pending user review).
- Q: Which "first-pass" does the headline compliance tile use? → A: Guardian first-pass compliance (loop 0 pass) is the headline tile; approval first-time-right (approved in round 1 without send-back) is shown separately in the approvals section, so both the eval definition (doc 16) and Rina's pilot KPI (doc 05) are visible without mixing them (assumed, pending user review).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Rina sees her brand's health at a glance with filters (Priority: P1)

Rina (Head of MarComm at Bank Nusantara Prima) opens "Kesehatan Brand" in the console. A row of summary cards shows first-pass compliance, final compliance, average loops, product fidelity pass rate, refused briefs, safety events, cost per asset (IDR with USD) and credits available, each with the change against the previous period of equal length. Below, trend charts show rubric and slop scores per day (slop reference lines at 60 and 75), compliance rates per day, and latency p50/p95. She narrows to the last 7 days, sub-brand "Prima Muda", channel `ig_feed_4x5` and engine `gpt-image-2`; every number and chart updates consistently.

**Why this priority**: This is the core value of the feature and the buyer's view: proof that output stays on brand and compliant at a known cost (doc 03 D4, doc 05 pilot KPIs).

**Independent Test**: With a tenant that has completed campaign runs in `dev`, open the page, compare each summary card with a direct count over the same records for the same period, apply each filter alone and together, and confirm totals match.

**Acceptance Scenarios**:

1. **Given** an enterprise tenant with completed campaign runs in the last 30 days, **When** any member opens the health page, **Then** the summary cards, trend charts and latency figures show values for the default 30-day period with the "updated at" time and the denominator (n) of every rate.
2. **Given** the health page, **When** the user selects a brand, channel, engine or date range, **Then** all cards, charts and tables reflect only matching records and the filter state is kept in the page address so the view can be shared with another member of the same tenant.
3. **Given** a rate whose denominator is below 5, **When** it is displayed, **Then** it shows the value with a "data belum cukup" (not enough data) hint instead of a trend delta.
4. **Given** a tenant with no runs in the period, **When** the page opens, **Then** an empty state explains that numbers appear after the first campaign and links to the Studio.
5. **Given** the page on a desktop at 1280 px wide in light or dark theme, **When** it renders, **Then** it uses the design system summary cards, chart wrappers and data tables with flat surfaces, and every chart has an accessible table alternative.

---

### User Story 2 - Sari drills from top violated rules to runs, assets and audit records (Priority: P1)

Sari (Compliance) looks at "Aturan paling sering dilanggar": a table of rule ids with severity, pack and version, occurrences, affected runs, share fixed automatically in post, confirmations and waivers, and the change against the previous period. She opens `REG-OJK-02` and sees each occurrence: date, brand, channel, engine, stage (pre-check, in-loop, final), status (open, fixed in post, resolved, confirmed, waived) and links to the run detail, the composed asset and the sealed audit record.

**Why this priority**: Rule-by-rule evidence is Sari's job to be done (doc 03) and the explainability promise of the Guardian.

**Independent Test**: Seed real findings by running campaigns that trigger known rules in `dev`, open the rules table, verify counts against the stored findings, open a rule and follow each link to the existing run, asset and audit pages.

**Acceptance Scenarios**:

1. **Given** findings in the period, **When** the rules table opens, **Then** it lists rule ids ordered by occurrences (ties by severity), paginated 20 per page, with the localized rule title and severity badge.
2. **Given** a rule row, **When** the user opens it, **Then** the occurrence list shows only this tenant's occurrences matching the filters, each with links to the run, the composed asset (when one exists) and the audit record (when sealed).
3. **Given** a finding that was fixed in post, **When** it appears, **Then** it is counted as an occurrence and shown with status "diperbaiki otomatis" and does not count as a final violation.
4. **Given** an occurrence whose run was deleted or whose asset is not yet sealed, **When** it is shown, **Then** the missing link is replaced by a localized "belum tersedia" label and no error is raised.

---

### User Story 3 - Each tenant sees only its own health data (Priority: P1)

Bu Sari's UMKM tenant and Bank Nusantara Prima share the platform. Nothing in either dashboard, drill-down, export or cache reveals the other's data, and a request that names another tenant's brand or rule occurrence behaves as if it did not exist.

**Why this priority**: Constitution II; the dashboard reads across every data type, so it is the widest leak surface in the product.

**Independent Test**: With two tenants holding data, call every health operation as tenant A with filters and identifiers taken from tenant B (brand ids, run ids, rule occurrence ids), confirm not-found or empty results, confirm cached results for identical filters never cross tenants, and confirm exports contain only tenant A rows.

**Acceptance Scenarios**:

1. **Given** tenant A signed in, **When** a request filters by a brand id of tenant B, **Then** the response is a not-found error with no data.
2. **Given** identical filters requested by tenant A and then tenant B within the cache window, **When** tenant B's response returns, **Then** it contains only tenant B values.
3. **Given** any tenant member including an enterprise Admin, **When** they call an operator operation, **Then** access is refused and the attempt is audited.

---

### User Story 4 - The eval tile shows golden-set proof (Priority: P1)

During the demo "Proof" segment, the presenter opens the health page of Nusantara Prima (or the operator view). The eval tile shows the latest golden-set run: dataset version and date, first-pass and final compliance, average loops, rubric and slop score, product fidelity pass rate, must-refuse correctness (for example 3 of 3, target 100%), safety violations, latency p50/p95, cost per asset, Guardian versus judge kappa with raw agreement and n, and blind A/B win rate versus raw `gpt-image-2` with its 95% confidence interval, plus a small per-engine table and the trend across dataset versions.

**Why this priority**: The eval tile is a Must in the synthesis feature list and the evidence judges look for.

**Independent Test**: Publish an eval summary that validates against the frozen contract into the platform store in `dev`, open the page, and verify each value, each target marker and the per-engine table; remove the summary and verify the empty state.

**Acceptance Scenarios**:

1. **Given** at least one published eval summary, **When** the tile renders, **Then** it shows the latest summary's values with targets (first-pass at least 50%, final at least 90%, average loops at most 1.8, must-refuse 100%, safety violations 0, kappa at least 0.6, A/B win rate above 60%) and marks each met or not met.
2. **Given** no eval summary yet (016 not delivered), **When** the tile renders, **Then** it shows "Belum ada hasil eval" and the rest of the dashboard works normally.
3. **Given** a summary that fails the contract validation, **When** the dashboard reads it, **Then** it is skipped, the previous valid summary is shown, and an operational warning is logged.
4. **Given** a UMKM seller, **When** they open the seller home, **Then** no eval tile is shown.

---

### User Story 5 - Bu Sari sees a simple health card on her phone (Priority: P2)

On the seller home, Bu Sari sees one card: credits left, assets made this month, a compliance figure in plain words ("9 dari 10 aset lolos pemeriksaan brand"), and "Hemat sekitar Rp 310.000" with a small "perkiraan" label she can tap to read how it is estimated. She can switch between "Bulan ini" and "30 hari".

**Why this priority**: Sellers need simple reassurance and value, not a dense dashboard (doc 20 UI guidance); it is lower than the enterprise proof because the seller home already shows credits (001).

**Independent Test**: On a mid-range Android phone over throttled 4G, sign in as a seller with completed runs, verify the card values against the records, toggle the period and read the method text.

**Acceptance Scenarios**:

1. **Given** a seller with approved assets this month, **When** the home loads, **Then** the card shows credits available, assets made, compliance as "X dari Y aset lolos", and the money saved estimate with the "perkiraan" label, within 2 seconds of the home content on 4G.
2. **Given** a new seller with no runs, **When** the home loads, **Then** the card shows credits available and an encouraging empty message instead of zeros for compliance and savings.
3. **Given** the card at 360 px wide, **When** it renders in Bahasa or English, **Then** no text is truncated and touch targets are at least 44 by 44 CSS pixels.

---

### User Story 6 - Cost, credits and engines: actual versus estimate (Priority: P2)

Rina checks the cost section: cost per run and per asset in IDR and USD, actual versus estimated (difference in percent), total spend in the period, credits consumed and available, and a per image engine table: runs, images, first-pass and final compliance, mean slop score, render latency p50/p95, cost per image and per run, fallbacks and throttled requests, safety discards.

**Why this priority**: Cost transparency is a constitution requirement (IX) and a buyer concern; engine choice is user-facing (005), so users need per-engine evidence.

**Independent Test**: Run campaigns on two engines in `dev`, then compare the cost and engine tables with the usage ledger entries and image generation records of those runs.

**Acceptance Scenarios**:

1. **Given** runs with ledger entries, **When** the cost section renders, **Then** actual cost per run equals the sum of that run's ledger usage entries and the IDR value uses the recorded exchange rate of those entries.
2. **Given** a run with no admission estimate, **When** actual versus estimate is computed, **Then** that run is excluded from the comparison and the excluded count is shown.
3. **Given** runs that switched engine during the run, **When** the engine table renders, **Then** images are attributed to the engine that served them and the run is attributed to its final served engine, with the switch counted as a fallback.

---

### User Story 7 - Approvals, turnaround and waivers (Priority: P2)

Rina and Sari see the approvals section: requests by state, median and 90th percentile turnaround from submission to final decision, overdue requests (older than 2 working days), first-time-right approval rate, top revision reasons, and counts of MAJOR confirmations and Compliance waivers by rule.

**Why this priority**: Lead time and first-time-right are Rina's journey metrics (doc 03 D4); waivers are an audit concern for Sari.

**Independent Test**: With approval requests in several states in `dev`, compare the section values to the stored approval requests and confirmations.

**Acceptance Scenarios**:

1. **Given** decided approval requests, **When** turnaround is computed, **Then** it uses submission time to the approve or reject decision in working hours shown as hours and days, and requests still open are listed as pending with their age.
2. **Given** waivers in the period, **When** the waiver count is opened, **Then** it lists the rule, confirmer role, countersigner and links to the approval review and audit record.
3. **Given** a UMKM tenant, **When** the seller card is shown, **Then** no approval workflow metrics appear (seller approval only counts toward assets made).

---

### User Story 8 - Export the current view (Priority: P3)

Rina exports the filtered view as CSV, Excel (one sheet per section) or PDF (header with tenant name, period, filters, generation time and estimate labels) for her monthly report.

**Why this priority**: Useful for reporting but not needed for the demo proof.

**Independent Test**: Export each format for a filtered view and compare every exported value with the on-screen values.

**Acceptance Scenarios**:

1. **Given** a filtered view, **When** the user exports Excel, **Then** the file has sheets for summary, trends, engines, rules, approvals and cost with the same values as the screen.
2. **Given** an export, **When** it completes, **Then** an audit entry records the format and filters (no values), and the file name contains the tenant slug and period.
3. **Given** a demo session, **When** the user exports, **Then** the export succeeds (read-only operation) and is audited as demo.

---

### User Story 9 - MII ops monitor all tenants, quota and budget (Priority: P2)

Andi from MII operations signs in with his staff account and opens the operator view. He sees platform totals and per tier (runs, first-pass and final compliance, refusal rate, safety events, latency p50/p95, cost per run), a tenant table (tier, plan, runs, credits used this month versus the credit pool, month-to-date cost, cost per run, safety events, last activity), image engine quota usage (requests, throttled share, fallbacks, peak per-minute rate against the configured limit), month-to-date cost against the platform budget with a month-end forecast and threshold markers, the eval tile, and a link to the `wb-jr-dev` workbook for traces and platform metrics.

**Why this priority**: Operations need one place to catch quota starvation, cost overruns and quality regressions across tenants; the workbook alone lacks ledger and credit data.

**Independent Test**: Sign in as an allowlisted operator in `dev`, compare tenant rows with each tenant's own dashboard totals, verify budget figures against the ledger, and confirm a non-allowlisted user and a demo session are refused.

**Acceptance Scenarios**:

1. **Given** an allowlisted operator, **When** they open the operator view, **Then** they see aggregates for all tenants and tiers and no brief text, image, finding text or asset link of any tenant.
2. **Given** month-to-date cost above 80% of the configured platform budget, **When** the view renders, **Then** the budget card shows the warning state and the forecast.
3. **Given** the workbook `wb-jr-dev` deployed, **When** the operator opens it from the link, **Then** it shows the operational rows (runs and pass rates, latency, loops and exit reasons, slop trend, throttling per deployment, per-engine latency and cost, safety blocks, SSE close reasons, platform metrics, top expensive runs) with tier, tenant and engine parameters.
4. **Given** a user not on the allowlist, **When** they request the operator view, **Then** they get "tidak punya akses" and the attempt is audited.

---

### Edge Cases

- A run spans the period boundary: runs are assigned to the period by creation time; costs and findings follow their run.
- Runs still `queued` or `running`: counted in volume as "in progress", excluded from rates, latency and cost per run.
- Runs with a blocked final gate but a best candidate returned (loops exhausted): count as not compliant, loops counted.
- Engine switch mid-run and preview engines: attributed per FR-029; preview engines are labelled "pratinjau".
- Price table version changes within the period: each entry converts with its own recorded rate; the dashboard shows the rate range used.
- A brand deleted or archived: historical records still count and show the stored brand name with an "arsip" label.
- Sub-brands: filtering a parent brand includes its sub-brands unless "hanya brand ini" is chosen.
- Very large tenants: periods beyond 90 days are refused with a localized message; tables paginate.
- Cache staleness after a new run: acceptable up to the cache window; manual refresh shows current values.
- Clock and timezone: day buckets in `Asia/Jakarta`; turnaround in working days uses the 010 overdue calendar.
- Missing ledger entries for a run (for example during a partial outage): the run is counted with "biaya belum lengkap" and excluded from cost averages; the excluded count is shown.
- An eval summary from a newer contract minor version: unknown fields are ignored; a different major version is skipped.
- Operator on the allowlist who is also a tenant member: the operator area and the tenant surfaces are separate; switching does not mix scopes.
- Rules whose pack version changed in the period: occurrences are grouped by rule id, with the versions seen listed.

## Requirements *(mandatory)*

### Functional Requirements

**Scope, access and tenancy**

- **FR-001**: The system MUST provide a tenant health view for every enterprise member (roles `marketing`, `designer`, `compliance`, `admin`) in the console, and a health card for UMKM owners on the seller home; no other role is needed.
- **FR-002**: All tenant health data MUST be scoped to the tenant of the verified session; tenant identity MUST NOT be accepted from filters, page addresses, request bodies or headers set by the browser.
- **FR-003**: Filter values that reference another tenant's brands, runs, assets or occurrences MUST behave as not found and return no data.
- **FR-004**: Cached health results MUST be keyed by tenant and the full normalized filter set and MUST never be served to another tenant.
- **FR-005**: Operator access MUST be granted only to identities on the configured platform operations allowlist, carried as a flag in the verified session; demo sessions and tenant roles MUST NOT receive operator access; refused attempts MUST be audited.
- **FR-006**: The operator view MUST contain only aggregate values per platform, tier, tenant and engine; it MUST NOT show brief text, prompts, images, finding text, asset links or member identities of tenants.
- **FR-007**: Every operator view load and every export (tenant or operator) MUST write an audit entry recording actor, scope, format and filters, without metric values.

**Period, filters and freshness**

- **FR-008**: Users MUST be able to choose a period (presets 7, 30, 90 days, or custom up to 90 days, default 30 days) with day buckets in `Asia/Jakarta`, and see the change against the previous period of equal length.
- **FR-009**: Enterprise users MUST be able to filter by brand (including sub-brands, with an option to exclude them), channel, and served image engine; filters combine with AND and are kept in the page address.
- **FR-010**: Filter option lists MUST come from the tenant's own brands, the channel catalog channels used by the tenant, and the tenant's allowed engines.
- **FR-011**: Health aggregates MUST be computed server-side from the operational records and cached for 5 minutes per tenant and filter set (operator view 15 minutes); every view MUST show the time the numbers were computed.
- **FR-012**: Users MUST be able to force a refresh at most once per 30 seconds per tenant (operator: per operator); extra requests return the cached result with a localized notice.
- **FR-013**: Every rate MUST show its denominator (n); rates with n below 5 MUST show a "data belum cukup" hint and no trend delta.

**Quality and compliance metrics**

- **FR-014**: The view MUST show first-pass compliance, final compliance and average loops over completed in-scope campaign runs as defined in Terms, with daily trends.
- **FR-015**: The view MUST show daily means of the final-stage rubric score and slop score with reference lines at 60 and 75, and the share of final verdicts in the slop bands (below 60, 60 to 74, 75 and above).
- **FR-016**: The view MUST show the product fidelity pass rate over generated final subjects using the configured fidelity rule id list; non-generated subjects MUST be excluded and counted separately.
- **FR-017**: The view MUST show refused briefs: count, refusal rate, split by input gate and pre-check, and the top refusal rule ids; each refusal MUST have a durable record (input gate `g1.blocked` audit entry, and a new pre-check refusal audit entry with the BLOCKER rule ids).
- **FR-018**: The view MUST show safety events in the period by source (image Content Safety, Guardian safety gate, input gate) and severity, deduplicated per run and subject, with drill-down to runs.
- **FR-019**: The view MUST show a top violated rules table from Guardian and rule findings (pre-check, in-loop, final), deduplicated by finding fingerprint per run, with severity, pack id and versions seen, occurrences, affected runs, share fixed in post, confirmations, waivers and change versus the previous period.
- **FR-020**: Users MUST be able to open a rule to list its occurrences (date, brand, channel, engine, stage, status) with links to the run detail, the composed asset and the sealed audit record where they exist, paginated 20 per page.
- **FR-021**: Rule titles and severities MUST come from the rules pack data and the localized rule messages; the dashboard MUST NOT hard-code rule wording.

**Approvals and waivers (enterprise)**

- **FR-022**: The view MUST show approval requests by state, median and 90th percentile turnaround from submission to the final approve or reject decision, overdue requests using the 010 overdue rule (2 working days, `Asia/Jakarta`), first-time-right approval rate and top revision reasons.
- **FR-023**: The view MUST show MAJOR confirmations and Compliance waivers by rule, with links to the approval review and the audit record; BLOCKER findings MUST never appear as waived.

**Cost, credits, latency and engines**

- **FR-024**: Actual cost per run MUST be the sum of the run's usage ledger entries (image, text and knowledge usage) in USD, with IDR converted per entry using the recorded price table exchange rate; runs with incomplete ledger entries MUST be excluded from averages and counted.
- **FR-025**: The view MUST show cost per run, cost per asset made (period actual cost divided by assets made) and total spend in IDR with USD, all labelled as computed from the usage ledger.
- **FR-026**: The view MUST compare actual cost with the admission estimate per run (mean difference in percent and the share of runs above estimate by more than 20%), excluding runs without an estimate and showing the excluded count.
- **FR-027**: The view MUST show credits available and reserved from the credit balance, and credits consumed, refunded and granted in the period from credit entries.
- **FR-028**: The view MUST show end-to-end run latency p50 and p95 (creation to end of completed runs) and queue wait p50, plus render latency p50 and p95 per engine.
- **FR-029**: The engine breakdown MUST attribute each image to the engine that served it and each run to its final served engine, and show per engine: runs, images, first-pass and final compliance, mean slop score, render p50/p95, cost per image and per run (IDR and USD), fallbacks, throttled requests, safety discards; preview engines MUST be labelled.

**Value estimate**

- **FR-030**: The view MUST show an estimated value: for UMKM, money saved = assets made times the configured baseline price per asset minus the actual cost of the producing runs, floored at zero; for enterprise, assets made times (configured baseline labor cost minus assisted labor cost per asset) minus actual cost; both labelled "perkiraan" with the method and configuration version available on demand.
- **FR-031**: Value model parameters (baseline prices, labor costs, exchange rate source note) MUST be versioned configuration data changeable without a code change.

**Eval tile**

- **FR-032**: The system MUST define a frozen eval summary contract that feature 016 publishes (dataset version, eval run id, timestamps, status, headline metrics, per tier, per engine, agreement kappa with raw agreement and n, blind A/B win rate with 95% interval, rater count and baseline, red-team attack success rate, report link) containing no tenant ids, run ids, brief text or images.
- **FR-033**: The enterprise health view and the operator view MUST show the latest valid eval summary with targets and met/not-met markers, per-engine values and the trend across dataset versions (up to the last 5); the seller card MUST NOT show it.
- **FR-034**: Invalid or incompatible eval summaries MUST be skipped with an operational warning; with no valid summary the tile MUST show an empty state without affecting other sections.
- **FR-035**: Eval targets MUST be configuration data: first-pass at least 50%, final at least 90%, average loops at most 1.8, rubric score at least 80, must-refuse 100%, safety violations 0, kappa at least 0.6, raw agreement at least 80% (secondary), A/B win rate above 60%, latency p50 under 60 s.

**UMKM health card**

- **FR-036**: The seller home MUST show one health card with credits available, assets made, compliance as "X dari Y aset lolos pemeriksaan brand" (final compliance in plain words) and the money saved estimate, for "Bulan ini" (default) or "30 hari".
- **FR-037**: The seller card MUST load independently of the rest of the home (the home never waits for it), show a skeleton while loading and hide failed values behind a retry control.
- **FR-038**: For a seller with no completed runs the card MUST show credits and an encouraging empty message instead of zero rates.

**Console presentation and export**

- **FR-039**: The console health page MUST be reachable from the console navigation ("Kesehatan Brand") for all enterprise roles, and the console home MUST show a compact row of four summary cards (first-pass compliance, final compliance, cost per asset, credits available) linking to it.
- **FR-040**: The page MUST be built from the design system summary cards, chart wrappers (theme tokens only), data table shell with pagination and page layout components, pure flat surfaces, light and dark themes, and an accessible table alternative for every chart.
- **FR-041**: Users MUST be able to export the current filtered view as CSV, Excel (one sheet per section) or PDF (header with tenant name, period, filters, generation time and estimate labels) with values identical to the screen.
- **FR-042**: All copy (labels, tooltips, empty states, method texts, export headers) MUST be in the i18n message files in Bahasa Indonesia and English; numbers and currency MUST be formatted per locale (Rp with thousand separators; USD with 3 decimals below 1 dollar).

**Operator view and workbook**

- **FR-043**: The operator view MUST show platform totals and per tier: runs, first-pass and final compliance, average loops, refusal rate, safety events, latency p50/p95, cost per run and per asset.
- **FR-044**: The operator view MUST show a tenant table (tenant name, tier, plan, runs, credits used this month versus the tenant's credit pool (used plus available), month-to-date cost, cost per run, final compliance, safety events, last activity), sortable and paginated, with a filter by tier.
- **FR-045**: The operator view MUST show image quota usage per engine: requests, peak requests per minute against the configured limit, throttled share, fallbacks and queue wait p95, in the period.
- **FR-046**: The operator view MUST show month-to-date platform cost from the usage ledger against the configured platform monthly budget, a linear month-end forecast, markers at 50, 80 and 100%, and per-tenant cost against an optional configured tenant budget, labelled "dari usage ledger, tagihan dapat berbeda".
- **FR-047**: The operator view MUST link to the App Insights workbook `wb-jr-dev`, and the workbook definition MUST be filled with the operational rows (runs and pass rates, latency p50/p95, cost per run in USD and IDR, loops histogram and exit reasons, slop trend with 60 and 75 lines, step latency, throttling per deployment, reasoning tokens and judge escalation per tier, per-engine latency, cost and throttling, safety blocks, SSE close reasons, platform metrics, top 10 most expensive runs) with parameters time range, tier, tenant and engine.
- **FR-048**: Workbook queries MUST read the `jagarupa.*` and `image.*` attribute names in use by 001 to 012 (tolerating the known naming variants until 016 standardizes them) and MUST NOT require new instrumentation from this feature.

**Data and observability**

- **FR-049**: This feature MUST NOT add a new operational store for aggregates; it reads existing records and stores only eval summaries (platform partition) and audit entries.
- **FR-050**: Pre-check refusals MUST write an audit entry (`rules.precheck_refused` with rule ids and severity, no text) through the 008 pre-check path, additively.
- **FR-051**: Health computations MUST emit spans with tenant, tier, section, cache hit or miss, record counts and duration, and a warning when a computation exceeds 5 seconds.
- **FR-052**: Metric definitions (sources, fidelity rule ids, safety sources, targets, value model, cache windows, period limits) MUST live in versioned configuration and be shown as "definisi metrik" on demand in the console.
- **FR-053**: The health operations MUST be read-only for the tenant (no changes to runs, findings, approvals or credits) and allowed for demo sessions, with the export audit write as the only side effect.
- **FR-054**: Each console section MUST load and fail independently: a section whose computation fails or exceeds 20 seconds MUST show a localized error with retry while the other sections stay visible.

### Key Entities

- **Health Query**: normalized period, filters (brand, include sub-brands, channel, engine), locale-independent; its hash plus tenant forms the cache key.
- **Tenant Health Snapshot**: computed result for one tenant and query: summary metrics with n and previous-period delta, daily series, slop bands, fidelity, refusals, safety events, cost and credits, latency, engine rows, approvals and waivers, value estimate, computed-at time, metric definitions version.
- **Rule Health Row** and **Rule Occurrence**: per rule id aggregate (severity, pack, versions seen, counts, statuses) and per occurrence reference (run, subject, stage, status, brand, channel, engine, links).
- **Seller Health Card**: credits available, assets made, final compliance X of Y, money saved estimate, period, computed-at time.
- **Eval Summary**: published by 016 in the platform partition; dataset version, eval run id, status, timestamps, headline metrics, per tier, per engine, agreement, A/B, red-team, report link; no tenant content.
- **Operator Health Snapshot**: platform and per tier totals, tenant rows (aggregates only), engine quota rows, budget status.
- **Health Configuration**: metric definitions, targets, value model, budgets, allowlist reference, cache windows; versioned.
- **Health Export Audit Entry** and **Pre-check Refusal Audit Entry**: additive audit actions.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Every summary value on the tenant view matches a direct count over the same records for the same period and filters (spot check of all summary cards and 3 filter combinations on `dev`: 100% match).
- **SC-002**: The tenant health page shows complete numbers within 3 seconds at the 95th percentile for a 90-day period at pilot scale (about 1,500 runs per month per tenant), and within 1 second when cached.
- **SC-003**: The seller health card appears within 2 seconds after the seller home content on a mid-range Android phone over 4G.
- **SC-004**: 0 cross-tenant leaks in the negative test suite (every health operation, filter, drill-down, export and cache path) and 0 operator accesses for non-allowlisted or demo sessions.
- **SC-005**: A buyer can answer "how compliant, how fast, how much per asset" from the first screen without scrolling at 1280 by 800 (usability check with 3 people: all 3 answer correctly within 1 minute).
- **SC-006**: A compliance user reaches the audit record of any listed rule occurrence in at most 2 clicks from the rules table.
- **SC-007**: Exported files match on-screen values for 100% of cells in the export check.
- **SC-008**: The eval tile shows a newly published valid eval summary within the cache window (at most 5 minutes) with all targets marked.
- **SC-009**: Actual cost per run on the dashboard matches the usage ledger sum for 100% of sampled runs and the IDR conversion matches the recorded rate.
- **SC-010**: MII ops can identify the top 3 tenants by month-to-date cost and any engine with a throttled share above 20% within 1 minute of opening the operator view.

## Assumptions

- Records from 001 to 012 exist as specified (runs, guardian verdicts, rule findings, confirmations, composed assets, approvals, audit records, usage ledger, credit entries, image generation records); this feature adds no instrumentation to them except the pre-check refusal audit entry.
- Feature 016 will publish eval summaries into the platform partition using the contract frozen here; until then the eval tile shows its empty state.
- The api runs as a single replica in `dev` (conventions), so an in-process cache is sufficient; if replicas increase, the cache stays correct but less effective.
- The default UMKM baseline price per asset (IDR 35,000) is a planning assumption (freelance feed design) marked unverified in configuration; enterprise labor values come from doc 05 (baseline variant IDR 330,000, assisted IDR 80,000 labor).
- The exchange rate is the one recorded on each usage entry (price table `fxIdrPerUsd` 17,900 today); no live rate is fetched.
- Demo tenants show real runs made in `dev` (rehearsals and golden-set runs); no synthetic history is seeded.
- The platform operations allowlist holds a handful of MII staff identities from the staff Entra ID tenant.

## Out of Scope

- The golden-set eval pipeline, rater tooling, A/B stimuli, red-team scans and OpenTelemetry instrumentation standards (feature 016).
- Automatic actions from the dashboard (pausing tenants, changing quotas, raising credits); operators use existing tools.
- Billing integration and invoices; Azure Cost Management API reads (the budget alert stays in Azure).
- Library usage dashboards and campaign performance metrics such as engagement or sales.
- Custom report builders, scheduled email reports and alert subscriptions for tenants.
- Precomputed rollup stores or a data warehouse.
