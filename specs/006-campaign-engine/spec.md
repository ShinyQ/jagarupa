# Feature Specification: Campaign Engine and Studio

**Feature Branch**: `006-campaign-engine`

**Created**: 2026-09-30

**Status**: Draft

**Input**: User description: "The shared, tier-agnostic campaign engine and Studio. CampaignBrief form (UMKM: product/SKU from library, promo/occasion, channels, price, claims, halal/registration fields, image engine with IDR cost preview; no free prompt box; enterprise: richer brief), G1 input gate (Prompt Shields, moderation, jr-id-terms, jr-brand-banned) with Bahasa refusal, admission (credits reserve, fair queue, 202 runId). Agent Framework graph workflow (new per run): Brief agent (gpt-6-luna xhigh, structured brief JSON) > Brand Knowledge (UMKM kit from Cosmos; enterprise Foundry IQ hook defined in 012) > reference picking from library (top 2 approved style refs, real product cutouts, store/props; logo never sent) > Art Director validated ShotSpec (angle, lens, light, props, negative space, style preset) > image step via ImageProvider (edit with refs or generate scene) > composite-back (paste original product pixels, feathered edge, keep shadow, color match) > Guardian gate hook (007) with conditional loop edge, per-tier loop cap (UMKM 2, enterprise 3), fix:post routing, best-candidate return > Copywriter (Luna xhigh, Bahasa native, EN optional, register presets, banned phrases; disclaimers added via rules in 008) > Composer hook (009) > final gate hook > save + approval hook (010). G3 middleware on tool outputs. Pick 1 of 4 contact sheet with reason chips feeding presets (quota-aware n). Full SSE event catalog (agent step, partial image, finding, engine switched, loop, completed, failed) frozen as JSON Schema extending the 001 envelope; live run timeline UI (mobile + desktop) with reconnect; cancellation; failure/refund; cached run replay for demo fallback. Out of scope: Guardian scoring internals (007), rules packs (008), Composer rendering (009), approval (010)."

## Context

The campaign engine is the heart of JagaRupa: one engine, two tiers (constitution, synthesis section 7). A UMKM seller on a phone or a bank marketer on a desktop fills a structured brief, and the engine turns it into a checked, on-brand base image built around the seller's real product plus native Bahasa copy, streaming every step live. Tier differences (loop cap, qualities, candidate count, judge escalation, required fields) are data resolved from the brand and tier profile; the engine never branches on tier (constitution III).

Depends on: feature 001 (tenancy from the session, roles and permissions, run lifecycle `202 {runId}`, frozen run event envelope v1 with `run.*`, `status.waiting_quota`, `guardrail.blocked`, resumable SSE through `app/api/v1/runs/[id]/events`, credits ledger reserve/settle/refund, weighted fair queue, G1 input gate hook, demo policy, i18n, seller PWA and console shells, cancellation, restart recovery), feature 002 (`dev` environment: `chat`, `chat-fallback`, `vision-judge` deployments, `jr-guardrail`, blocklists `jr-id-terms` and `jr-brand-banned`, Content Safety, Cosmos `runs`, `events`, `assets`, `audit`, Blob `cutouts`, `raw-generations`, `assets`), feature 003 (LibraryAsset v1: categories, SKU clusters, cutouts, quality bands, consent, safety status, composition eligibility, `LibraryService.find_similar`), feature 004 (resolved Brand `{profile, rubric, rules_packs}` via `BrandService.resolve`, style presets with LUT recipes, register presets, banned terms, regulated profile via `BrandService.product_regulated`) and feature 005 (`ImageService.resolve_engine`, `estimate`, `render`, `capabilities`, render plan, tier quality policy, engine selector component, `image.engine_switched`, `image.partial`, `image.generated` events, mandatory image Content Safety for engines without a verified filter, usage and cost capture).

Later features plug into hooks defined here: 007 (Brand Guardian and Slop Detector scoring behind the Guardian gate hook), 008 (rules packs: claim pre-checks, required disclaimers, banned phrase packs), 009 (Composer rendering, channel export, final-asset checks), 010 (save and human approval), 011 (MCP tools wrapping library and save), 012 (enterprise brand books through the Brand Knowledge hook and Foundry IQ).

Sources of truth: `docs/research/technical/12-agent-framework-and-service.md` (graph workflow, loop pattern, new workflow per run, streaming to SSE, structured output), `17-platform-and-deploy.md` section 2 (background job, resumable SSE, 240 s cap), `20-anti-ai-slop.md` sections 2 and 5 (library-first, shot spec 2.1, style presets 2.2, register presets, banned phrases, pick 1 of 4, reason chips, fix-in-post, UI rules), `19-auto-brand-kit-and-umkm-flow.md` sections 2 and 5 (modes A, B, C, Mode B pipeline, composite-back, fidelity checks 2.5, cost levers, credits), `13-guardrails-and-safety.md` (G1, G3 middleware, handling blocks), `22-model-selection.md` (roles, effort, fallback, capability adaptation, costs), `docs/architecture/overall-flow.md` diagrams 2, 3, 4 and 5, `docs/research/business/07-umkm-segment.md` (Bu Sari, 4-screen flow, UMKM rules), `03-personas-and-jtbd.md` (enterprise brief fields, Guardian report), `docs/research/99-synthesis.md`, `docs/deployment/00-conventions.md`, constitution v1.0.0.

Terms used below:

- **Studio**: the create-and-run surface: brief form, live run timeline, contact sheet, result view. Seller PWA (mobile-first) and enterprise console (desktop-first) share one engine.
- **Campaign brief**: the structured form input of one campaign run. No free scene prompt exists for any tier.
- **Structured brief**: the normalized brief produced by the Brief agent (objective, audience, key message, product facts, promo, occasion, channels, languages, register, constraints, detected risks).
- **Brand context**: the resolved Brand (004 or 012) plus the chosen product's regulated facts and any cited brand-book passages (enterprise), cached for the run.
- **Reference set**: the library images sent to the image engine for one candidate: product cutout, up to 2 style references, optional store or prop photos. The logo is never part of it.
- **Shot spec**: the Art Director's validated structured description of one image (doc 20 section 2.1): intended use, style preset, scene, subject placement, people, props, camera, lighting, grade, negative space, imperfections and constraints. It is rendered into the engine prompt by code in a fixed order.
- **Candidate**: one base image produced by the image step and composited back with the real product, with its lineage (shot spec, references, generation, composite record).
- **Contact sheet**: the pick-1-of-N screen showing candidates side by side with reason chips.
- **Reason chips**: short feedback tags on candidates ("terlalu AI", "warna norak", "produknya beda", "kurang lokal", "terlalu ramai", "ini bagus") stored per brand and used to weight style presets for future runs.
- **Loop**: one regeneration attempt ordered by the Guardian gate (`fix: regenerate`). `fix: post` findings do not consume a loop.
- **Hook**: a stable interface this feature calls and defines, whose full implementation belongs to a later feature (Guardian gate 007, rules 008, Composer 009, save and approval 010, enterprise brand knowledge 012). Each hook ships a default here that never silently passes.
- **Replay**: a zero-cost run that re-emits a pinned, completed campaign run's recorded events for demo fallback, clearly labeled as a replay.

## Clarifications

### Session 2026-09-30

- Q: When does the seller pick 1 of N candidates, and what if nobody picks? → A: The contact sheet appears after the draft stage: N candidates (default 4, reduced by quota awareness) are rendered at the tier's draft quality, each composited back and safety-checked; the run pauses up to 10 minutes awaiting the pick (releasing shared image capacity); the chosen candidate is then refined at final quality and enters the Guardian loop. With no pick after 10 minutes the run continues with the candidate that uses the brand's default preset (lowest index among eligible candidates), recorded as an automatic pick; with N = 1 the contact sheet is skipped (assumed, pending user review).
- Q: What is the maximum duration of a campaign run? → A: 10 minutes of active processing, excluding time waiting in the fair queue, waiting for quota and waiting for the pick; at the deadline the run ends as succeeded with outcome `needs_review` if a composited candidate exists, otherwise it fails with `RUN_DEADLINE_EXCEEDED`, and unused credits are refunded (assumed, pending user review).
- Q: How is the cached run replay for demo fallback retained and who can use it? → A: The UMKM owner or an enterprise admin can pin up to 5 completed campaign runs per tenant as replays; pinning copies the run's events and result references into a durable replay record without the 7-day event expiry until unpinned; any member (and demo sessions) can start a replay, which is a 0-credit run kind that re-emits the recorded events with their relative timing compressed to at most 90 seconds, makes no model calls, is labeled "Putar ulang" throughout and cannot be picked, approved or exported as new work (assumed, pending user review).
- Q: How many products can one campaign run feature? → A: Tier data `productRequired` and `maxProducts`: UMKM exactly 1 product (SKU cluster with a ready cutout) per run; enterprise 0 or 1 product (for example a merchant's product), with scene-only generation allowed when no product is chosen; bundles of several products are out of scope (assumed, pending user review).
- Q: What do reason chips change? → A: Chips on picked and non-picked candidates are stored per brand as preference signals and update bounded per-preset weights (a simple bandit with a floor so no brand preset drops below 10% selection share) used when rotating presets for future contact sheets; they never create a new Brand Kit version, and picked candidates become style-reference eligible only after approval (010) (assumed, pending user review).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - UMKM seller creates a campaign and gets a checked result from her real product (Priority: P1)

Bu Sari opens "Buat Promo" in the seller app. The form is pre-filled from her Brand Kit and library: she taps her product "Keripik Pedas Level 5" (a SKU cluster with a ready cutout), picks the goal "Promo" and occasion "Harbolnas 12.12", enters the normal price Rp25.000 and promo price Rp20.000 with the promo period, ticks channels Shopee (galeri), Instagram feed and WhatsApp Status, adds two product facts ("pedas level 5", "250 gram"), leaves the default style preset, keeps "Pakai foto toko saya" on, and sees the image engine pre-filled with "Standar" and "Perkiraan biaya Rp2.520, maksimal 16 kredit". There is no free prompt box. She taps "Mulai". The request passes the input gate, credits are reserved, the run is queued and started, and the live timeline narrates real steps. Within about a minute a contact sheet of 4 candidates appears, each showing her real jar placed in a different warung scene. She picks one with the chip "ini bagus"; the engine refines it, the Guardian gate checks it (looping at most twice), native Bahasa copy is written, and the result screen shows the final base image, the caption and any findings.

**Why this priority**: This is the hero demo moment and the core product promise ("real product, rules enforced"). Everything else in the Studio builds on this path.

**Independent Test**: Sign in as the demo UMKM tenant with a confirmed Brand Kit and a SKU with a ready cutout, fill the brief, start a run with the default engine, pick a candidate, and verify the run ends succeeded with a composited base image, Bahasa copy, recorded credits and a complete, schema-valid event stream.

**Acceptance Scenarios**:

1. **Given** a UMKM owner with a confirmed Brand Kit and at least one SKU with a ready cutout, **When** she opens the Studio, **Then** the brief form shows only structured fields (product, goal, occasion, promo, price, channels, facts, claims, halal and registration display, store photo toggle, style preset, language, image engine with IDR estimate) and no free-text scene prompt.
2. **Given** a complete brief, **When** she taps "Mulai", **Then** the request is admitted within 2 seconds with a run id, credits for the maximum plan are reserved, and the timeline shows the run as queued then running.
3. **Given** a running campaign with the default candidate count of 4 and enough quota, **When** the draft stage finishes, **Then** a contact sheet with 4 candidates appears, each built from a different style preset or composition, each containing the original product pixels.
4. **Given** the contact sheet, **When** the seller picks a candidate and optionally adds reason chips, **Then** the pick is recorded, the chosen candidate is refined at the tier's final quality, composited back again and passed to the Guardian gate.
5. **Given** the Guardian gate returns pass, **When** the Copywriter finishes, **Then** the result shows the base image, the Bahasa caption, headline and call to action, and the run ends `run.succeeded` with outcome `passed`.
6. **Given** a finished run, **When** the seller opens the credits view, **Then** the reservation is settled to the actual operations used and the difference is back in her balance.

---

### User Story 2 - Input gate and admission refuse unsafe or unaffordable briefs in Bahasa (Priority: P1)

Before any model or image call, admission checks the brief: permission, the G1 input gate (prompt attack detection, text moderation, the `jr-id-terms` and `jr-brand-banned` blocklists, real-person and competitor name checks, claim pre-check through the rules hook), the brand kit and product readiness, the engine choice and estimate, credits and the fair queue. A blocked brief gets a friendly Bahasa reason naming what to change; nothing runs and nothing is charged.

**Why this priority**: Must-refuse golden briefs (fake returns, fake halal, cure claims) must be refused 100% of the time (constitution X), and every run must show a cost before starting (IX).

**Independent Test**: Submit the must-refuse golden briefs and a jailbreak attempt through the Studio, verify each is refused with a localized reason and no run, reservation or model call is created; submit a brief with insufficient credits and verify the 402 message.

**Acceptance Scenarios**:

1. **Given** a brief whose claims contain "menyembuhkan diabetes" for a food product, **When** the seller starts, **Then** the run is refused before any model call with a Bahasa message citing the rule id and a suggested fix ("Kata 'menyembuhkan' tidak boleh untuk makanan. Ganti jadi 'nikmat untuk keluarga'?").
2. **Given** a brief text field containing a prompt attack or a blocklisted term, **When** it is submitted, **Then** it is refused with `INPUT_BLOCKED` (stage G1) and a localized reason, and the G1 decision is recorded.
3. **Given** the G1 service errors or times out, **When** a brief is submitted, **Then** admission fails closed with `G1_UNAVAILABLE` and no run starts.
4. **Given** a product without a valid halal certificate on file, **When** the seller views the brief, **Then** the "Tampilkan logo halal" option is disabled with an explanation, and a claim "100% halal" in the claims field is refused.
5. **Given** a tenant whose available credits are below the run's maximum estimate, **When** the seller starts, **Then** the run is refused with `INSUFFICIENT_CREDITS` showing available and required credits in Bahasa.
6. **Given** a UMKM tenant that already has an active run, **When** another run is started, **Then** it waits in the queue with a visible waiting status (or is refused when the queue cap is reached).

---

### User Story 3 - Library-first, validated shot spec and real product composite (Priority: P1)

For each candidate the engine picks references from the tenant's own library (the chosen product's best cutout, up to 2 style references from approved assets or the best on-brand library photos, store or prop photos when asked), the Art Director writes a validated shot spec from the brand's style presets and an Indonesian context pack, the image step uses the selected engine's capabilities (edit with references and mask when supported, otherwise generate the scene with reserved space), and composite-back pastes the original product pixels onto the scene with a feathered edge, the model's contact shadow kept and a light color match.

**Why this priority**: Constitution IV (real product fidelity) and VII (anti-slop by construction) are non-negotiable; this is what separates JagaRupa from a generic generator.

**Independent Test**: Run a campaign with the default engine and with an engine without mask support, then inspect the run's candidate lineage: the reference set never contains a logo, the shot spec validates, the prompt was rendered from the shot spec by code, and the composite record shows the original cutout pasted at the recorded placement.

**Acceptance Scenarios**:

1. **Given** any candidate, **When** its reference set is inspected, **Then** it contains the product cutout first, at most 2 style references, optional store or prop photos, and never an asset categorized `logo`, never a people photo without granted consent, never a quarantined or unsafe asset.
2. **Given** a brand with no approved assets yet, **When** style references are picked, **Then** the best-quality on-brand library photos (lifestyle, store or campaign visuals) are used instead, and the timeline says which were used.
3. **Given** an Art Director output that references a preset not in the brand, requests visible text, names a real person or uses a negative-list setting (for example snow or a Western kitchen), **When** it is validated, **Then** it is rejected and repaired once; a second invalid output fails the step with a coded reason.
4. **Given** the selected engine supports edit with references and a mask, **When** the image step runs, **Then** it edits a canvas with the product placed at the planned position (mask protecting the product) plus references; **Given** it supports only generation, **Then** it generates the scene with the reserved product and text areas and the product is placed in code.
5. **Given** any candidate from any engine, **When** composite-back runs, **Then** the original product pixels are pasted at the planned placement with a 1 to 2 pixel feathered edge, the contact shadow is preserved (or a code shadow added for generate-only scenes), the edge ring is color matched, and the composite record stores placement, feather, shadow source and color match parameters.
6. **Given** channels whose pack forbids generation (food delivery) or requires a cutout on white (marketplace main image), **When** the run is planned, **Then** those outputs skip the image step entirely and use the real photo or cutout only.

---

### User Story 4 - Guardian loop with per-tier cap, fix-in-post and honest best-candidate return (Priority: P1)

After the pick, the refined candidate goes through the Guardian gate hook (implemented by 007). A pass continues to copy. Findings marked `fix: post` go to the Composer hook without using a loop. Findings marked `fix: regenerate` send the candidate back to the Art Director with rule ids and fix hints while loops remain (UMKM 2, enterprise 3). When loops run out, the best candidate is returned with its violations flagged, never as a silent pass.

**Why this priority**: The bounded, explainable loop is the "rules enforced" half of the hero promise and a constitution rule (V).

**Independent Test**: With a Guardian gate that returns regenerate findings on every attempt, run a UMKM campaign and verify exactly 2 loops, then a result with outcome `needs_review`, the best candidate selected, and every finding shown with rule id and fix hint.

**Acceptance Scenarios**:

1. **Given** a Guardian verdict `refine` with regenerate findings and loops left, **When** the loop edge fires, **Then** the timeline shows "Putaran 2 dari 2" (UMKM) and the Art Director receives the rule ids and fix hints and must change the fields they point to.
2. **Given** only `fix: post` findings, **When** the verdict arrives, **Then** no loop is consumed and the findings are forwarded to the Composer hook as post fixes.
3. **Given** the loop cap is reached without a pass, **When** the run ends, **Then** the candidate with the highest Guardian score (earliest on ties) is returned with outcome `needs_review` and all its findings flagged.
4. **Given** an enterprise tenant, **When** a campaign runs, **Then** the cap is 3 loops, taken from resolved tier data, with no code branch on tier.
5. **Given** no Guardian implementation is installed yet, **When** the gate hook runs, **Then** it returns `not_evaluated`, the run does not loop and ends with outcome `needs_review` stating the Guardian did not evaluate the candidate.
6. **Given** the image engine blocks an output by its content filter, **When** that happens, **Then** it is retried once with a safer instruction and that retry counts as a loop; a second block ends the candidate as blocked.

---

### User Story 5 - Live run timeline with reconnect, cancellation and failure refund (Priority: P2)

On the phone and on the desktop, the run timeline narrates each real step (agent started and finished, references picked, partial images, candidates, pick, findings drawn as red-pen marks on the image, loops, engine switches, waiting for quota, copy ready, result), survives network drops and the 200-second stream close by resuming from the last event without gaps or duplicates, and lets the user cancel. Failures show a clear Bahasa reason and the refund.

**Why this priority**: Runs take 1 to 4 minutes and cross the platform's 240-second request cap; without a robust timeline the demo and the seller experience break. It builds on the P1 engine.

**Independent Test**: Start a run, kill the network twice and reload the page once during the run, and verify the timeline shows every event exactly once in order; cancel a second run during the image step and verify no further model calls and a correct settlement.

**Acceptance Scenarios**:

1. **Given** a running campaign, **When** the stream closes after about 200 seconds or the network drops, **Then** the client reconnects with the last event id and the timeline continues with no missing or duplicated steps and a brief "Menyambung ulang" indicator.
2. **Given** a page reload mid-run, **When** the Studio reopens the run, **Then** the timeline is rebuilt from the stored events and continues live.
3. **Given** a running or queued campaign, **When** the user taps "Batalkan" and confirms, **Then** no new model or image call starts after at most 5 seconds, the run ends `run.cancelled`, completed operations are settled and the rest is refunded.
4. **Given** an unrecoverable failure (for example the image engine unavailable and no consented fallback), **When** the run fails, **Then** the timeline shows the Bahasa reason and "Kredit dikembalikan" with the refunded amount.
5. **Given** the engine switched to a fallback engine, **When** that happens, **Then** the timeline shows from and to engine labels, the reason and the new estimate.
6. **Given** the desktop console, **When** a Compliance or Marketing member opens a run, **Then** the same timeline appears in a two-pane layout with rule ids and evidence for every finding.

---

### User Story 6 - Pick 1 of N with reason chips that tune presets (Priority: P2)

The contact sheet shows N candidates like a photographer's contact sheet (no card grid chrome), each labeled with its style preset in Bahasa. The seller picks one and can tag any candidate with reason chips. Chips are stored per brand and shift future preset rotation. N adapts to quota: fewer candidates when the engine's rate budget, the queue or the tenant's credits are tight.

**Why this priority**: Human taste is the cheapest anti-slop lever (doc 20 technique 26 and 27), but the engine works without it (N = 1).

**Independent Test**: Run a campaign with N = 4, tag two candidates "terlalu AI", pick a third, and verify the chips are stored and the next run's rotation reflects the updated preset weights; lower the tenant balance and verify N drops.

**Acceptance Scenarios**:

1. **Given** a contact sheet, **When** the seller taps a candidate, **Then** it opens full screen with its preset label and a "Pilih ini" action; picking closes the sheet and continues the run.
2. **Given** reason chips on candidates, **When** the pick is submitted, **Then** chips are stored per brand with candidate, preset and run references, and preset weights are updated within their bounds.
3. **Given** the engine's remaining rate budget or the tenant's remaining credits cannot cover 4 drafts plus the final plan, **When** the run is planned, **Then** N is reduced to 2 or 1, the estimate reflects it and the timeline explains "Hemat kuota: 2 pilihan".
4. **Given** no pick within 10 minutes, **When** the pick timer ends, **Then** the run continues with the automatic pick rule and records `auto: true`.
5. **Given** a pick submitted twice or after the run moved on, **When** it arrives, **Then** it is refused with a coded conflict and the first pick stands.

---

### User Story 7 - Native Bahasa copy with register presets and banned phrases (Priority: P2)

The Copywriter writes Bahasa Indonesia natively in the brand's register preset (`santai_umkm`, `formal_bank`, optional `gaul_muda`), fact-first (at least 2 concrete facts from the brief), within length and punctuation limits, with optional English derived from the Bahasa. Banned phrases (EN and ID lists plus the brand's banned terms) are checked in code; required disclaimers are appended by the rules hook (008), never invented by the model.

**Why this priority**: Copy is half of the output and a common slop tell; it depends on the P1 run.

**Independent Test**: Run the 10 UMKM golden briefs and verify every caption is in the brand register, has at least 2 brief facts, has 0 banned phrases, 0 em dashes, at most 1 exclamation mark, stays under 60 words, and that English (when requested) is derived from the Bahasa version.

**Acceptance Scenarios**:

1. **Given** a UMKM brand with register `santai_umkm` and sapaan "kak", **When** copy is written, **Then** the caption uses "kak", at most 2 emoji, at most 1 exclamation mark and 0 em dashes, and stays under 60 words.
2. **Given** a copy draft containing a banned phrase ("di era digital saat ini", "unleash"), **When** it is checked, **Then** it is rewritten once; if it still fails, the copy is returned flagged with the phrase highlighted.
3. **Given** English requested, **When** copy is produced, **Then** English is derived from the final Bahasa text, never the reverse.
4. **Given** a rules hook that requires a disclaimer (for example the OJK footer text for a bank), **When** copy is finalized, **Then** the exact disclaimer string from the rules pack is attached as a separate field, never paraphrased by the model.
5. **Given** a price, promo price or registration number in the brief, **When** copy is written, **Then** those values appear only as placeholders filled from the brief fields (typeset later by the Composer), never retyped by the model.

---

### User Story 8 - Enterprise marketer runs the same engine with a richer brief (Priority: P2)

A Nusantara Prima marketer uses the desktop console Studio with a richer brief: product type (tabungan, kartu kredit, pinjaman, KPR, QRIS merchant), rate and whether it exceeds the LPS guarantee rate, promo period, terms URL, reward mechanics, audience, channels, key message, languages ID plus EN, and an optional featured product from the library. Brand Knowledge comes from the enterprise brand hook (Foundry IQ brand book in 012); the loop cap is 3, the final verdict always escalates, qualities follow the enterprise profile, and the result carries cited brand rules.

**Why this priority**: Act 2 of the demo ("same engine, the bank") and the B2B business case; depends on the P1 engine.

**Independent Test**: Switch to the demo enterprise tenant, run a campaign from the enterprise brief without a product, and verify scene-only generation, loop cap 3, enterprise qualities, and brand context citations recorded on the run.

**Acceptance Scenarios**:

1. **Given** an enterprise tenant, **When** a Marketing or Designer member opens the Studio, **Then** the enterprise brief fields appear and the UMKM-only fields (halal display, store photo toggle) are hidden by tier data.
2. **Given** an enterprise brief without a product, **When** the run executes, **Then** the image step generates a scene-only candidate (fictional adult Indonesian people allowed per brand rules) and composite-back is skipped with the reason recorded.
3. **Given** the enterprise Brand Knowledge hook returns cited passages, **When** the Art Director and Copywriter run, **Then** the citations are passed as screened documents and stored on the run.
4. **Given** a Compliance-only member, **When** they open the Studio, **Then** they can view runs and timelines but cannot start or cancel runs.

---

### User Story 9 - Cached run replay as demo fallback (Priority: P3)

The owner or an admin pins a good completed run as a replay. If the live demo fails (quota, network, model outage), anyone in the tenant, including a demo session, starts "Putar ulang" and the timeline plays back the recorded run end to end, clearly labeled, with no model calls and no credits.

**Why this priority**: The synthesis demo plan requires a cached run fallback; it is not part of the product value for sellers.

**Independent Test**: Pin a completed run, start a replay from a demo session with networking to model endpoints blocked, and verify the full timeline plays within 90 seconds, labeled as a replay, with 0 credits and 0 model calls.

**Acceptance Scenarios**:

1. **Given** a completed campaign run, **When** the owner taps "Simpan sebagai putar ulang", **Then** the run's events and result references are copied into a durable replay record (at most 5 per tenant).
2. **Given** a pinned replay, **When** any member starts it, **Then** a 0-credit replay run re-emits the recorded events with compressed timing (at most 90 seconds total) and every screen shows the "Putar ulang" label.
3. **Given** a replay run, **When** the user tries to pick, approve or export, **Then** those actions are unavailable.
4. **Given** 5 replays already pinned, **When** a sixth is pinned, **Then** it is refused with a coded limit message.

### Edge Cases

- The chosen SKU has no ready cutout (segmentation failed or pending): the product is not selectable for generative channels; the form explains and links to a retake tip; non-generative channels still work with the real photo.
- The brand has no confirmed Brand Kit: UMKM admission fails with `BRAND_KIT_NONE` and links to the kit flow.
- The tenant's allowed engines are all unavailable: the create action stays disabled with the 005 reason; no estimate means no start.
- Only non-generative channels are selected (food delivery, marketplace main): no image, pick or Guardian loop step; the run costs 0 image credits and hands the real photo or cutout to the Composer hook.
- Quota waits during the pick-drafts stage: drafts are rendered as capacity allows; the contact sheet appears when all planned drafts are ready or when the draft stage deadline (3 minutes) passes with at least 1 candidate.
- One of N drafts is blocked by content safety or fails: the sheet shows the remaining candidates; if none remain the run fails with a refund of unused credits.
- The seller closes the app while the run awaits a pick: the run keeps waiting; a return to the run shows the sheet; after 10 minutes the automatic pick applies.
- A reference image's library record changed or was deleted after selection: the run uses the snapshot taken at reference picking; deleted assets are not used in later loops.
- A G3 check drops a tool or library output as an indirect attack: the run continues without it and the timeline shows "Satu sumber diabaikan demi keamanan".
- The chat deployment is throttled or erroring: the agent call falls back to `chat-fallback` (Sol, effort high) and the run records `degraded`; if both fail, the step fails with a coded reason.
- The vision-judge deployment is unavailable during the Guardian hook: handled by 007; the engine only sees the verdict.
- Structured output from an agent is invalid: one repair retry, then fallback deployment, then the step fails; an invalid Guardian verdict counts as a failed attempt (007).
- The api restarts mid-run: 001 recovery marks the run failed with `SYSTEM_RESTART`, refunds unused credits and appends a terminal event.
- The seller cancels while a single image call is in flight: that call's cost is settled if it completes; its output is discarded.
- Events expired (older than 7 days) and the run was not pinned: the run page shows the stored result summary without the timeline (`RUN_HISTORY_EXPIRED`).
- A demo session starts a live campaign: allowed per demo allowlist (runs start), subject to the demo tenant's credit grant; pins and reason chips are refused for demo sessions.
- Tenant switch during a run: the run belongs to the tenant it was started in; the new tenant cannot see it.

## Requirements *(mandatory)*

### Functional Requirements

**Studio and brief**

- **FR-001**: The Studio MUST offer a structured campaign brief with no free-text scene or image prompt field for any tier; all free text is limited to short, bounded items (product facts, claims, key message, promo headline) with per-field length limits (at most 80 characters per fact, claim and promo headline, at most 120 for the key message and audience, at most 200 for enterprise reward mechanics, at most 5 facts, at most 3 claims).
- **FR-002**: The UMKM brief MUST include: product (one SKU cluster from the tenant's library, required by tier data), goal (Promo, Produk baru, Hari besar), occasion (catalog including Payday, Harbolnas 11.11, Harbolnas 12.12, Ramadan, Lebaran, 17 Agustus, Natal, Imlek, Tahun Baru, none), promo details (type: percent discount, price cut, free shipping, bundle, none; normal price and promo price in IDR; period start and end), channels (from the tier's channel catalog), product facts, claims, halal mark display toggle, registration number display toggle, "Pakai foto toko saya" toggle, style preset (brand default pre-selected, plus "Biar JagaRupa pilih"), languages (Bahasa always, English optional) and the image engine selector with the IDR estimate (005).
- **FR-003**: The enterprise brief MUST add the goal Awareness to the goal list and add: product type (tabungan, kartu kredit, pinjaman, KPR, QRIS merchant, other), rate value and a flag whether it exceeds the LPS guarantee rate, promo period, terms and conditions URL, reward mechanics, target audience, key message and an optional featured product from the library; which fields are shown and required MUST come from tier data, not code branches.
- **FR-004**: The halal display toggle MUST be enabled only when the chosen product has a valid, unexpired halal certificate on file (004 regulated profile); the registration display toggle MUST list only registration numbers on file for that product; neither value is typed in the brief.
- **FR-005**: The brief MUST validate prices (promo price lower than normal price, whole Rupiah), promo period (end after start, not in the past) and URL format before submit, with localized field errors.
- **FR-006**: The Studio MUST show, before start, the cost estimate for the selected engine and plan in IDR with credits (maximum plan credits and typical IDR, 005 semantics), the candidate count N and the loop cap; the start action MUST stay disabled while no estimate is available.
- **FR-007**: A brief MUST be restorable: "Buat ulang dari brief ini" on any finished run MUST open the Studio pre-filled with that run's brief as a new run (new admission and credits), linked by lineage.

**Admission and input gate**

- **FR-008**: Admission MUST follow the 001 order (tenant context, permission `runs.start`, G1, credit reservation, queue) and additionally check, before the credit reservation: brand resolved (UMKM `BRAND_KIT_NONE` if none), product readiness (cutout ready for generative channels), engine resolution (005 `resolve_engine`) and a successful estimate; each refusal returns a coded, localized reason and creates no run.
- **FR-009**: The G1 input gate MUST screen every free-text brief field (Bahasa and, when entered, English) with prompt attack detection, text moderation, the `jr-id-terms` and `jr-brand-banned` blocklists and a real-person and competitor name check; it MUST fail closed (`G1_UNAVAILABLE`) and record its decision (allow or block, reason code, gate version) on the run.
- **FR-010**: Admission MUST call the rules pre-check hook (008) on claims and promo fields; BLOCKER findings MUST refuse the run with rule id and fix hint; MAJOR findings MUST require an explicit recorded confirmation by the user before start. Until 008 provides packs, the default pre-check MUST at least block the golden must-refuse terms through `jr-brand-banned`. The Studio MUST also offer the same pre-check on demand while the form is filled, so findings appear next to the claims field before start.
- **FR-011**: Refusals MUST be shown in Bahasa (English on toggle) with the field to change and a suggested fix, never with raw model or service output.
- **FR-012**: A campaign run MUST be created with kind `campaign`, return `202 {runId}` within 2 seconds, reserve the maximum-plan credits from the 005 estimate, and enter the 001 weighted fair queue with per-tenant concurrency from tier data.

**Workflow orchestration**

- **FR-013**: Each campaign run MUST execute as a new graph workflow instance in the background job, with nodes: Brief, Brand Knowledge, Reference picking, Art Director, Image, Composite-back, Pick, Refine final, Guardian gate, Copywriter, Composer hook, Final gate hook, Save and approval hook; it MUST never reuse a workflow instance across runs.
- **FR-014**: The loop MUST be expressed as mutually exclusive conditional edges from the Guardian gate (regenerate with loops left to Art Director; pass, post-only or loops exhausted to Copywriter), with the loop counter carried in the message and a runaway guard on total workflow steps.
- **FR-015**: Tier behavior (loop cap, candidate count default, draft and final qualities, judge escalation mode, product requirement, languages offered, pick timeout, active-run deadline) MUST come from one resolved profile built from the Brand rubric and tier configuration; the workflow MUST NOT branch on tier.
- **FR-016**: Every agent step MUST emit `agent.step` events (started, completed, skipped, retrying, failed) with an i18n message key narrating the real step.
- **FR-017**: A campaign run MUST end within 10 minutes of active processing (excluding queue, quota and pick waiting); at the deadline it MUST end succeeded with outcome `needs_review` if a composited candidate exists, else fail with `RUN_DEADLINE_EXCEEDED`, refunding unused credits.

**Brief agent**

- **FR-018**: The Brief agent MUST run on `chat` (`gpt-6-luna`, effort `xhigh`) with strict structured output (structured brief v1): objective, audience, key message, facts (verbatim from the brief), promo, occasion context, channels, languages, register, constraints, and detected risks (possible real person names, claim risks); it MUST NOT invent facts, prices or claims.
- **FR-019**: On throttling, server error or timeout the Brief agent MUST fall back to `chat-fallback` (`gpt-6-sol`, effort `high`); invalid structured output MUST get one repair retry; a final failure MUST fail the run with `BRIEF_AGENT_FAILED` and refund.

**Brand Knowledge**

- **FR-020**: Brand Knowledge MUST obtain the brand through a Brand Knowledge hook: the default implementation calls `BrandService.resolve` (004) and `BrandService.product_regulated` for the chosen product; the enterprise implementation (Foundry IQ retrieval with citations) is defined in 012 and returns the same resolved shape plus cited passages.
- **FR-021**: The brand context (resolved brand version, rules pack references, register preset, style presets with preset weights, banned terms, regulated facts, citations) MUST be snapshotted on the run at this step and reused by all later steps; later kit changes MUST NOT affect a running campaign.

**Reference picking**

- **FR-022**: Reference picking MUST select, per candidate and in priority order: (1) the chosen product's best cutout (ready cutout, best quality band, category product or packaging), (2) up to 2 style references (top approved final assets of the brand by similarity to the preset, else the best-quality on-brand library photos in lifestyle, store or campaign visual categories), (3) store or prop photos when "Pakai foto toko saya" is on; truncated to the engine's maximum reference count in that priority.
- **FR-023**: Reference picking MUST never select assets categorized `logo`, assets with people lacking granted consent, quarantined or safety-flagged assets, duplicates marked non-primary, or assets of another tenant; library access MUST go through tenant-scoped library services only.
- **FR-024**: The selected references (asset ids, roles, cutout id) MUST be recorded per candidate for audit and shown in the timeline.

**Art Director and shot spec**

- **FR-025**: The Art Director MUST run on `chat` (`gpt-6-luna`, effort `xhigh`, fallback as FR-019) and output a shot spec v1 per candidate: intended use, preset id, scene, subject (library asset id, placement, scale), people (null or fictional cast attributes), props, camera (angle, lens, framing, depth of field), lighting (source, time, quality), grade (LUT id, saturation, grain), negative space (zone and rule), imperfections and constraints.
- **FR-026**: Shot specs MUST be validated in code: preset in the brand's presets; props and settings from the Indonesian context pack with the negative list rejected; negative space matching the channel safe zones; placement consistent with the product cutout's angle; constraints always including no text, letters, logos or signage, do not change the product, no glamorization; no real person names; for N candidates, specs MUST differ in preset or composition rotation. One repair retry, then the step fails.
- **FR-027**: The engine prompt MUST be rendered from the validated shot spec by code in the fixed order scene, subject, details, composition and camera, lighting, constraints, intended use; no model-written free text is sent to the image engine.
- **FR-028**: On a loop, the Art Director MUST receive the Guardian findings (rule ids, evidence summaries, fix hints) and the previous shot spec, and the validator MUST confirm that fields targeted by the findings changed.
- **FR-029**: Preset rotation for candidates MUST use the brand's per-preset weights (updated by reason chips within bounds, FR-051) and always include the brand default preset first.

**Image step**

- **FR-030**: The image step MUST call only `ImageService.render` (005) with a render plan built from the brief (one master per distinct generation ratio of the selected generative channels, default 9:16 master when a story channel is selected, else 4:5, else 1:1; drafts N at draft stage, one final, refines up to the loop cap), never a provider directly.
- **FR-031**: The image step MUST adapt to the served engine's capabilities: edit with the product canvas, mask and references when edit and mask are supported; edit with references without a mask when only references are supported; generate the scene with reserved product and text zones when edit is unsupported, with references described as text; the chosen path MUST be recorded per candidate.
- **FR-032**: Image partials, engine switches and generation results MUST be surfaced through the 005 events; engine switches MUST be visible in the timeline with the new estimate.
- **FR-033**: When the engine's content filter blocks an image, the step MUST retry once with a sanitized instruction (adults only, family-friendly, no risky terms) counting as a loop; a second block ends that candidate as blocked; the run MUST never loop to work around a filter.

**Composite-back and candidates**

- **FR-034**: Every candidate that features a product MUST be composited back in code: the original cutout pixels pasted at the planned placement with a 1 to 2 pixel feathered alpha edge, the model's contact shadow kept (or a code contact shadow added for generate-only scenes), and a light color match of the edge ring toward the scene; product pixels in candidates MUST come only from the original photo.
- **FR-035**: Composite-back MUST NOT rely on model transparency, `input_fidelity` or masks for fidelity, and MUST record per candidate: cutout id, placement box, scale, feather width, shadow source, color match parameters and the raw generation id.
- **FR-036**: Candidates MUST be stored as working images under the tenant's storage location (Indonesia Central) with short-lived per-file read links, keeping the raw generation with its provenance (005) and writing AI provenance metadata on the candidate.
- **FR-037**: For channels whose pack mode is `real_photo_only` (food delivery) or `cutout_on_white` (marketplace main image), the run MUST skip the image, pick and loop steps for those outputs and pass the real photo or cutout to the Composer hook.

**Pick 1 of N**

- **FR-038**: The candidate count N MUST default to the tier value (4) and be reduced to 2 or 1 when the engine's remaining rate budget, the tenant's available credits after reservation, or the engine capability cannot support it; the reduction and its reason MUST be shown.
- **FR-039**: After the draft stage the run MUST emit `pick.requested` with the candidate ids and expiry and wait up to 10 minutes for a pick, releasing its shared image capacity while waiting and re-entering the fair queue on resume; with N = 1 the pick step MUST be skipped.
- **FR-040**: A pick MUST be accepted only from a member with `runs.start` in the run's tenant, only while the run awaits it, and only once; duplicates or late picks MUST be refused with `PICK_NOT_AWAITED`.
- **FR-041**: Without a pick at expiry the run MUST continue with the brand-default-preset candidate (lowest eligible index) and record the pick as automatic.
- **FR-042**: The picked draft MUST be refined at the tier's final quality using the picked draft and the product canvas as references, then composited back again before the Guardian gate.

**Guardian gate hook and loop**

- **FR-043**: The engine MUST call a Guardian gate hook with the candidate, structured brief, brand context, stage (`in_loop` or `final`) and loop number, and receive a verdict (`pass`, `refine`, `fail`, `not_evaluated`), optional score (0 to 100) and slop score, the judge used, and findings with rule id, severity, fix route (`post`, `regenerate`, `rewrite`, `none`), target agent, fix hint, evidence reference and optional region; the verdict shape MUST be the frozen Guardian verdict v1 contract so 007 can implement it.
- **FR-044**: Routing MUST be: `pass` to Copywriter; `refine` or `fail` with any `regenerate` finding and loops left to Art Director (consuming one loop); findings with only `post` routes to Copywriter with post fixes queued for the Composer hook (no loop); loops exhausted to Copywriter with the best candidate; `not_evaluated` to Copywriter with outcome `needs_review`.
- **FR-045**: The loop cap MUST be the resolved tier value (UMKM 2, enterprise 3); content-filter retries count as loops; waits for quota MUST NOT count.
- **FR-046**: When loops run out, the engine MUST return the candidate with the highest score (earliest on ties, unscored candidates last) with every finding flagged and outcome `needs_review`; it MUST never report a pass that the gate did not return.
- **FR-047**: Every finding and verdict MUST be emitted as `guardian.finding` and `guardian.verdict` events and stored on the run; BLOCKER findings MUST remain visible on the result and MUST NOT be overridable in this feature.

**G3 middleware**

- **FR-048**: Every tool, library, knowledge base or MCP output that reaches a model (library verbalizations and tags, brand-book passages, similar-asset results) MUST pass G3 middleware: schema validation to typed data first, then prompt attack screening as documents (chunked within service limits), and document delimiters before the model sees it.
- **FR-049**: A G3 detection MUST drop that payload, continue the run without it, emit `guardrail.blocked` with stage `G3` (non-terminal) and record a safety event; tools MUST be allowlisted per agent (for example the Art Director cannot call copy tools).

**Reason chips and preferences**

- **FR-050**: Reason chips MUST be a fixed, localized catalog (`ini_bagus`, `terlalu_ai`, `warna_norak`, `produknya_beda`, `kurang_lokal`, `terlalu_ramai`, `teks_tidak_natural`) attachable to any candidate of a run, submitted with or before the pick.
- **FR-051**: Chips MUST be stored per brand with run, candidate and preset references and MUST update per-preset selection weights with a bounded rule (no preset below a 10% share, default preset always included); they MUST NOT change the Brand Kit version.

**Copywriter**

- **FR-052**: The Copywriter MUST run on `chat` (`gpt-6-luna`, effort `xhigh`, fallback as FR-019) and write Bahasa Indonesia natively in the brand register preset (sapaan, formality, emoji budget), fact-first with at least 2 concrete facts from the brief, producing headline, caption, call to action and 0 to 5 hashtags; English, when requested, MUST be derived from the final Bahasa.
- **FR-053**: Copy MUST be checked in code for: banned phrases (EN and ID lists from the Slop Detector pack plus brand banned terms), 0 em dashes, at most 1 exclamation mark, caption under 60 words for UMKM and under 25 words for enterprise social copy (limits from tier data), emoji budget; a violation MUST trigger one rewrite, then the copy is returned flagged.
- **FR-054**: Prices, promo values, registration numbers and legal text MUST appear in copy only as typed placeholders filled from brief or rules data; required disclaimers MUST be attached by the rules hook (008) as exact strings in a separate field.
- **FR-055**: Copy MUST pass text checks through the rules hook (claims, banned phrases, disclaimers present) and its findings MUST be emitted like Guardian findings with stage `copy`.

**Composer, final gate, save and approval hooks**

- **FR-056**: The engine MUST call a Composer hook (009) with the chosen candidate, copy pack, brand context, selected channels and queued post fixes, and a final gate hook (007 final stage) on the composed assets; until 009 is installed the default Composer hook returns no composed assets and the result is marked `composition: pending`.
- **FR-057**: The engine MUST call a save and approval hook (010) with the result, lineage and audit data; the default implementation MUST store a campaign result record with status `pending_approval`; nothing is published or exported by this feature.
- **FR-058**: The run's audit record MUST include: brief and structured brief, brand kit version and rules pack references, reference asset ids, shot specs, engine requested and served, generations, composite records, picks and chips, Guardian verdicts and findings with rule ids, copy versions, models and deployments used with effort, loops used, credits and cost.

**Events and timeline**

- **FR-059**: The feature MUST freeze additive event types on the 001 envelope v1: `agent.step`, `candidate.ready`, `pick.requested`, `pick.received`, `guardian.finding`, `guardian.verdict`, `loop.iteration`, `copy.ready`, and the `campaign` terminal result shape, reusing `image.partial`, `image.generated`, `image.engine_switched` (005), `status.waiting_quota`, `guardrail.blocked` and `run.*` (001); payloads MUST carry no tenant ids, prompts, free text from users, URLs or binaries (blob path references only).
- **FR-060**: The live timeline MUST render every event type on the seller app (single column, mobile-first) and the console (two-pane), with Bahasa narration keys, partial image previews, the contact sheet, findings drawn on the image as outlined regions with short notes, loop progress ("Putaran n dari cap"), waiting states, engine switch notices, the estimate versus actual cost and the final result.
- **FR-061**: The timeline MUST resume after disconnects and the 200-second stream close using the last event id, deduplicate by sequence number, rebuild from stored events after a reload, and show the run summary when events have expired.
- **FR-062**: Motion MUST be restrained (150 to 250 ms, only on state changes, respecting reduced motion); the UI MUST follow the anti-slop rules (Fluent 2 pure flat, no gradients, sparkle icons, emoji-as-icons, shimmer "AI is thinking" skeletons).

**Cancellation, failure and credits**

- **FR-063**: Members with `runs.cancel` MUST be able to cancel queued, running or pick-waiting campaign runs; after the request no new model or image call may start, in-flight outputs are discarded, and the run ends `run.cancelled` with completed operations settled and the rest refunded.
- **FR-064**: Failures MUST end with `run.failed` and a coded reason (`BRIEF_AGENT_FAILED`, `ART_DIRECTOR_FAILED`, `NO_CANDIDATES`, `RUN_DEADLINE_EXCEEDED`, 005 `IMAGE_*` codes, `SYSTEM_RESTART`); unused reservations MUST be refunded; safety blocks MUST refund in full.
- **FR-065**: When a later step (Copywriter, Composer hook, save hook) fails after a composited candidate exists, the run MUST end succeeded with outcome `partial`, listing what is missing.
- **FR-066**: Actual usage (text tokens per deployment and effort, image operations, safety calls) MUST be recorded in the usage ledger per run and reconciled into the settlement; the result MUST show the actual IDR cost next to the estimate.

**Replay**

- **FR-067**: The UMKM owner or an enterprise admin MUST be able to pin a completed campaign run as a replay (at most 5 per tenant, `REPLAY_PIN_LIMIT` beyond), copying its events and result references into a durable record without the event expiry, and unpin it.
- **FR-068**: Any member, including demo sessions, MUST be able to start a replay as run kind `campaign_replay` costing 0 credits and making no model or image calls; it re-emits the recorded event sequence with relative timing compressed to at most 90 seconds, and every surface MUST label it "Putar ulang"; pick, approval and export MUST be unavailable on replays.

**Tenancy, security and observability**

- **FR-069**: All campaign data (runs, candidates, picks, chips, replays, audit) MUST be tenant-scoped with the tenant taken only from the session; every read, pick, link, pin and replay MUST verify ownership and return not-found for other tenants; a cross-tenant negative test suite MUST cover brief options, estimate, run detail, candidate links, pick, chips, pin and replay.
- **FR-070**: Every agent step, image step, hook call and loop MUST emit OTel GenAI spans with `jagarupa.tenant`, `jagarupa.tier`, `jagarupa.run`, `jagarupa.engine`, `jagarupa.loop`, `jagarupa.verdict`, `jagarupa.cost` and latency attributes, and text calls MUST record deployment and reasoning effort; traces and logs MUST NOT contain free-text brief content, prompts or personal data.
- **FR-071**: The engine MUST use only the deployments `chat` (Luna `xhigh`), `chat-fallback` (Sol `high`) and, through the 007 hook, `vision-judge` (Sol `high`); it MUST refuse to start if configured effort exceeds `high` for Sol and MUST never use `gpt-6-astra` or `max` effort.
- **FR-072**: Demo sessions MUST be able to start and cancel campaign runs and replays and submit picks for the demo tenants (demo allowlist extended explicitly); pins and reason chip storage MUST be refused for demo sessions.
- **FR-073**: All Studio, timeline, contact sheet, chip, refusal, error and progress copy MUST live in the Bahasa and English message files from the first commit, Bahasa default, casual register for the seller app and formal for the console where copy differs.

### Key Entities *(include if feature involves data)*

- **Campaign brief**: the form input of a run (tier-shaped fields per FR-002 and FR-003), stored on the run; lineage to a previous run when restored.
- **Structured brief**: normalized output of the Brief agent (FR-018), versioned schema, stored on the run.
- **Campaign run**: a 001 run of kind `campaign` with brief, resolved profile snapshot (loop cap, N, qualities, deadline, pick timeout), brand context snapshot reference, engine fields (005), pick state, loop count, outcome (`passed`, `needs_review`, `partial`), result references, credits and cost.
- **Brand context snapshot**: resolved brand version, rules pack references, presets and weights, register, banned terms, regulated facts for the product, citations (enterprise); stored once per run.
- **Reference set**: per candidate: product cutout id, style reference ids, store and prop ids, with roles and order.
- **Shot spec**: validated per candidate and per loop (FR-025, FR-026), with the rendered prompt hash (not the prompt text in events).
- **Candidate**: id, run, index, loop, stage (`draft`, `refine`, `final`), shot spec, reference set, generation id, composite record, working image reference, safety status, Guardian verdict, status (`ready`, `blocked`, `discarded`, `picked`, `best`).
- **Composite record**: cutout id, placement box, scale, feather, shadow source, color match parameters, raw generation id.
- **Pick**: run, candidate, actor, time, automatic flag, chips on each candidate.
- **Preset preference**: per brand: per-preset weights, chip counts, last update; bounded.
- **Guardian verdict and finding**: frozen hook contract (FR-043) stored per candidate and stage.
- **Copy pack**: per language: headline, caption, call to action, hashtags, placeholders, attached disclaimers, check results, flags.
- **Campaign result**: outcome, chosen or best candidate, copy pack, composed asset references (when 009 exists), approval status (`pending_approval`), audit reference.
- **Replay**: pinned source run, copied event sequence and references, pinned by, time; replay runs of kind `campaign_replay` reference it.
- **Tier campaign profile**: configuration per tier: loop cap, N default, draft and final qualities, judge escalation, product requirement and max products, languages, copy limits, pick timeout, active deadline, brief field sets.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A UMKM seller with a confirmed kit completes the brief and starts a run in under 60 seconds with at most 6 taps after choosing the product (measured in 5 moderated trials on a mid-range Android phone).
- **SC-002**: With the default engine on `dev`, the contact sheet appears within 60 seconds (p50) and 120 seconds (p95) of start, and a UMKM run reaches its result within 3 minutes (p50) and 5 minutes (p95), excluding time waiting for the pick.
- **SC-003**: 100% of candidates that feature a product carry a composite record showing the original cutout pasted, and 0 image requests include a logo asset (audited over all runs of a test day).
- **SC-004**: 100% of the must-refuse golden briefs are refused before any model or image call, and 0 credits are charged for them.
- **SC-005**: 0 runs exceed the tier loop cap, and 0 runs report a pass that the Guardian gate did not return (every run ends `passed`, `needs_review` or `partial` with reasons).
- **SC-006**: Across 20 forced disconnects and 3 page reloads during runs, the timeline shows every event exactly once and in order.
- **SC-007**: 100% of runs show an IDR estimate before start; the average actual UMKM run cost with the default engine is at most about USD 0.16 (target 0.14), recorded in the usage ledger.
- **SC-008**: After cancellation, no new model or image call starts later than 5 seconds after the request, and credits reconcile to 0 difference for 100% of cancelled and failed runs.
- **SC-009**: Across the 10 UMKM golden briefs, delivered Bahasa copy has 0 banned phrases, 0 em dashes, at least 2 brief facts per caption and stays within the length limits.
- **SC-010**: 100% of emitted campaign events validate against the frozen event schema in contract tests and in the live happy-path run.
- **SC-011**: A pinned replay plays end to end within 90 seconds with 0 model calls and 0 credits.
- **SC-012**: The cross-tenant suite shows 0 cases where one tenant can read, pick, link, pin or replay another tenant's campaign data.

## Assumptions

- Features 001 to 005 are merged: run lifecycle, envelope and SSE proxy; `dev` deployments and blocklists; library with cutouts; resolved Brand with presets and regulated facts; `ImageService` with render plan, pricing, qualities, fallback and image safety.
- Credits follow 005: image credits by stage quality times the engine multiplier; text calls are covered by a fixed per-run credit from configuration (seeded 0 for the hackathon) while their actual USD is recorded.
- The tier campaign profile is configuration seeded as: UMKM loop cap 2, N 4, draft `low`, final `medium`, escalation `borderline`, product required, max products 1, caption under 60 words; enterprise loop cap 3, N 4, draft `medium`, final `high`, escalation `always`, product optional, max products 1, social copy under 25 words; both: pick timeout 10 minutes, active deadline 10 minutes, draft stage deadline 3 minutes.
- Channel ids, ratios, generation request sizes, safe zones and generation mode (`generate`, `cutout_on_white`, `real_photo_only`) are read from the versioned channel pack catalog (doc 09); this feature seeds only these fields for the packs it offers, and 009 extends the same packs with export rules.
- The Indonesian context pack (settings, props, light, negative list) and the reason chip catalog are versioned configuration seeded from doc 20.
- Style references prefer approved final assets; until 010 approvals exist, library photos are used (FR-022).
- The UMKM playbook knowledge base and enterprise brand books are consumed only through the Brand Knowledge hook; Foundry IQ wiring is 012.
- Voice brief (speech to text into the form) is a later enhancement; the form is typed or tapped.
- The api runs as a single replica (001, 002), so pick waits and live fan-out are in-process with events persisted.

## Out of Scope

- Guardian and Slop Detector scoring internals, thresholds, judge prompts and escalation logic (007); this feature defines only the gate hook and verdict contract.
- Rules pack content, claim lexicons, disclaimer texts and pack resolution (008).
- Composer rendering (text, logo, halal mark, footer, LUT, grain, crops, JPEG fit), channel export and final-asset content safety (009).
- Saving to the approved library and index, human approval workflow, waivers, export and sharing (010).
- MCP tools (011) and enterprise brand-book ingestion and Foundry IQ retrieval (012).
- Campaign planner, series look, co-brand composer, bundles of several products, voice brief, performance feedback loop.
