# Feature Specification: Campaign Planner

**Feature Branch**: `014-campaign-planner`

**Created**: 2026-09-30

**Status**: Draft

**Input**: User description: "Campaign planner for UMKM sellers. Month/quarter calendar of Indonesian selling moments (Payday/gajian, 9.9, 10.10, 11.11, 12.12 Harbolnas, Natal, Tahun Baru, Imlek, Ramadan, Lebaran, 17 Agustus, local events) as versioned data with date rules (Hijri-dependent dates configured, not computed by guess); seller picks moments + SKUs + channels to create a plan of drafts; batch generation queued through the existing fair queue within quota (about 5 image RPM) and credits (total IDR/credit estimate before confirming, per-item reservation), scheduled start windows, progress per item via existing run events, series look consistency across the plan (shared style preset, sameness check), each item still goes through Guardian and seller approval, reminders in-app before moments, plan edit/cancel with refunds, mobile-first calendar UI in Bahasa. No auto-publish. Out of scope: publishing to marketplaces, performance import."

## Overview

Indonesian UMKM sellers sell in waves: gajian at the end of every month, the twin dates 9.9 and 10.10, Harbolnas 11.11 and 12.12, Natal and Tahun Baru, Imlek, Ramadan and Lebaran, 17 Agustus, and local events. Today each campaign in JagaRupa is one Studio run (006) for one product. This feature adds a **campaign planner** ("Rencana Promo"): a mobile-first calendar of selling moments from versioned data, where the seller picks moments, products and channels once and gets a **plan** of campaign drafts that JagaRupa generates in the background, one item at a time, inside the image quota and the seller's credits, all in one **series look**, each still checked by the Guardian and approved by the seller before anything can be exported.

Hero journey (doc 07, doc 08 idea 6): on 1 October, Bu Sari (sambal and keripik, WhatsApp and Shopee, Bekasi) opens "Rencana Promo", sees gajian, 10.10, 11.11, 12.12, Natal and Tahun Baru in the quarter view, taps 11.11 and 12.12, picks "Sambal Bawang" and "Keripik Pedas Level 5", keeps WA Status and Shopee, keeps her "Hangat Dapur" style for the whole series, sees "maksimal 16 kredit, biasanya sekitar Rp10.000" before confirming, and later gets "4 promo 11.11 siap dicek, 6 hari lagi". Mas Dimas (batik, IG and TikTok Shop) plans payday drops across a quarter; Pak Wayan (Bali crafts, bilingual) adds Nyepi from the regional moments and a custom "Pameran Kriya Ubud" date.

Depends on: 001 (tenancy from the session, single `owner` role, Entra ID and demo login, run lifecycle, run event envelope v1 and resumable SSE, credit ledger with reserve, settle and refund, weighted fair queue with per-tenant concurrency and queue caps, G1 input gate hook, `internalFetch` demo policy, i18n files, seller shell), 002 (Cosmos `jr` containers, Container Apps, single api replica), 003 (library SKU clusters "Produk" with cutout readiness), 004 (Brand Kit with style presets and register preset), 005 (image engine catalog, `resolve_engine`, cost estimate in credits and IDR, per-engine rate limiters of about 5 images per minute), 006 (CampaignBrief v1, campaign options, estimate and pre-check endpoints, admission order, campaign run kind, candidate count N and pick step, cancellation with settlement, run events and live timeline), 007 (Guardian and Slop Detector, output fingerprints with image embedding and perceptual hash, `SLP-C08` sameness), 008 (rules pre-check, MAJOR confirmation, BLOCKER refusal), 009 (channel pack catalog and Composer), 010 (seller approval per campaign result, "Promo siap dicek" in-app notifications, audit entries), 011 (pinned style references and style memory), 013 (brand health counts plan runs as ordinary campaign runs). Feature 012 no longer exists.

Sources of truth: `docs/research/business/07-umkm-segment.md` (personas, occasions, unit economics, plan allowances), `docs/research/business/08-differentiation.md` (idea 6 campaign planner, idea 7 series look), `docs/research/technical/20-anti-ai-slop.md` (series look, style presets, sameness technique 20 and `SLP-C08`), `docs/research/technical/22-model-selection.md` (cost per run, FX 17,900), `docs/research/technical/18-risks-and-spikes.md` (R02 image quota 5 per minute, R25 fragmented quota), `docs/research/business/05-business-model-and-value.md` (credits, fair use), `docs/research/99-synthesis.md` (planner "Should", series look "Could"), `docs/architecture/overall-flow.md` (run lifecycle and SSE).

### Terms

- **Selling moment** ("Momen"): a named date or date range on the Indonesian selling calendar (for example Gajian, 11.11, Lebaran) with a date rule, a selling window and a suggested lead time, held in the versioned moment calendar data.
- **Moment calendar**: the versioned platform data set of selling moments and their per-year dates; changed by data release, never by code.
- **Date rule**: how a moment's date is known: `fixed` (same month and day every year, for example 10.10, 17 Agustus, Natal), `monthly_window` (for example Gajian from day 25 to day 1 of the next month), or `configured` (an explicit per-year date entered by people from an official source, required for Hijri and lunar moments such as Ramadan, Lebaran, Imlek and Nyepi).
- **Verified date**: a configured date confirmed against an official decree (for example the SKB 3 Menteri holiday decree); unverified configured dates are shown as "perkiraan".
- **Custom moment**: a seller-defined local moment (name and date) such as a store anniversary or a local fair, private to the tenant.
- **Plan** ("Rencana"): a tenant-owned set of plan items for chosen moments in one month or one quarter, sharing one series look and one image engine.
- **Plan item**: one campaign draft = one moment x one product (SKU cluster) x a set of channels, with a prefilled CampaignBrief and a scheduled start window; when started it becomes exactly one 006 campaign run (plus later revision runs).
- **Start window**: the period in which the planner may start an item's run: from the moment's date minus its lead time to its latest start (the moment's date minus the configured approval buffer).
- **Series look** ("Tampilan seri"): the shared look recipe of a plan: one brand style preset, up to 2 pinned approved style references, the "Pakai foto toko saya" choice and one image engine, applied to every item.
- **Series check** ("Cek keseragaman"): an advisory, code-only comparison of the plan's generated items: a consistency score and near-duplicate pairs.
- **Planner dispatcher**: the background process that starts due plan items one at a time through normal campaign admission.

## Clarifications

### Session 2026-09-30

- Q: How many candidates does each plan item generate, and does the seller pick per item? → A: One candidate per item (N = 1) in the plan's series preset, so the 006 pick step is skipped; the seller's control is approval or "Revisi" per item, and a revision run may use the normal Studio N (assumed, pending user review).
- Q: How is the series look fixed across the plan? → A: A plan-level look recipe chosen at creation: one brand style preset (brand default pre-selected), up to 2 pinned approved style references (default proposed from 011 style memory, editable), the "Pakai foto toko saya" toggle and one image engine, applied to every item; no anchor item or waiting for a first approval (assumed, pending user review).
- Q: Must the credit balance cover the whole plan when the seller confirms it? → A: No. Confirmation needs a balance that covers at least the earliest item's maximum credits; the confirm screen shows "Kredit cukup untuk X dari Y item"; credits are reserved per item only when that item's run is admitted, and an item that cannot be covered at its start waits in `waiting_credits` with an in-app notice and resumes automatically while its start window is open (assumed, pending user review).
- Q: How do plan items share the image quota and the fair queue with interactive Studio runs? → A: Plan items are background work: the dispatcher admits at most 1 plan item per tenant at a time, only when that tenant has no queued or running run, and at most a configured number of plan items platform wide (default 1, leaving the other global run slot to interactive runs); admitted items then use the normal 001 fair queue, credits and 005 rate limiters without any bypass (assumed, pending user review).
- Q: What happens to moments whose date for a year is not configured, and may sellers add their own moments? → A: A configured moment without a date for the year is listed as "Tanggal belum ditetapkan" and cannot be added to a plan; configured but unverified dates are selectable and always labelled "perkiraan"; sellers may add up to 10 custom moments per tenant (name up to 40 characters, screened by the input gate, one date or a range up to 14 days) and regional moments are offered by the seller's chosen province (assumed, pending user review).
- Q: What may demo sessions do in the planner? → A: Demo sessions of `t-umkm-busari` may view the calendar and create, edit, estimate, confirm and cancel plans, capped at 3 items per plan and 1 active plan, with the demo allowlist extended explicitly; custom moments and reminder settings are refused for demo; a seeded draft plan "Promo 11.11 dan 12.12" supports the demo (assumed, pending user review).
- Q: Is the series check a gate or advice? → A: Advice only: a code-only consistency score (0 to 100, target at least 70) plus near-duplicate pairs within the plan (image embedding cosine at least 0.92 and perceptual hash distance at most 10), shown on the plan with a "Buat ulang" action per flagged item; the Guardian verdict and seller approval remain the only gates and no extra model call is made (assumed, pending user review).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See the selling calendar for this month or quarter (Priority: P1)

Bu Sari opens "Rencana Promo" on her phone and sees the selling moments of this month, or of the quarter with one tap, as an agenda grouped by week: Gajian, 10.10, 11.11, 12.12, Natal and Tahun Baru, each with its date or window, its selling window and a short hint of when to prepare ("Mulai siapkan 10 hari sebelumnya"). Moments with unverified dates say "perkiraan", moments whose date is not yet set say "Tanggal belum ditetapkan". On a desktop browser the same data shows as a month grid.

**Why this priority**: The calendar is the entry point and the product differentiator (doc 08: "Y (ID calendar)"); it is useful on its own as a reminder of what to prepare, and every other story builds on its data.

**Independent Test**: As the owner of `t-umkm-busari` on a mid-range Android browser in October 2026, open the planner in month and quarter views and verify the moments and dates match the published moment calendar version, labels for fixed, unverified and unset dates are correct, and all copy is in Bahasa with an English toggle.

**Acceptance Scenarios**:

1. **Given** the moment calendar version in force and today 2026-10-01 in `Asia/Jakarta`, **When** the owner opens the planner, **Then** the month view lists October moments (10.10, Gajian from 25 October to 1 November) in date order with names, dates, selling windows and lead-time hints, and a quarter toggle shows October to December including 11.11, 12.12, Natal and Tahun Baru.
2. **Given** a moment with a `configured` rule whose date for the viewed year is unverified, **When** it is shown, **Then** it carries the label "perkiraan" and a tap shows the source note; **Given** a configured moment without a date for that year, **Then** it shows "Tanggal belum ditetapkan" and cannot be selected.
3. **Given** the owner set the province to Bali in planner settings, **When** the calendar covers the date of Nyepi, **Then** Nyepi appears as a regional moment; for a tenant without a province, regional moments are not shown.
4. **Given** a phone screen 360 px wide, **When** the calendar opens, **Then** it is a single-column agenda usable with one thumb, with no horizontal scrolling, and the desktop width shows a month grid with the same data.
5. **Given** the language toggle is set to English, **When** the calendar renders, **Then** moment names and hints come from the English messages and dates use the English locale format.

---

### User Story 2 - Create a plan of drafts from moments, products and channels with a total estimate (Priority: P1)

From the calendar Bu Sari selects 11.11 and 12.12, picks two products from her library, keeps the suggested channels (WA Status and Shopee), accepts the series look (her default style preset "Hangat Dapur", engine Standar), and sees a review screen with 4 plan items (2 moments x 2 products), each with a prefilled brief she can open and edit (goal, promo type and prices, facts, claims), its start window, and the plan total: maximum credits, typical IDR cost and how many items her current balance covers. She confirms, and nothing is generated until each item's start window opens.

**Why this priority**: This is the core value ("konten sebulan dalam satu tampilan") and the point where cost is shown before commitment (constitution IX).

**Independent Test**: As the owner, create a plan for 2 moments x 2 products with 2 channels, verify 4 items with valid CampaignBriefs, the per-item and total estimate (credits and IDR) equal the sum of the 006 estimates for N = 1, the confirm action is disabled until the estimate and pre-checks are complete, and confirming records a confirmed plan and an audit entry without creating any run for items whose start window has not opened.

**Acceptance Scenarios**:

1. **Given** 2 selected moments, 2 ready products and 2 channels, **When** the owner reviews the plan, **Then** it has 4 items, each item's brief has goal `occasion` (or `promo` when promo details are set), the moment's occasion, the product, the channels, the series preset, N = 1 and languages from the brand, and each item shows its start window.
2. **Given** a plan under review, **When** the estimate is computed, **Then** each item shows its maximum credits and typical IDR from the 005 estimate for the plan's engine and the plan shows totals formatted like `Rp10.080` plus credits, labelled "perkiraan" when the engine's parity is not measured, within 3 seconds for up to 24 items.
3. **Given** an item whose claim triggers a BLOCKER pre-check finding, **When** the plan is reviewed, **Then** that item shows the rule id and fix hint and the plan cannot be confirmed until the item is fixed or removed; **Given** a MAJOR finding, **Then** the owner must confirm it on that item before confirming the plan.
4. **Given** a balance smaller than the earliest item's maximum credits, **When** the owner tries to confirm, **Then** confirmation is refused with the balance and required amount in Bahasa; **Given** a balance covering 3 of 4 items, **Then** the screen says "Kredit cukup untuk 3 dari 4 item" and confirmation is allowed.
5. **Given** a product whose cutout is not ready and a generative channel, **When** it is added, **Then** the item is marked "Foto produk belum siap" with a link to the library and cannot be confirmed until ready or removed.
6. **Given** a plan that would exceed 24 items, 3 months, or 3 active plans per tenant, **When** the owner tries to create or extend it, **Then** a coded, localized refusal explains the limit.

---

### User Story 3 - Batch generation runs in the background inside quota and credits, with progress per item (Priority: P1)

After confirming, the planner starts each item when its start window opens (or immediately with "Buat sekarang"), one at a time for the tenant, through the normal campaign admission: input gate, pre-check, credit reservation for that item only, the fair queue and the image rate limiter. The plan screen shows every item's state (Terjadwal, Menunggu antrean, Sedang dibuat, Siap dicek, Disetujui, Perlu perhatian, Dibatalkan) and opens the live 006 timeline for the item that is running.

**Why this priority**: Without safe batch execution a plan is just a list; quota (R02, about 5 images per minute) and credit fairness are hard constraints.

**Independent Test**: On `dev`, confirm a 2-item plan with "Buat sekarang" for one item only (quota-safe, one image run, manual), verify exactly one run is admitted with a reservation for that item only, its progress appears through the existing run events, the second item stays scheduled, and a second tenant's interactive run is not delayed by more than the one admitted plan item.

**Acceptance Scenarios**:

1. **Given** a confirmed plan with items whose start windows opened, **When** the dispatcher runs, **Then** it admits at most one item for the tenant at a time and only when the tenant has no queued or running run; each admitted item becomes a campaign run with kind `campaign`, linked to the plan and item, with credits reserved for that item only.
2. **Given** a running plan item, **When** the owner opens the plan, **Then** the item shows its live progress from the existing run events (agent steps, image partials, waiting for quota, Guardian verdict) and the other items show their states; no new event type is needed.
3. **Given** the platform image engine is throttled, **When** a plan item waits, **Then** it shows the existing waiting-for-quota state; plan items never exceed the configured platform-wide plan concurrency (default 1).
4. **Given** an item that cannot be covered by the available credits at its start, **When** the dispatcher reaches it, **Then** the item becomes "Menunggu kredit" with an in-app notice and resumes automatically when the balance allows, while its start window is open; after the latest start it becomes "Terlewat" with "Buat sekarang" still offered.
5. **Given** an item run that ends failed for a system reason (for example `SYSTEM_RESTART`), **When** the dispatcher sees it, **Then** it retries that item once automatically as a new run (the failed run was refunded by 001), then marks it "Perlu perhatian".
6. **Given** an item whose input gate or pre-check refuses at admission (for example a rules pack changed after confirmation), **When** admission refuses, **Then** no credits are reserved, the item becomes "Perlu perhatian" with the rule id and fix hint, and the rest of the plan continues.
7. **Given** a plan of 12 items, **When** all start windows are open, **Then** all items finish (or reach a terminal state) within 60 minutes under the default quota of about 5 images per minute on the default engine.

---

### User Story 4 - One series look across the plan, with a sameness check (Priority: P2)

Every item of the plan uses the same style preset, the same pinned style references and the same engine, so Bu Sari's 11.11 and 12.12 posts look like one brand. When at least 2 items have results, the plan shows "Keseragaman seri" (a 0 to 100 score from code) and flags pairs that look too alike ("Terlalu mirip"), each with a "Buat ulang" action.

**Why this priority**: Series look makes a shop read as a brand (doc 08 idea 7) and keeps anti-slop sameness in check (doc 20 technique 20), but the plan is usable without it.

**Independent Test**: Using stored results of a plan with 3 finished items (from `dev` or recorded fingerprints as test inputs), verify every item brief carried the same preset, pinned references and engine, the series score is computed from code metrics only, and a pair with cosine at least 0.92 and hash distance at most 10 is flagged.

**Acceptance Scenarios**:

1. **Given** a plan with series preset "hangat_dapur" and 2 pinned references, **When** any item is admitted, **Then** its brief carries that preset, those references and the plan engine, and style memory does not replace the pinned references.
2. **Given** the owner changes the series look of an active plan, **When** saved, **Then** it applies only to items not yet started, and the plan warns that finished items keep the previous look.
3. **Given** 2 or more items with results, **When** the plan opens, **Then** the series check shows a score, the metric breakdown (grade and palette spread, brightness spread, preset match) and "Seragam" at 70 or above, "Kurang seragam" below 70, labelled as advice.
4. **Given** two items whose base images have embedding cosine at least 0.92 and perceptual hash distance at most 10, **When** the series check runs, **Then** the pair is flagged "Terlalu mirip" and each item offers "Buat ulang" (a new run with a new estimate and reservation).
5. **Given** a pinned style reference that is no longer approved or was deleted, **When** the next item is admitted, **Then** that reference is dropped, the item uses the remaining look recipe, and the plan shows a notice.

---

### User Story 5 - Review and approve each item, with in-app reminders before moments (Priority: P2)

Each finished item goes through the Guardian and arrives as a normal campaign result waiting for Bu Sari's approval (010). The plan screen lists "Siap dicek" items and steps through them one by one; she approves each item by downloading or sharing it (010: the explicit download, ZIP or share action is the approval) or asks for a revision per item, never in bulk. Before each moment she gets in-app reminders: "11.11 tinggal 14 hari lagi, sudah punya rencana?" when no plan covers it, and "4 promo 11.11 siap dicek, 6 hari lagi" when items still wait for approval.

**Why this priority**: Human approval is a constitution rule (V); reminders make the plan actually used before the moment, but generation and approval work without them.

**Independent Test**: With one finished plan item on `dev`, verify the item's result is `pending_approval`, the plan shows it under "Siap dicek", downloading or sharing it from the 010 result screen (which records the approval) updates the item to "Disetujui", and the reminder job creates exactly one reminder per moment and kind at the configured offsets, visible in the notification list within 10 seconds of creation.

**Acceptance Scenarios**:

1. **Given** a finished item run, **When** its result is ready, **Then** it has the same Guardian verdict, findings and approval request as any Studio run, and nothing is exported or shared until the owner's own explicit download, ZIP or share action approves it.
2. **Given** several items "Siap dicek", **When** the owner opens the first, **Then** the 010 result screen shows next and previous controls within the plan; there is no approve-all, download-all or share-all action across items.
3. **Given** the owner taps "Revisi" on a plan item, **When** the revised run is started from the Studio, **Then** the new run is linked to the same plan item and the item shows the latest attempt.
4. **Given** a moment in 14 days (configured offset) with no plan item covering it and reminders on, **When** the reminder job runs after 08:00 local time, **Then** the owner gets one in-app reminder linking to the planner with that moment preselected; it is never repeated for the same moment and year.
5. **Given** a moment in 3 days with plan items still `pending_approval`, **When** the reminder job runs, **Then** the owner gets one reminder with the count of items waiting, linking to the plan's "Siap dicek" list.
6. **Given** the owner turns moment reminders off in planner settings, **When** reminder offsets pass, **Then** no "moment upcoming" reminders are created, while item attention notices still appear.

---

### User Story 6 - Edit or cancel a plan, with refunds (Priority: P2)

Bu Sari changes her mind: she removes 12.12 for one product, adds 10.10, edits an item's promo price, moves one item to "Buat sekarang", and later cancels the whole plan. Items not yet started are changed or dropped at no cost; a running item is cancelled through the normal run cancellation (completed operations settled, the rest refunded); finished items keep their results and approval state.

**Why this priority**: Sellers change promos often; cost fairness and trust require clear refunds, but it builds on stories 2 and 3.

**Independent Test**: Create a plan with 3 items, start one, then cancel the plan; verify the running item's run ends `run.cancelled` with the 001 settlement and refund, scheduled items become cancelled with no ledger entries, the plan shows the refunded amount, and an audit entry is written.

**Acceptance Scenarios**:

1. **Given** an active plan, **When** the owner edits a scheduled item's brief, channels or start choice, **Then** the change is saved with a new estimate for that item and the plan totals update; items that are queued, running or finished cannot be edited (only cancelled or revised).
2. **Given** an active plan, **When** the owner adds moments or products, **Then** new items appear as drafts with their estimate and require a confirmation of the added cost before they are scheduled.
3. **Given** two browser tabs editing the same plan, **When** the second save uses an older version, **Then** it is refused with "Rencana sudah berubah, muat ulang" and no data is lost.
4. **Given** a queued or running item, **When** the owner cancels it (or the whole plan), **Then** the item's run is cancelled through 006/001 cancellation, credits for work not done are refunded, and the plan shows "Rp X dikembalikan" from the ledger entries.
5. **Given** a cancelled plan, **When** it is opened, **Then** finished items keep their results, approval state and exports, cancelled items show "Dibatalkan", and the plan is read-only.

---

### User Story 7 - Custom local moments and planner settings (Priority: P3)

Pak Wayan sets his province to Bali and time zone to WITA, sees Nyepi as a regional moment, and adds a custom moment "Pameran Kriya Ubud" for 12 to 15 November, then plans bilingual items for it.

**Why this priority**: Local events matter for many sellers but the national calendar covers the hero demo.

**Independent Test**: As a non-demo owner, set province and time zone, add a custom moment, verify it appears only in that tenant's calendar, passes the input gate, can be planned with occasion `local_event` and its label, and cannot be seen or used by another tenant.

**Acceptance Scenarios**:

1. **Given** planner settings with time zone `Asia/Makassar`, **When** dates, windows and reminders are computed, **Then** they use that time zone.
2. **Given** a custom moment name that the input gate blocks (for example a real person's name or a banned term), **When** saved, **Then** it is refused with the localized reason and not stored.
3. **Given** 10 custom moments, **When** the owner adds another, **Then** it is refused with `CUSTOM_MOMENT_LIMIT`.
4. **Given** a custom moment used by an active plan item, **When** the owner deletes it, **Then** deletion is refused until the item is removed or finished.

---

### Edge Cases

- Today is inside a moment's selling window or past its lead time: the item's start window opens immediately; if the latest start has passed the item is offered only with "Buat sekarang" and a notice that it may be late.
- A moment date in the calendar data changes after a plan is confirmed (for example a Lebaran date is verified one day later): scheduled items recompute their start windows from the new calendar version and the plan shows "Tanggal momen diperbarui"; started items are unaffected.
- A moment is removed from a new calendar version: scheduled items for it become "Perlu perhatian" with the option to keep the old date as a custom moment or remove them.
- The quarter crosses a year boundary (December to February): dates for the next year are taken from that year's entries; unset next-year dates show "Tanggal belum ditetapkan".
- Gajian repeats monthly: in a quarter plan each month's Gajian is a separate moment occurrence with its own items.
- The product is deleted, merged or loses its ready cutout before the item starts: the item becomes "Perlu perhatian" ("Foto produk belum siap") and is not admitted.
- The brand default preset or a pinned reference is removed from the Brand Kit before an item starts: the item falls back to the new brand default preset and the plan shows that the series look changed.
- The seller starts a Studio run while a plan item is running: the Studio run waits in the normal fair queue (at most one item run ahead of it) and the dispatcher does not admit further plan items until the tenant has no queued or running run.
- The api restarts while an item is queued or running: 001 recovery fails and refunds that run; the dispatcher retries the item once, and the dispatcher's schedule survives because plan state is stored durably.
- Two plans cover the same moment and product: allowed, with a warning "Momen dan produk ini sudah ada di rencana lain".
- An engine becomes unavailable or is removed from the tenant allowlist before items start: items use the 005 fallback rules if the plan allows fallback, else become "Perlu perhatian" with an engine choice.
- The plan estimate is older than the price table or engine state when the owner confirms: confirmation is refused with `PLAN_ESTIMATE_STALE` and the estimate refreshes.
- Credits are granted after an item became "Menunggu kredit": the item resumes on the next dispatcher cycle while its window is open.
- The owner removes an item whose run already finished: refused; finished items can only be revised or left as they are.
- Religious and cultural moments (Natal, Imlek, Ramadan, Lebaran, Nyepi): the copy tone follows the brand register and the rules packs; the planner adds no claims, prices or religious symbols by itself and never adds the halal mark unless the 004 certificate rule allows it.
- Event retention: run events expire after 7 days; items older than that show their stored result summary instead of the live timeline.
- Empty states: a month without moments shows "Belum ada momen bulan ini" with a link to add a custom moment; a tenant without a province sees a hint to set it for regional moments; a tenant with no ready product sees a link to the library instead of the product step.
- Prices change between confirmation and an item's start: the item is not admitted and asks for re-confirmation with the new estimate (FR-023).

## Requirements *(mandatory)*

### Functional Requirements

**Moment calendar data**

- **FR-001**: The system MUST hold a versioned moment calendar as platform data (not code) with, per moment: stable id, Bahasa and English name keys, kind (`payday`, `shopping_day`, `religious`, `national_day`, `new_year`, `regional`), date rule (`fixed`, `monthly_window` or `configured`), selling window (days before and after), lead time in days, the CampaignBrief occasion it maps to, suggested goal and channels, optional province list for regional moments, and a source note.
- **FR-002**: The initial calendar version MUST include Gajian (monthly window day 25 to day 1), 9.9, 10.10, 11.11 and 12.12 (Harbolnas), Natal, Tahun Baru, Imlek, Ramadan, Lebaran, 17 Agustus, and at least one regional moment (Nyepi for Bali).
- **FR-003**: Moments with a `configured` rule (Hijri and lunar dates: Ramadan, Lebaran, Imlek, Nyepi and similar) MUST take their dates only from explicit per-year entries entered from an official source, each with a `verified` flag and source note; the system MUST NOT compute or estimate such dates in code.
- **FR-004**: Unverified configured dates MUST always be labelled "perkiraan" wherever shown (calendar, plan, reminders); a configured moment without an entry for the year MUST be shown as "Tanggal belum ditetapkan" and MUST NOT be added to a plan.
- **FR-005**: Every calendar version MUST be validated against a frozen schema in CI (an invalid version cannot be merged) and again at api startup; a deployment whose calendar fails validation MUST fail its startup health check so the previous deployed version stays in force. The version id MUST be recorded on each plan and item.
- **FR-006**: When a new calendar version changes the date of a moment used by scheduled (not yet started) items, those items MUST recompute their start windows (on the next dispatcher cycle) and the plan MUST show that the moment date was updated; items already started are unaffected. Items of a removed moment MUST become "Perlu perhatian".

**Calendar view and settings**

- **FR-007**: The planner MUST show moments for a month (default: current month) and a quarter (current month plus the next two), as a single-column agenda grouped by week on phone widths and a month grid on desktop widths, with name, date or window, "perkiraan" or "Tanggal belum ditetapkan" labels, selling window, lead-time hint and whether a plan already covers the moment.
- **FR-008**: The planner MUST let the owner move between months and quarters from the current month up to 12 months ahead; plans MAY only cover moments within the next 3 calendar months (current month included).
- **FR-009**: Planner settings MUST hold the tenant's time zone (`Asia/Jakarta` default, `Asia/Makassar`, `Asia/Jayapura`), an optional province for regional moments, and a moment reminder toggle (on by default); all dates, windows, reminders and dispatch times MUST be computed in that time zone.
- **FR-010**: Owners MUST be able to add, edit and delete up to 10 custom moments per tenant: a name of 1 to 40 characters screened by the 001 input gate (G1), a single date or a range of at most 14 days within the next 12 months; a custom moment MUST map to the CampaignBrief occasion `local_event` with its name as the occasion label; deletion MUST be refused while an unfinished plan item uses it.

**Plan creation and estimate**

- **FR-011**: The owner MUST be able to create a plan by selecting one or more moment occurrences, one or more products (library SKU clusters) and one or more channels (from the 006 campaign options and 009 channel catalog); the system MUST create one plan item per moment occurrence and product, with the selected channels, capped at 24 items per plan and 3 active plans per tenant.
- **FR-012**: Each plan item MUST carry a complete, valid CampaignBrief v1 prefilled from: the product, the moment's occasion (and label for custom moments), goal `occasion` (or `promo` when promo details are set), the plan's channels, the series look (preset, pinned references, "Pakai foto toko saya", engine and fallback choice), candidate count 1, and the brand's default languages; the owner MUST be able to edit the item's goal, promo type and values, period, facts, claims, key message, halal and registration toggles (under 006 rules), channels and languages before the item starts.
- **FR-013**: The planner MUST NOT offer a free scene or image prompt field; all item free text follows the 006 field limits.
- **FR-014**: The item's promo period MUST default to the moment's selling window and MUST be validated with the 006 brief rules (promo price lower than normal price, whole Rupiah, end after start, not in the past).
- **FR-015**: Each item MUST have a start choice: "Terjadwal" (default: start window from the moment date minus the moment's lead time until the latest start, the moment date minus the configured approval buffer, default 2 days) or "Buat sekarang" (eligible immediately).
- **FR-016**: The system MUST compute, before confirmation, a per-item estimate (maximum credits and typical IDR, 005 semantics for the plan engine with N = 1) and plan totals, show them in IDR and credits with "perkiraan" labels as 005 requires, and keep the confirm action disabled while any estimate is missing; the estimate MUST be refreshed if the price table or engine resolution changed (`PLAN_ESTIMATE_STALE`).
- **FR-017**: Before confirmation the system MUST run the 001 input gate and the 008 rules pre-check on every item's free-text and claim fields; BLOCKER findings MUST block confirmation until the item is fixed or removed; MAJOR findings MUST be confirmed per item by the owner and recorded as that item's confirmed rule ids.
- **FR-018**: Confirmation MUST be refused (`PLAN_CREDITS_INSUFFICIENT`, with balance and required amount) when the available balance is below the maximum credits of the earliest eligible item; otherwise the screen MUST state how many items the current balance covers, in date order, and confirmation MUST be allowed.
- **FR-019**: Items whose product lacks a ready cutout for a generative channel, whose moment date is unset, or whose engine is not allowed MUST be marked with the reason and MUST block confirmation until fixed or removed.
- **FR-020**: Confirming a plan MUST NOT reserve credits and MUST NOT create runs for items whose start window has not opened; it MUST record the confirmed plan (series look, calendar version, estimate, confirmed rule ids, who and when) and write an audit entry `plan.confirmed`.

**Batch dispatch, quota and credits**

- **FR-021**: A planner dispatcher MUST start eligible items (start window open or "Buat sekarang", not waiting for credits) in order of latest start, then moment date, then item order, by calling the normal 006 campaign admission server-side on behalf of the plan owner, with the item's brief and the plan and item linkage recorded on the run.
- **FR-022**: The dispatcher MUST admit at most 1 plan item per tenant at a time, only when the tenant has no queued or running run of any kind, and at most `PLANNER_GLOBAL_MAX_INFLIGHT` plan items platform wide (default 1); it MUST NOT bypass the 001 fair queue, queue caps, credit reservation or the 005 rate limiters and engine fallback rules.
- **FR-023**: Credits MUST be reserved per item at that item's admission (006 maximum-plan credits for N = 1) and settled or refunded by the normal 001 run settlement; the plan MUST NOT hold any reservation of its own. If an item's maximum credits at admission exceed the maximum confirmed for that item (for example after a price table change), the item MUST NOT be admitted and MUST become `needs_attention` (`PLAN_ESTIMATE_CHANGED`) until the owner re-confirms it with the new estimate.
- **FR-024**: When an item's reservation fails for insufficient credits, the item MUST become `waiting_credits` with an in-app notice; the dispatcher MUST retry it on later cycles while its start window is open; after the latest start the item MUST become `missed`, still startable with "Buat sekarang".
- **FR-025**: When admission refuses an item for any other coded reason (input gate, BLOCKER pre-check, product not ready, brand missing, engine), the item MUST become `needs_attention` with the reason code, rule id and fix hint where available, no credits reserved, and the dispatcher MUST continue with other items.
- **FR-026**: When an item's run ends `failed` with a system reason (`SYSTEM_RESTART` or 005 transient `IMAGE_*` codes), the dispatcher MUST retry that item once as a new run under the estimate already confirmed for it (the failed run was refunded by 001); a second failure, or any safety or content refusal, MUST make the item `needs_attention` without retry.
- **FR-027**: The dispatcher MUST run in the api background at a configured interval (default 60 seconds) and additionally right after any plan item run ends, keep all schedule state durably with the plans so it survives restarts, and never admit the same item twice concurrently (idempotent claim per item attempt).
- **FR-028**: Each started item MUST run as an ordinary campaign run (kind `campaign`) with candidate count 1 so the 006 pick step is skipped; loop cap, Guardian gates, Composer, final gate and the save and approval hook MUST be unchanged.

**Progress**

- **FR-029**: The plan screen MUST show every item's state: `draft`, `scheduled`, `waiting_credits`, `queued`, `running`, `ready` (result pending approval), `approved`, `changes_requested`, `needs_attention`, `missed`, `cancelled`, derived from the plan record and the linked run and approval states.
- **FR-030**: For a queued or running item, the plan screen MUST show live progress by consuming the existing run events stream of that run (006 timeline events, 005 image events, `status.waiting_quota`), resuming with the last event id; no new run event type MUST be introduced by this feature.
- **FR-031**: The plan screen MUST refresh item states at least every 15 seconds while any item is queued or running and show totals: items done, waiting, needing attention, credits used and refunded so far (from the ledger), and the time the last item is expected to finish.

**Series look and series check**

- **FR-032**: Every plan MUST have one series look: a brand style preset (brand default pre-selected, from the resolved Brand Kit presets), 0 to 2 pinned style references (approved campaign assets of the tenant and brand, proposed from 011 style memory, editable), the "Pakai foto toko saya" toggle, and one image engine with the fallback choice; every item brief MUST carry these values and style memory MUST NOT replace pinned references for plan items.
- **FR-033**: Changing the series look of an active plan MUST apply only to items not yet started and MUST show a notice that finished items keep their previous look.
- **FR-034**: When 2 or more items have a chosen base image, the system MUST compute an advisory series check from code only (no model calls): a consistency score 0 to 100 from preset match, grade and palette spread (CIEDE2000 between dominant colors), brightness and contrast spread, with the target at least 70 ("Seragam") and weights and thresholds held as data.
- **FR-035**: The series check MUST flag near-duplicate pairs within the plan whose base images have image embedding cosine at least 0.92 and perceptual hash distance at most 10 (reusing the 007 output fingerprints), labelled "Terlalu mirip", each flagged item offering "Buat ulang". "Buat ulang" (here and for items needing attention) MUST show the item's current IDR and credit estimate and require the owner's confirmation before a new attempt is scheduled; the new run reserves its own credits at admission.
- **FR-036**: The series check MUST be advice only: it MUST NOT change Guardian verdicts, block approval or export, or start runs by itself; when fingerprints or embeddings are missing, the affected metric MUST be shown as not available.

**Guardian and approval**

- **FR-037**: Every plan item result MUST pass the unchanged 007 Guardian and final gate and the 010 seller approval; the planner MUST NOT approve, export, share or publish anything and MUST NOT offer an approve-all action.
- **FR-038**: The plan screen MUST list items "Siap dicek" and open the 010 result screen (download, ZIP and share approve; "Revisi") for each with next and previous navigation within the plan.
- **FR-039**: A revision run started from a plan item's approval ("Revisi") MUST be linked to the same plan item server-side (from the approval it revises), and the item MUST show its latest attempt and history of attempts.

**Reminders**

- **FR-040**: The system MUST create in-app notifications (010 notification list) of the kinds: `moment_upcoming` (a calendar occurrence shown to the tenant, including regional moments for its province and its custom moments, is N days away, default 14, and no active plan item covers it, only when moment reminders are on), `plan_items_waiting` (a moment is N days away, default 3, and items for it are still `ready`), and `plan_item_attention` (an item became `waiting_credits`, `needs_attention` or `missed`).
- **FR-041**: Reminders MUST be created at most once per tenant, moment occurrence and kind (attention notices at most once per item and state change), only after 08:00 in the tenant's time zone, MUST link to the planner or plan, and MUST contain only titles, counts, dates and links (010 FR-034 rules).
- **FR-042**: Reminder offsets and the approval buffer MUST be configuration data.

**Edit and cancel**

- **FR-043**: The owner MUST be able to edit a confirmed plan: edit, reschedule or remove items in `draft`, `scheduled`, `waiting_credits`, `needs_attention` or `missed`; add items (as drafts requiring confirmation of the added estimate); change the plan name and series look (FR-033); every change MUST use optimistic concurrency and refuse stale versions with `PLAN_STALE`.
- **FR-044**: Items in `queued` or `running` MUST NOT be edited; the owner MUST be able to cancel them, which cancels the linked run through the 006/001 cancellation (no new model or image call starts, completed operations settled, the rest refunded).
- **FR-045**: Cancelling a plan MUST cancel every unstarted item (no ledger entry needed), cancel queued or running item runs as in FR-044, leave finished items with their results, approval state and exports untouched, make the plan read-only, show the refunded amount from ledger entries, and write audit entries `plan.cancelled` and `plan.item_cancelled` per cancelled started item.
- **FR-046**: Draft plans (never confirmed) MUST be deletable by the owner; confirmed plans MUST only be cancelled, never deleted by the owner, and MUST be kept at least 12 months after their last moment (a purge job is out of scope for this feature).

**Tenancy, security and demo**

- **FR-047**: Plans, items, custom moments, planner settings, series checks and planner notifications MUST be tenant-scoped with the tenant taken only from the session; every read and change MUST verify ownership and return not found for another tenant's ids, identical to a missing id; plan item briefs MUST reference only the tenant's own products, presets and references.
- **FR-048**: The plan and item linkage on a run MUST be set only by the planner server-side; a browser-submitted run MUST NOT be able to attach itself to a plan, except through the approval revision link of FR-039 verified server-side.
- **FR-049**: A cross-tenant negative test suite MUST prove that tenant A cannot read, list, edit, confirm, estimate, cancel, start, series-check or receive reminders for tenant B's plans, items or custom moments, and that the dispatcher never admits an item under a tenant other than the plan's owner.
- **FR-050**: Only the tenant `owner` (and demo sessions for `t-umkm-busari`) may use the planner; the dispatcher MUST act with the plan owner's tenant context and MUST stop admitting items of a suspended tenant or removed membership.
- **FR-051**: Demo sessions MUST be allowed to view the calendar and create, edit, estimate, confirm, start now and cancel plans for `t-umkm-busari`, limited to 3 items per plan and 1 active plan (`DEMO_PLAN_LIMIT`), through an explicit extension of the demo write allowlist; custom moments and planner settings changes MUST be refused for demo sessions. A seeded draft plan "Promo 11.11 dan 12.12" MUST exist for the demo tenant.

**Observability, audit and i18n**

- **FR-052**: Planner operations (create, estimate, confirm, dispatch attempt, item state change, cancel, series check, reminder job) MUST emit traces with `jagarupa.tenant`, `jagarupa.plan`, `jagarupa.run` (when linked), outcome and duration attributes; traces and logs MUST NOT contain brief free text, custom moment names or personal data.
- **FR-053**: Audit entries MUST be written for `plan.confirmed`, `plan.edited` (added or removed items, series look change), `plan.cancelled` and `plan.item_cancelled`, containing ids, counts, calendar version and estimate totals, never free text.
- **FR-054**: Each plan item run's audit record (006 FR-058) MUST additionally reference the plan id, item id and calendar version.
- **FR-055**: All planner copy (calendar, moments, wizard, review, states, errors, reminders, series check) MUST live in the Bahasa and English message files from the first commit, Bahasa default, casual seller register, with Rupiah formatting like `Rp10.080`.
- **FR-056**: The planner UI MUST follow the Fluent 2 pure-flat design system and anti-slop UI rules (no shadows, blur, gradients, sparkle icons or emoji as icons), be usable one-handed on a 360 px wide screen, reach a confirmed plan from the calendar in at most 6 steps, and meet WCAG 2.1 AA contrast and touch target sizes.

**Contracts**

- **FR-057**: The feature MUST freeze: the moment calendar schema, the plan and plan item schema, the plan estimate and series check response schemas, the OpenAPI fragment for planner operations, an additive CampaignBrief patch (occasions `twin_9_9`, `twin_10_10`, `local_event`, an occasion label, a candidate count), an additive notification kinds patch and an additive audit actions patch; all flat without `anyOf`, validated by PR contract tests without Azure.
- **FR-058**: The candidate count added to CampaignBrief MUST accept only 1, 2 or 4, MUST NOT exceed the campaign profile default, and MUST still be reducible by 006 FR-038 rules; the occasion label MUST be at most 40 characters and screened by the input gate like other free-text brief fields.

### Key Entities *(include if feature involves data)*

- **Moment calendar version**: platform data; version id, published date, list of moments (see Selling moment), per-year configured date entries with verified flag and source note.
- **Selling moment**: id, name keys, kind, date rule, selling window, lead time, occasion mapping, suggested goal and channels, provinces (regional), source note.
- **Moment occurrence**: a resolved moment for a specific year or month (date or window, verified flag), computed for display and stored on plan items.
- **Custom moment**: tenant-owned; id, name (screened), date or range, created by and when.
- **Planner settings**: tenant-owned; time zone, province, moment reminders on or off.
- **Plan**: tenant-owned; id, name, brand, state (`draft`, `active`, `completed`, `cancelled`), period (month or quarter start), calendar version, series look, engine and fallback choice, totals (estimate, used, refunded), confirmed by and when, version for concurrency, list of items.
- **Plan item**: belongs to a plan; id, moment occurrence, product, channels, CampaignBrief, confirmed rule ids, start choice and start window, state, estimate, attempts (run ids with outcome), latest run, approval id, attention reason, retry count.
- **Series check**: derived per plan; score, metric breakdown, near-duplicate pairs, computed time, items included.
- **Planner notification**: a 010 notification of the new kinds with moment, plan or item links and counts.
- **Campaign run (existing)**: gains a server-set plan and item linkage and calendar version reference.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A seller creates and confirms a 4-item plan (2 moments x 2 products) from the calendar on a mid-range Android phone in under 3 minutes and in at most 6 steps.
- **SC-002**: 100% of confirmed plans show a total IDR and credit estimate before confirmation, and for 95% of finished items the actual credits are within the reserved maximum (never above).
- **SC-003**: A 12-item plan with all windows open finishes (every item terminal) within 60 minutes at the default quota of about 5 images per minute, while interactive Studio runs of other tenants wait no longer than they would behind one ordinary campaign run.
- **SC-004**: 0 plan items start without their own credit reservation, and 0 tenant balances go negative in a test with 3 plans and concurrent interactive runs.
- **SC-005**: 100% of plan item results pass through the Guardian and are approved only individually, by the owner's own explicit download, ZIP or share action on that item (010); 0 items are exported or shared without that recorded approval.
- **SC-006**: 100% of Hijri and lunar moment dates shown come from configured entries, and 100% of unverified dates are labelled "perkiraan".
- **SC-007**: Cancelling a plan refunds 100% of unused reservations of its started items and creates 0 charges for unstarted items, and the plan shows the refunded amount matching the ledger to the Rupiah.
- **SC-008**: Plans with a series look reach a series consistency score of at least 70 in 80% of plans with 3 or more finished items, and 100% of near-duplicate pairs meeting the thresholds are flagged.
- **SC-009**: Reminders are created at most once per moment, kind and tenant, and appear in the notification list within 10 seconds of creation in 95% of cases.
- **SC-010**: The cross-tenant suite passes with 0 leaks across plans, items, custom moments, estimates, series checks, dispatch and reminders.
- **SC-011**: At least 70% of pilot sellers who create a plan approve at least one plan item before the moment date.

## Assumptions

- The planner is a single-seller feature for the tenant `owner` (constitution v2.0.0: UMKM only, no tiers, no enterprise approval chains).
- Plan items are ordinary 006 campaign runs; costs per run follow doc 22 (about USD 0.14, IDR 2,500 target) and the 005 price tables; N = 1 lowers cost versus the Studio default of 4 drafts.
- The free plan grants few credits (doc 07: about 5 assets per month; 001 seeds grant values as configuration), so partial coverage of a plan is normal and handled by `waiting_credits`.
- Global run concurrency (001 default 2) and per-tenant concurrency (default 1 active run, 3 queued) are unchanged; the planner stays under them by admitting items one by one.
- Initial calendar dates for 2026 and 2027 are entered by the team from official sources (SKB 3 Menteri holiday decree for 2027 when published, Kemenag announcements for Ramadan and Lebaran); until verified they carry `verified: false`. Research dates for 2027 are estimates (doc 08).
- Moment lead times default to: Gajian 5 days, twin dates and Harbolnas 10 days, Natal and Tahun Baru 14 days, Imlek 14 days, Ramadan 14 days, Lebaran 21 days (hamper pre-orders, doc 07), 17 Agustus 10 days, regional and custom 7 days; approval buffer 2 days; all configuration data.
- Plans default to the tenant's single brand; multi-brand tenants choose the brand at creation.
- Reminders are in-app only (010); no email, WhatsApp or push.
- Performance import and publishing are out of scope, so the planner does not learn from sales results.
- Plan records are small (at most 24 items) and kept 12 months after their last moment; run, approval and audit retention follow 001, 006 and 010.

## Out of Scope

- Publishing or scheduling posts to marketplaces, Instagram, TikTok, WhatsApp or any channel (no auto-publish; export is the owner's explicit per-item action, which 010 records as her approval).
- Importing performance data (marketplace CSV, Meta insights) or learning from sales.
- Computing Hijri, lunar or regional dates in code.
- Bulk approve, bulk export or auto-approve of plan items.
- Multi-product bundle items (one product per item, as in 006).
- Auto catalog and listing titles (voice brief input was dropped on 2026-09-30; briefs are typed).
- Email, WhatsApp, Teams or push notifications.
- Any banking, enterprise, tier, multi-role approval or bank calendar feature (hard-removed by constitution v2.0.0).
