# Research: Campaign Planner

Phase 0 decisions. Every Technical Context unknown is resolved here. Format: Decision, Rationale, Alternatives considered.

## R1. Moment calendar as versioned YAML with three date rules

- **Decision**: `services/api/config/moment_calendar.yaml` with `version` (for example `2026.10.1`), `publishedAt`, `moments[]` and per moment a `rule` enum: `fixed` (`month`, `day`), `monthly_window` (`startDay`, `endDay`, `endMonthOffset`), `configured` (`dates[]` of `{year, date, endDate?, verified, source}`). Validated at load and in CI against `contracts/planner/moment-calendar.v1.schema.json`; the file ships with the api image, so CI blocks invalid versions and, should one reach a deployment, the api readiness probe fails and Container Apps keeps the previous revision serving. A data change is a reviewed PR, not a code change.
- **Rationale**: Constitution III (rules as data, versioned) and the feature text (Hijri dates configured, not guessed). Three rules cover every listed moment: fixed twin dates and holidays, the payday window, and per-year Hijri or lunar dates (Ramadan, Lebaran, Imlek, Nyepi).
- **Alternatives considered**: computing Hijri dates with a library (rejected: Indonesian dates follow government isbat and SKB decrees, which differ from astronomical calculations by a day); a Cosmos-editable calendar with an admin UI (rejected: no operator editor in scope; YAML review is enough for pilot).

## R2. Initial calendar content and sources

- **Decision**: Seed version covers 2026 and 2027: Gajian (25 to 1), 9.9, 10.10, 11.11, 12.12, Natal (25 Dec), Tahun Baru (1 Jan), 17 Agustus as `fixed`/`monthly_window`; Imlek, Ramadan (start), Lebaran (Idul Fitri) and Nyepi (Bali) as `configured`. Configured entries for 2027 are entered by the team from the SKB 3 Menteri 2027 holiday decree and Kemenag announcements; until confirmed they are `verified: false` with a source note. No date is typed from memory into code or tests; tests use their own fixture calendar.
- **Rationale**: Doc 08 lists the moments and marks 2027 dates as estimates. Keeping sources explicit makes "perkiraan" labels honest (FR-004).
- **Alternatives considered**: leaving all configured dates empty until official (rejected: Imlek and Ramadan 2027 fall inside a quarter plan starting December; sellers need an estimate labelled as such).

## R3. Occurrence resolution and time zones

- **Decision**: `occurrences.resolve(calendar, customMoments, settings, fromMonth, months)` returns `Occurrence {occurrenceId, momentId, source (calendar, custom), date, endDate, windowStart, windowEnd, leadStart, latestStart, verified, dateStatus (set, unverified, unset), year, month}` computed with `zoneinfo` in the tenant time zone (default `Asia/Jakarta`). `occurrenceId` is deterministic: `{momentId}:{YYYY-MM-DD}` (monthly moments get one per month). Regional moments are included only when `settings.province` is in the moment's `provinces`.
- **Rationale**: Deterministic ids let plans, reminders and dedupe refer to the same occurrence across calendar versions; if a version moves the date, the item's stored occurrence is re-resolved by `momentId` and year (FR-006).
- **Alternatives considered**: storing UTC timestamps only (rejected: date-only semantics per local calendar day are what sellers see).

## R4. Plan storage and concurrency

- **Decision**: One `campaign_plan` document per plan in `jr/runs` (HPK `/tenantId,/id`), items embedded (max 24, well under the 2 MB limit), `_etag` optimistic concurrency on every change (`If-Match` from the client, `PLAN_STALE` on 412). Denormalized `nextDueAt` (earliest eligible time of any schedulable item) and `state` support the dispatcher query.
- **Rationale**: Plans are small and edited as a unit; one document gives atomic edits and cheap reads. The `runs` container already holds 006 per-run documents under the tenant partition.
- **Alternatives considered**: separate item documents (rejected: multi-document edits need transactional batch across ids in the same partition; possible, but more code for no pilot benefit); a new container (rejected: 002 infra change).

## R5. Dispatcher design

- **Decision**: `PlanDispatcher` asyncio task started in the FastAPI lifespan, tick every `PLANNER_TICK_S` (60). Each tick: (1) system query `SELECT c.id, c.tenantId FROM c WHERE c.type='campaign_plan' AND c.state='active' AND c.nextDueAt <= @now`; (2) count plan items in flight platform wide from the in-memory run registry (runs with `campaign.plan` set and non-terminal); stop when at `PLANNER_GLOBAL_MAX_INFLIGHT` (1); (3) for each due plan in order of `nextDueAt`: resolve the owner's `TenantContext` (membership active, tenant not suspended), skip if the tenant has any queued or running run (registry + 001 run query), pick the first eligible item (latest start, moment date, item order), claim it by writing `item.state = admitting`, `attempt += 1`, `claimToken` with `If-Match`, then call `CampaignAdmission.admit(ctx, brief, origin="plan", plan_link)`; map the result to `queued` (runId) or `waiting_credits` / `needs_attention`. A claim left in `admitting` for more than 2 ticks (crash) is released back to `scheduled` after checking no run exists for that attempt. The run terminal callback triggers an extra tick so the next item starts without waiting up to 60 s (keeps a 12-item plan within 60 minutes, SC-003). Before admitting, the item estimate is recomputed; if its maximum credits exceed the confirmed item estimate the item becomes `needs_attention` with `PLAN_ESTIMATE_CHANGED` (constitution IX: no run starts on a cost the owner has not seen).
- **Rationale**: Meets FR-021 to FR-027 without bypassing admission; the idle rule keeps the 001 per-tenant limit (1 active, 3 queued) and gives interactive runs priority; the global cap leaves the second global run slot (001 `RUN_GLOBAL_CONCURRENCY` 2) for interactive runs, protecting the 5 images per minute quota (R02).
- **Alternatives considered**: enqueue all items at confirm (rejected: 001 caps queued runs at 3 per tenant, restart recovery fails all queued runs, and it reserves credits too early); Container Apps scheduled job (rejected: new resource and identity, and it would need its own run registry view).

## R6. Admission on behalf of the owner and linkage

- **Decision**: `CampaignAdmission.admit` gains an `origin` (`studio`, `plan`, `revision`) and an optional server-only `PlanLink {planId, itemId, attempt, calendarVersion}` stored on the run as `campaign.plan`. The HTTP `POST /api/v1/runs` path never accepts a plan link. When a Studio run carries `revisionOf` (010) and that approval belongs to a run with `campaign.plan`, admission copies the link with `origin=revision` (FR-039, FR-048). The 006 audit record includes the link (FR-054).
- **Rationale**: Keeps one admission path (G1, pre-check, credits, queue) and makes plan membership unforgeable by the browser.
- **Alternatives considered**: a `planItemId` field in CampaignBrief (rejected: browser-submitted briefs could claim foreign items; ownership checks would be spread across features).

## R7. Candidate count 1 and pick skip

- **Decision**: Additive CampaignBrief field `candidateCount` (enum 1, 2, 4; default absent = profile `nDefault`). 006 `plan.py` uses `min(candidateCount, nDefault)` and still applies FR-038 reductions. Plan items always send 1, so 006 FR-039 skips the pick step. Studio may expose it later; this feature does not change the Studio form.
- **Rationale**: Series look needs one preset; 006 requires N candidates to differ in preset. Cost per item drops (1 low draft instead of 4).
- **Alternatives considered**: a plan-only profile override on the run (rejected: hidden policy branch; the brief field is explicit and auditable).

## R8. Occasion mapping

- **Decision**: Additive CampaignBrief occasions `twin_9_9`, `twin_10_10`, `local_event`, plus `occasionLabel` (max 40, G1 screened) required when occasion is `local_event`. Calendar moments carry `occasion` (existing values for payday, harbolnas, ramadan, lebaran, hut_ri_17_agustus, natal, imlek, tahun_baru). Regional moments and custom moments map to `local_event` with their localized name as label. 006 `brief_catalog.yaml` gains the two twin dates.
- **Rationale**: The 006 enum lacks 9.9, 10.10 and local events named in the feature; the Copywriter needs the moment name for native Bahasa copy.
- **Alternatives considered**: occasion `none` plus key message (rejected: loses the occasion context the Brief agent uses).

## R9. Estimate and coverage

- **Decision**: For each item call the 006 estimate service in process (`CampaignEstimate.for_brief(ctx, brief)`) with bounded concurrency 6; totals are sums of `maxCredits`, `typicalIdr`, `typicalUsd`. `coverage` walks items in dispatch order subtracting `maxCredits` from `available` (ledger balance) and returns `coveredCount`. The estimate response carries `estimateKey` = hash of price table version, engine resolution and item briefs; confirm requires the current key (`PLAN_ESTIMATE_STALE`). Expected duration = items x `typicalItemMinutes` (config, default 4) spread by the dispatcher cadence.
- **Rationale**: Reuses 005/006 semantics exactly (FR-016, FR-018); a key prevents confirming on stale prices.
- **Alternatives considered**: a separate planner price model (rejected: two sources of truth for cost).

## R10. Confirmation checks

- **Decision**: `precheck` endpoint runs G1 (free text: facts, claims, key message, promo headline, occasion label) and the 008 pre-check per item, returning findings per item; confirm re-runs them only for items changed since the last precheck (content hash) and requires every MAJOR rule id to be listed in the item's `confirmedMajorRuleIds`. Findings are stored on the item (rule ids, severities, pack versions, no free text). Admission re-checks authoritative at start (FR-025).
- **Rationale**: Fail fast at planning time, stay correct at run time when packs change.
- **Alternatives considered**: checking only at admission (rejected: the seller would learn of blocked items days later).

## R11. Item state reconciliation

- **Decision**: `RunService` gets a terminal callback registry; the planner registers `on_run_terminal(run)` that updates the linked item (`ready` when a result with approval `pending_approval` exists, `needs_attention` for safety or content refusals, retry once for `SYSTEM_RESTART` and transient 005 codes, `cancelled` for cancellations). Approval transitions (`approved`, `changes_requested`) are read on plan read and reconciled in the dispatcher tick from 010 approval requests by `approvalId` (no 010 change beyond notifications). Plan state becomes `completed` when every item is terminal (`approved`, `cancelled`, `missed` past its moment, or `needs_attention` past its moment).
- **Rationale**: Callbacks give prompt updates; tick reconciliation repairs anything missed during restarts.
- **Alternatives considered**: subscribing to run events (rejected: events have 7-day TTL and are per run).

## R12. Series look and style references

- **Decision**: `SeriesLook {presetId, styleReferenceAssetIds[0..2], useStorePhotos, imageEngine, allowFallback}`. Proposed references: 011 `find_similar_assets` with scope `approved` for the brand, top 2 by similarity to the preset exemplar; the seller can change or clear them. Item briefs set `presetId`, `styleReferenceAssetIds`, `styleMemory: false` (011 patch), `useStorePhotos`, `imageEngine`, `allowFallback`. At admission, a reference no longer approved or deleted is dropped by 011 validation; the planner pre-filters to avoid refusals and records a notice on the plan.
- **Rationale**: Doc 08 idea 7 (look recipe plus reference images) with existing 006 and 011 fields; `styleMemory: false` keeps every item on the same references.
- **Alternatives considered**: anchor item approval (rejected by clarification).

## R13. Series check metrics

- **Decision**: Inputs are the chosen base image of each item's latest attempt (006 `best` candidate working image, read through tenant-scoped storage) and the 007 output fingerprints (embedding and 64-bit pHash) for those candidates; when a fingerprint rolled out of the brand's last 30, pHash is recomputed locally and the embedding is marked unavailable. Metrics: preset match share (items with the series preset), palette spread (mean pairwise CIEDE2000 between the 5 dominant Lab colors, k-means on a 256 px thumbnail), brightness spread (std of mean L*), contrast spread (std of L* std). Score = 100 minus weighted normalized penalties (weights and caps in `planner.yaml`), clamped 0 to 100; target 70. Near-duplicates: pairs with cosine at least 0.92 and pHash distance at most 10 (007 thresholds). Result cached on the plan by input hash.
- **Rationale**: Code-only, zero model cost (FR-034 to FR-036), reuses 007 thresholds and helpers.
- **Alternatives considered**: vision-model consistency judgment (rejected: cost and clarification chose advice only).

## R14. Reminders

- **Decision**: `ReminderJob` runs in the dispatcher loop once per tick after 08:00 tenant local time. Tenants considered: those with planner settings or an active plan (system query). Kinds: `moment_upcoming` at offset 14 days for calendar moments without covering active items (reminders on); `plan_items_waiting` at offset 3 days for moments with items in `ready`; `plan_item_attention` on item transitions (created by the reconcile path, immediate). Notification id = `n-` + base62(sha256(tenantId, kind, occurrenceId or itemId+state))[:24]; `create_if_absent` makes them idempotent. Params: moment name key, date, counts, plan id; never custom moment names (the title uses a generic key "Momen kamu" for custom moments).
- **Rationale**: 010 FR-034 content rules; deterministic ids give "at most once" without marker docs (FR-041).
- **Alternatives considered**: marker documents per reminder (rejected: more writes, same effect).

## R15. Demo policy

- **Decision**: `lib/demo/demo.config.ts` allowlist adds `POST /api/v1/planner/plans`, `PATCH|DELETE /api/v1/planner/plans/{id}`, `POST /api/v1/planner/plans/{id}/{estimate,precheck,confirm,cancel}`, `POST /api/v1/planner/plans/{id}/items/{itemId}/{start-now,cancel,retry}`. The api enforces `DEMO_PLAN_LIMIT` (3 items, 1 active plan) for demo sessions and refuses settings and custom moment writes (`DEMO_READ_ONLY`). `scripts/seed_demo_plan.py` (idempotent) creates the draft plan "Promo 11.11 dan 12.12" with 2 items for `t-umkm-busari`.
- **Rationale**: Constitution XI (demo read-mostly, central allowlist) and quota safety.
- **Alternatives considered**: read-only demo planner (rejected: the demo story needs a confirm).

## R16. UI patterns

- **Decision**: Calendar: agenda list grouped by ISO week on widths under 768 px, month grid (7 columns, moment chips, overflow "+n") from 768 px; quarter toggle as a segmented control; moment detail in a bottom sheet (phone) or side sheet (desktop). Wizard: 5 steps with a sticky bottom action bar (Lanjut, estimate chip); review lists items grouped by moment with state chips and inline issues; plan detail: summary `StatCard` row (Selesai, Menunggu, Perlu perhatian, Kredit terpakai), item list, live item panel reusing the 006 timeline compact mode, series check card. No shadows, gradients or sparkle icons (doc 20).
- **Rationale**: Mobile-first PWA (constitution XII), design system building blocks, at most 6 steps to confirm (SC-001).
- **Alternatives considered**: third-party calendar widget (rejected: heavy, styled with shadows, not needed for moments-only data).

## R17. Observability

- **Decision**: Spans `jr.planner.create`, `jr.planner.estimate`, `jr.planner.precheck`, `jr.planner.confirm`, `jr.planner.dispatch` (per tick and per attempt), `jr.planner.item_state`, `jr.planner.cancel`, `jr.planner.series_check`, `jr.planner.reminders`, with `jagarupa.tenant`, `jagarupa.plan`, `jagarupa.run`, `jagarupa.outcome`, counts and durations; redaction of free text. Metric counters for items admitted, waiting credits, needs attention, retries.
- **Rationale**: Constitution X and 013 can later add planner tiles.
- **Alternatives considered**: none.
