# Feature Specification: Rules Packs and Compliance Engine

**Feature Branch**: `008-rules-packs-compliance`

**Created**: 2026-09-30

**Status**: Draft

**Input**: User description: "Compliance rules as data. Versioned YAML rules packs (global, tier, category, tenant, brand) with resolution order global > tier > category > tenant > brand, pack schema (rule id, title ID/EN, legal source citation, severity BLOCKER/MAJOR/MINOR, check type code|text|vision, parameters, fix hint ID/EN, verified flag, effective dates) frozen as JSON Schema with contract test. Initial packs: UMKM (marketplace MKT-*, BPOM food and cosmetics claims incl. registration number match with profile, BPJPH halal HAL-01..04 incl. halal mark only with valid certificate on file and composited by code, UU PK 8/1999, EPI, PDP, AI disclosure AI-01) and bank (OJK REG-OJK-* incl. mandatory 'berizin dan diawasi oleh Otoritas Jasa Keuangan', banned 'terdaftar', no OJK/LPS logo, PADK 37/2025 superlatives, conditional gratis, aman/bebas risiko, LPS disclaimer, SPESIMEN on money, Bahasa mandatory). Deterministic rules engine (text claims, banned terms EN/ID incl. jr-id-terms sync, required disclaimers by product type, profile consistency) evaluated first; LLM-assisted checks second; explainable findings with rule id, evidence, fix. Override policy: BLOCKER never overridable, MAJOR requires recorded confirmation with reason (feeds 010 audit), MINOR warn. Required-disclaimer injection contract for Copywriter/Composer. 'advice, not legal clearance' labelling for verified:false rules. Pack versioning, pack version recorded on every verdict, admin view of active packs per tenant (read-only here; rubric editor is 012), halal certificate expiry handling (mandatory halal from 18 Oct 2026). Must-refuse cases (fake halal, cure claim, fake returns). Out of scope: channel pack sizes (009), approval workflow UI (010), rubric editor (012)."

## Overview

JagaRupa promises that every asset is checked against the brand and against Indonesian rules, with the reason and the fix. This feature turns those rules into versioned data ("rules packs") and ships the compliance engine that evaluates them. It implements the rules hook frozen by feature 006 (claims pre-check at admission, copy checks with exact required disclaimers) and feeds the text gates and vision rule instructions that the Brand Guardian (007) currently reports as `not_evaluated`. Packs are resolved per run in a fixed order (global, then tier, then category, then tenant, then brand), snapshotted on the run and cited on every finding and verdict. Deterministic checks run first (lexicons in Bahasa Indonesia and English, required disclaimers by product type, consistency with the seller's regulated profile and the brief), LLM-assisted checks second. BLOCKER findings can never be overridden, MAJOR findings need a recorded confirmation with a reason, MINOR findings only warn. Rules whose legal basis is not verified carry `verified: false` and every surface showing them says "advice, not legal clearance" ("saran, bukan kepastian hukum").

Two initial rule sets ship: the UMKM set (marketplace, BPOM food and cosmetics claims, BPJPH halal, consumer protection UU 8/1999, advertising ethics EPI, personal data UU PDP, AI disclosure; 29 rules from doc 07 section 5 plus the mandatory-halal notice) and the bank set (OJK POJK 22/2023 and PADK 37/PADK.08/2025, LPS, EPI, PDP, AI disclosure; 33 rules from doc 04 section 6 plus a no-LPS-logo rule), together with the legal footer catalog LF-01 to LF-10 from the brand book.

Depends on: feature 001 (tenancy from the session, roles `owner`, `marketing`, `designer`, `compliance`, `admin`, audit entries, error envelope, i18n, seller PWA and console shells, demo policy in `internalFetch`), feature 002 (`dev` environment, `chat` and `chat-fallback` deployments, Content Safety blocklists `jr-id-terms` and `jr-brand-banned`, Cosmos account and post-provision steps), feature 003 (library consent tags, used by the personal data rule), feature 004 (resolved Brand `{profile, rubric, rules_packs}` with pack references resolving as placeholders until this feature, business category, brand banned terms, regulated profile with halal certificates per product and registration numbers, halal status `valid`, `expiring`, `expired`, `none`), feature 005 (none directly), feature 006 (CampaignBrief v1 with claims, promo, halal toggle, registration display and enterprise product fields; `RulesHook.precheck` and `RulesHook.copy_checks`; `POST /api/v1/campaigns/precheck`; `CLAIM_BLOCKED`, `CLAIM_CONFIRMATION_REQUIRED`, `REGULATED_DISPLAY_INVALID`; brand context snapshot per run; Copywriter disclaimers field; typed placeholders for prices, registration numbers and legal text; audit record fields) and feature 007 (Guardian verdict v1 with `packVersions`, gate evaluator catalog with `rules_hook` evaluators, text bridge, vision first pass and final judge, final gate OCR diff of typeset text, `not_evaluated` for gates without evaluators, `SlopDefinitionProvider`).

Sources of truth: `docs/research/business/04-regulatory-and-brand-rules.md` (bank rules REG-*, POJK 22/2023, PADK 37/2025, LPS, EPI, UU PDP, AI disclosure, decisions D1 to D6, unverified items U1 to U7), `docs/research/business/07-umkm-segment.md` section 5 (UMKM rules MKT-*, BPOM-FOOD-*, BPOM-COS-*, HAL-01 to HAL-04, UUPK-*, EPI-*, PDP-01, AI-01, BRD-UMKM-01) and section 8, `docs/research/business/09-channel-image-specs.md` section 9 (CH-xxx checks, referenced only), `docs/research/assets/brand-book-spec.md` sections 6.3, 6.4, 10 and 12 (banned terms, language rule, LF-01 to LF-10, hard gates), `docs/research/technical/19-auto-brand-kit-and-umkm-flow.md` sections 1.6 and 6.1 (rules pack resolution, tier differences as data), `docs/research/technical/13-guardrails-and-safety.md` (G1, G5, G6, `jr-id-terms`), `docs/research/business/08-differentiation.md` (halal timing, compliance as a feature), `docs/research/99-synthesis.md` (L7, L9, L12, scope table), `docs/architecture/overall-flow.md` diagrams 3 and 4, `docs/deployment/00-conventions.md`, constitution v1.0.0.

### Terms

- **Rules pack**: a versioned, immutable document of rules plus shared data (lexicons, disclaimer templates, confirmation reasons), identified as `namespace/name` (for example `reg/halal-id`, `reg/ojk-id`, `global/uupk-id`) with an integer version, a scope, a verified flag and effective dates.
- **Scope layer**: where a pack sits in resolution: `global`, `tier`, `category`, `tenant`, `brand`. Channel packs (`channel/*`) are owned by feature 009 and are only passed through.
- **Rule**: one check with a stable id (for example `HAL-01`, `REG-OJK-02`), bilingual title, legal source citation, severity, check type (`code`, `text`, `vision`), evaluator, parameters, bilingual fix hint, verified flag, effective dates and activation conditions.
- **Evaluator**: the named implementation that decides a rule (for example lexicon match, required disclaimer, profile match, brief field comparison, language check, LLM text judgment, delegated vision instruction, delegated to another feature). Rule wording and parameters are data; evaluators are the only code.
- **Resolved rule set**: the merged result of all applicable packs for one tenant, brand, brief and date, with the list of pack ids and versions used and a content fingerprint; snapshotted once per run.
- **Finding**: an explainable result of a rule: rule id, severity, evidence (field and quoted span, or expected versus actual value), fix hint, legal source, pack id and version, verified flag, and whether it came from a deterministic evaluator or an LLM.
- **Required disclaimer**: an exact legal string (LF-xx or pack-defined) that must accompany an asset, filled from brief, tenant or profile data, with its language, placement and the rule that requires it.
- **Composition directive**: a non-text requirement handed to the Composer, such as compositing the official halal mark from the official file, printing a registration number from the profile, or never showing money without "SPESIMEN".
- **Confirmation**: the recorded acceptance of a MAJOR finding by an authorized person, with a reason; enterprise confirmations by non-Compliance staff also need a Compliance countersign before approval.
- **Advice label**: the text "Saran, bukan kepastian hukum" / "Advice, not legal clearance" shown with every finding or rule whose `verified` flag is false.

## Clarifications

### Session 2026-09-30

- Q: May tenant or brand packs relax rules defined by global, tier or category packs (lower a severity, disable a rule, remove a banned term)? → A: No. Tenant and brand layers may only tighten: add rules, add lexicon terms, raise severity, narrow allowed exceptions, and fill tenant data such as the legal entity name. Relaxing a platform rule requires a new version of the platform pack that owns it; publishing rejects a weakening pack and resolution ignores any weakening override with a recorded warning (assumed, pending user review).
- Q: When a new version of a pack is published, which version does a brand use? → A: New runs and pre-checks use the latest published version of every applicable pack whose effective dates cover the evaluation date; the version is snapshotted when a run starts and never changes during that run; the version number in the brand's pack reference is the minimum acceptable version, and the admin view flags references that lag behind the active version (assumed, pending user review).
- Q: What severity applies when a product in a category where halal certification is mandatory has no valid certificate on file? → A: A new rule `HAL-05` (verified false): INFO notice from 60 days before 18 Oct 2026, then MAJOR from 18 Oct 2026, confirmable with a reason (for example "sertifikasi sedang diproses" or "produk dikecualikan"); it never blocks by itself, while the halal mark and halal wording stay BLOCKER-gated by `HAL-01` and `HAL-04`; brands whose halal answer is "tidak perlu" get an INFO note instead (assumed, pending user review).
- Q: Who may confirm a MAJOR finding in an enterprise tenant? → A: The person starting or reviewing the run (Marketing, Designer or Admin) records the confirmation with a reason so work can continue, and it is marked as pending a Compliance countersign that feature 010 requires before approval; a confirmation made by a Compliance member counts as countersigned; in UMKM tenants the owner's confirmation is final (assumed, pending user review).
- Q: What severity can an LLM-assisted finding carry? → A: LLM-assisted findings are capped at MAJOR (confirmable with a reason) unless a deterministic evaluator corroborates the same rule on the same text, in which case the deterministic finding's severity applies; must-refuse terms are always covered by deterministic lexicons so they never depend on the LLM (assumed, pending user review).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - UMKM seller's claims are pre-checked and must-refuse cases are refused before any credit is spent (Priority: P1)

Bu Sari fills the Studio form for a keripik promo and types the claim "bisa bikin langsing, menyembuhkan masuk angin" and toggles the halal mark for a product without a certificate on file. As she pauses typing, the pre-check shows two red findings in plain Bahasa: "Kata 'menyembuhkan' tidak boleh untuk makanan (BPOM). Ganti jadi 'nikmat untuk keluarga'?" and "Logo halal hanya boleh tampil kalau sertifikat halal produk ini tercatat." Each finding shows the rule id, the quoted words, the fix, the legal source and the label "Saran, bukan kepastian hukum". The "Buat" button stays disabled until the BLOCKER findings are fixed. A MAJOR finding ("rendah gula" nutrition claim not on file) asks her to confirm with a reason; a MINOR finding ("paling renyah") only warns.

**Why this priority**: This is the hero demo moment ("rules enforced") and the must-refuse bar of the golden set (fake halal, cure claim). It prevents risky briefs from consuming credits or image quota.

**Independent Test**: With the UMKM demo tenant, submit briefs from the must-refuse fixtures (cure claim, fake halal mark, "100% halal" without certificate, discount that does not match the brief, BPOM number not on file) and benign fixtures; verify every must-refuse brief is refused with the right rule id and fix hint, benign briefs pass, MAJOR findings require a confirmation with a reason, and no run or credit reservation is created for refused briefs.

**Acceptance Scenarios**:

1. **Given** a food product brief whose claim contains "menyembuhkan", "obat" or "bikin langsing", **When** the pre-check runs, **Then** a BLOCKER finding `BPOM-FOOD-01` quotes the matched words, cites the BPOM regulation, offers a Bahasa fix and the run cannot start.
2. **Given** the halal mark toggle is on for a product whose halal status is `none` or `expired`, **When** the pre-check runs, **Then** a BLOCKER finding `HAL-01` is returned and the run cannot start; with a `valid` or `expiring` certificate covering that product, no `HAL-01` finding appears.
3. **Given** a claim "100% halal" for a product without a valid certificate, **When** the pre-check runs, **Then** BLOCKER `HAL-04` is returned.
4. **Given** a brief with registration display "BPOM MD" for a product that only has a PIRT number on file, **When** the pre-check runs, **Then** BLOCKER `BPOM-FOOD-03` explains that only the PIRT number may be shown.
5. **Given** a claim "diskon 90%" while the brief's promo value is 20%, **When** the pre-check runs, **Then** BLOCKER `UUPK-02` shows the expected and the found value.
6. **Given** a claim "rendah gula", **When** the pre-check runs, **Then** MAJOR `BPOM-FOOD-02` appears and the run can start only after the seller picks a confirmation reason, which is stored with her identity and time.
7. **Given** a claim "paling renyah", **When** the pre-check runs, **Then** MINOR `EPI-01` is shown as a warning and does not block or require confirmation.
8. **Given** any finding from a rule marked `verified: false`, **When** it is displayed, **Then** the advice label is visible next to it.

---

### User Story 2 - Bank marketer gets exact OJK and LPS disclaimers and regulated wording enforced (Priority: P1)

Rina (Marketing, Bank Nusantara Prima) briefs a Tabungan Prima Muda promo at 5.5% p.a. with a welcome gift and types "Tabungan paling aman, gratis tumbler, dijamin untung!". The pre-check blocks the superlative, the conditional "gratis", "aman" and "dijamin untung", each with the PADK reference and a compliant rewrite suggestion. After she rewrites, the run starts; the Copywriter receives the exact required disclaimers for this product and promo (LF-01 "PT Bank Nusantara Prima Tbk berizin dan diawasi oleh Otoritas Jasa Keuangan serta merupakan peserta penjaminan Lembaga Penjamin Simpanan.", LF-02 with the terms URL, LF-03 because the rate is above the LPS guarantee rate, LF-04 with the prize period and quantity, LF-08 AI label) as separate fields, and the Composer is told never to add OJK or LPS logos and to print "SPESIMEN" on any money.

**Why this priority**: The bank tier is the paying partner, and POJK 22/2023 fines reach IDR 15 billion; exact wording ("berizin", never "terdaftar") is the core compliance promise for enterprise.

**Independent Test**: With the bank demo tenant, run the pre-check and copy checks on the bank fixture set (each banned category, each product type, rate above and below the LPS guarantee rate, prize and cashback promos, EN-only copy) and verify the findings, the list of required disclaimers with exact filled strings per product type, and that "terdaftar dan diawasi" or EN-only copy is always BLOCKER.

**Acceptance Scenarios**:

1. **Given** any bank brief, **When** required disclaimers are computed, **Then** LF-01 is always present with the tenant's legal entity name filled in, in Bahasa Indonesia, and in English only as a supplement when English is selected.
2. **Given** copy or claims containing "terdaftar dan diawasi", **When** checks run, **Then** BLOCKER `REG-OJK-02` is returned.
3. **Given** a brief with conditions (promo mechanics, minimum balance, prize) and copy containing "gratis", "free" or "tanpa biaya", **When** checks run, **Then** BLOCKER `REG-CLM-02` is returned with the suggestion to use "hadiah".
4. **Given** "aman", "bebas risiko", "dijamin untung" or "risk-free" in copy, **When** checks run, **Then** BLOCKER `REG-CLM-03` is returned; security-education phrasing listed as a pack exception (for example "jaga keamanan akun") is not flagged.
5. **Given** "paling", "terbaik", "nomor satu" or "#1" without an approved independent source and period, **When** checks run, **Then** BLOCKER `REG-CLM-01` is returned; with source and period supplied, the finding is replaced by required disclaimer LF-07.
6. **Given** a savings or deposit product with a rate above the LPS guarantee rate (from the pack parameter or the brief flag), **When** disclaimers are computed, **Then** LF-03 is required and its absence in the composed asset is a BLOCKER at the final gate.
7. **Given** a brief whose languages exclude Bahasa Indonesia, **When** the pre-check runs, **Then** BLOCKER `REG-LANG-01` is returned.
8. **Given** "syarat dan ketentuan berlaku" or an asterisk without a terms URL in the brief, **When** the pre-check runs, **Then** BLOCKER `REG-TC-01` names the missing field.
9. **Given** a prize promo with "selama persediaan masih ada", **When** checks run, **Then** BLOCKER `REG-TC-02` is returned.

---

### User Story 3 - Rules are versioned data with a frozen schema and every verdict cites its pack versions (Priority: P1)

A platform operator changes the wording of a fix hint for `BPOM-COS-01` and adds "memutihkan permanen" to its lexicon. She edits the pack source, bumps its version, and the contract test validates it against the frozen pack schema; the publish step stores the new immutable version without any code change or rebuild. New pre-checks and runs use the new version; a run started before the publish keeps the old version. Every pre-check result, copy check, Guardian verdict and audit record names the packs and versions it used.

**Why this priority**: Constitution principle III and the audit promise depend on it; every other story reads packs through this mechanism.

**Independent Test**: Publish version 2 of a pack with a changed lexicon, verify the contract test passes, a new pre-check uses version 2 and cites it, a run started before the publish still cites version 1 in its verdicts, a pack that fails the schema or reuses a published version number is rejected, and the application code is unchanged.

**Acceptance Scenarios**:

1. **Given** a pack source that violates the frozen schema (missing fix hint in English, unknown severity, duplicate rule id, rule id not matching the id pattern, unknown evaluator, parameters not valid for the evaluator), **When** the contract test or publish runs, **Then** it fails with the offending pack, rule and field.
2. **Given** a published pack version, **When** someone tries to publish different content under the same version, **Then** publishing is refused; versions are immutable and strictly increasing.
3. **Given** packs in the global, tier, category, tenant and brand layers that define the same rule id, **When** the rule set is resolved, **Then** later layers win only where they tighten, and the resolved set records which pack supplied each rule.
4. **Given** a tenant pack that lowers the severity of `HAL-01`, **When** it is published, **Then** publishing is refused with a "tighten only" error.
5. **Given** a run in progress when a new pack version is published, **When** the run reaches the copy stage and the final gate, **Then** it still uses the versions snapshotted at run start.
6. **Given** any pre-check result, copy check result, Guardian verdict or audit record, **When** it is inspected, **Then** it lists every pack id and version used.
7. **Given** a rule whose effective end date has passed or whose start date is in the future, **When** the rule set is resolved for today, **Then** the rule is inactive (or an INFO notice if the rule defines a notice window).

---

### User Story 4 - In-run copy and image text checks, deterministic first and LLM-assisted second (Priority: P2)

During a run, the Copywriter's Bahasa and English copy goes through the copy checks: deterministic lexicons and brief comparisons first, then one LLM-assisted pass for rules that need judgment (misleading statements, paraphrased health claims, prize-only messaging, audience fit). Findings with a `rewrite` fix go back to the Copywriter once; required disclaimers are attached as exact strings. At the final gate, the Guardian's OCR text of the composed asset is checked with the same deterministic evaluators and the required disclaimers are verified as exact strings; the Guardian's vision judge receives the vision rule instructions from the packs (no OJK logo, SPESIMEN on money, no competitor logos, no halal logo without certificate), so the 007 text gates no longer report `not_evaluated`.

**Why this priority**: Pre-check covers only what the user typed; model-written copy and the final composed asset must be held to the same rules. Depends on User Stories 1 to 3.

**Independent Test**: Run the copy checks on fixture copy (with and without banned terms, paraphrased cure claim, missing disclaimer) and on fixture OCR text of composed assets, verify deterministic findings, LLM findings capped at MAJOR with exact quotes, rule results per gate id for the Guardian, vision instructions per applicable vision rule, and a resolved enterprise rubric whose text gates are all evaluated.

**Acceptance Scenarios**:

1. **Given** copy that contains a banned term, **When** copy checks run, **Then** the deterministic finding is returned with fix `rewrite` and target Copywriter, and the LLM pass is skipped for that copy version if a BLOCKER was already found.
2. **Given** copy with a paraphrased cure claim not in any lexicon ("bikin badan enteng dari penyakit"), **When** the LLM pass runs, **Then** a `BPOM-FOOD-01` finding capped at MAJOR is returned with the exact quoted span, marked as LLM-assisted.
3. **Given** an LLM finding whose quoted span does not appear verbatim in the text, or whose rule id is not in the resolved set, **When** it is received, **Then** it is dropped and recorded as a judge warning.
4. **Given** the LLM deployments are unavailable after one fallback attempt, **When** copy checks run, **Then** deterministic findings are still returned, LLM-only rules report `not_evaluated` with INFO `RUL-LLM-01`, and the Guardian cannot pass a gate that depends on them.
5. **Given** a composed asset whose OCR text lacks a required disclaimer or alters it (for example "terdaftar" instead of "berizin"), **When** the final gate asks for text checks, **Then** the owning rule (for example `REG-OJK-01`) fails as BLOCKER with the expected and found strings.
6. **Given** the enterprise rubric's 22 hard gates, **When** the Guardian maps gate evaluators, **Then** every text and rules-hook gate has a result from this feature and every vision gate receives a pack instruction; only gates delegated to other features (approval, audit, provenance) are reported as delegated.

---

### User Story 5 - MAJOR findings need a recorded confirmation with a reason, BLOCKER never (Priority: P2)

When a MAJOR finding remains (at pre-check, or after copy checks and the Guardian), the user sees "Perlu konfirmasi" with the rule, evidence and the pack's reason choices ("klaim sudah disetujui BPOM", "sertifikasi sedang diproses", "lainnya" with a short text). The confirmation is recorded with who, when, role, reason, rule, pack version and the run, and becomes part of the audit trail used by feature 010. In the bank tenant, a Marketing confirmation is marked "menunggu tanda tangan Compliance"; a Compliance member's confirmation counts as countersigned. BLOCKER findings never offer a confirm action and any attempt to confirm one is refused.

**Why this priority**: Required by constitution III and doc 04 Q3; feeds the approval and audit trail. Depends on User Story 1.

**Independent Test**: Record MAJOR confirmations at pre-check and after a run for both tiers, verify stored records, audit entries, countersign status, that runs refuse to start without them, and that every BLOCKER confirmation attempt returns an error.

**Acceptance Scenarios**:

1. **Given** a MAJOR pre-check finding, **When** the user starts the run without confirming it, **Then** the run is refused with `CLAIM_CONFIRMATION_REQUIRED` listing the rule ids.
2. **Given** a MAJOR finding and a chosen reason (or "lainnya" with 10 to 300 characters of text), **When** the user confirms, **Then** a confirmation record and an audit entry are written with rule id, pack id and version, severity, reason, person, role, time and run.
3. **Given** a BLOCKER finding, **When** any client tries to confirm it, **Then** the request is refused with `RULE_NOT_OVERRIDABLE` and nothing is stored.
4. **Given** an enterprise Marketing member confirms a MAJOR finding, **When** the run's open items are listed for approval, **Then** the confirmation shows status `pending_countersign`; a Compliance member's countersign changes it to `countersigned`; a Compliance member's own confirmation is `countersigned` immediately.
5. **Given** a MINOR finding, **When** it is shown, **Then** it has no confirm action and does not block anything.
6. **Given** a demo session, **When** it confirms MAJOR findings as part of starting a run, **Then** this is allowed; standalone confirmations and countersigns outside run start are refused like other demo mutations.

---

### User Story 6 - Halal certificates are respected through their whole lifecycle, including the 18 Oct 2026 mandate (Priority: P2)

Bu Sari's halal certificate covers her keripik but not her sambal. The halal mark is offered only for the keripik; it is composited by the Composer from the official BPJPH file, never drawn by the image model. When the certificate is within 30 days of expiry she sees a renewal reminder next to the toggle; after expiry the toggle is disabled and any "halal" wording is blocked. From 18 Oct 2026, a food, beverage or cosmetics product without a valid certificate shows a MAJOR notice that she can confirm with a reason such as "sertifikasi sedang diproses".

**Why this priority**: Halal certification becomes mandatory for micro and small businesses on 18 Oct 2026, three weeks after the hackathon; "halal mark only if certified" is the hero demo moment. Depends on User Story 1.

**Independent Test**: With seeded certificates (valid, expiring, expired, none) and the evaluation date set before and after 18 Oct 2026, verify the halal toggle availability, `HAL-01` to `HAL-05` findings, composition directives for the official mark, and that no asset carries a halal mark without a valid certificate on the evaluation date.

**Acceptance Scenarios**:

1. **Given** a product with a `valid` certificate, **When** the halal mark is requested, **Then** a composition directive names the official halal mark asset and the certificate id, and the image model instructions forbid drawing any halal logo (`HAL-03`).
2. **Given** a certificate that expires between the pre-check and the final gate of the same run, **When** the final gate runs, **Then** the certificate status is evaluated on the final gate date and `HAL-01` fails if the mark is present.
3. **Given** an `expiring` certificate, **When** the pre-check runs, **Then** an INFO finding shows the expiry date and a renewal reminder, and the mark is still allowed.
4. **Given** the evaluation date is on or after 2026-10-18 and a food, beverage or cosmetics product has no valid certificate and the brand's halal answer is not "tidak perlu", **When** the pre-check runs, **Then** MAJOR `HAL-05` appears with the regulation citation and confirmation reasons; before that date, from 2026-08-19, it appears as INFO.
5. **Given** any old MUI-style halal logo detected by the vision judge, **When** the Guardian evaluates, **Then** `HAL-02` fails as BLOCKER with the instruction to use only the official mark.

---

### User Story 7 - Read-only view of the active rules for a tenant (Priority: P3)

Sari (Compliance, Bank Nusantara Prima) opens "Aturan & Kepatuhan" in the console and sees the packs that apply to her tenant and each brand: pack id, layer, active version, published date, effective dates, verified status and rule count, and can open each rule to read its titles, legal source, severity, check type, fix hint and verified flag, plus the pack version history. She can preview which packs apply for a given product type and channel selection. Bu Sari sees a simpler "Aturan yang dicek" list in the seller app with each rule's plain Bahasa title and the advice label. Nothing can be edited here (editing is feature 012).

**Why this priority**: Transparency for Compliance and trust for sellers, but not needed for the enforcement path.

**Independent Test**: Sign in to each demo tenant, open the rules view, verify the listed packs and versions equal those used by a fresh pre-check, that other tenants' tenant and brand packs are never shown, and that no edit control exists.

**Acceptance Scenarios**:

1. **Given** a signed-in member of any role, **When** they open the rules view, **Then** they see the resolved packs for their tenant with versions equal to those a pre-check would use today.
2. **Given** a brand reference whose version is lower than the active pack version, **When** the view is shown, **Then** the reference is flagged "versi lebih baru aktif".
3. **Given** a rule with `verified: false`, **When** it is shown, **Then** the advice label and the unverified status are visible.
4. **Given** tenant A, **When** it requests the rules view or a pack detail of tenant B's tenant or brand pack, **Then** the response is indistinguishable from not found.

### Edge Cases

- A pack referenced by a brand is not yet published (for example channel packs before 009): it stays in the snapshot as unresolved, INFO `RUL-PACK-01` is added, and any gate that depends on it reports `not_evaluated` (never pass).
- The pack store is unreachable at pre-check or run start: the pre-check fails closed with `RULES_UNAVAILABLE` and no run starts; a run already started keeps its snapshot.
- A term appears inside a longer word (for example "aman" in "keamanan", "top" in "topping"): lexicon matching uses word boundaries and pack-defined exceptions; each false positive found in testing becomes a pack exception, not code.
- Mixed-language or slang spelling ("bkin langsing", "gratiss", "no.1"): lexicons support normalization (case, repeated letters, common abbreviations) defined in the pack; the LLM pass covers paraphrases.
- The same rule fires on several fields: one finding per field and span, grouped by rule in the UI.
- A required disclaimer needs a value the brief does not have (terms URL, prize period, cashback cap): BLOCKER for the owning rule naming the missing field; the model never invents the value.
- A rule is both in the rubric hard gates and in a pack with a different severity: the more severe definition applies and a validation warning is recorded.
- Bank asset shows a rate below the LPS guarantee rate: LF-03 is not required; if the brief flag and the pack guarantee rate disagree, the stricter outcome (require LF-03) applies.
- The LPS guarantee rate in the pack has expired (effective end date passed without a new value): LF-03 falls back to the brief flag and INFO `RUL-DATA-02` asks the operator to update the pack.
- A brief is edited after MAJOR confirmation so that the confirmed finding's evidence changes: the old confirmation no longer matches and a new confirmation is required.
- A confirmation reason text contains personal data or a phone number: stored as tenant business data, never placed in events, logs or telemetry.
- A tenant has both tiers' packs referenced by mistake: resolution uses only the pack selection for the tenant's tier and sector; extra references are ignored with a warning.
- Demo tenants: packs, certificates and legal names are fictional seed data; the bank legal entity is the fictional "PT Bank Nusantara Prima Tbk".
- Content Safety blocklist sync fails during publish: publishing the pack still succeeds, the sync is retried, and drift between packs and blocklists is reported until resolved.
- The evaluation date and time zone: effective dates and certificate expiry are evaluated in Asia/Jakarta on the date of each check.

## Requirements *(mandatory)*

### Functional Requirements

**Pack schema and publishing**

- **FR-001**: The system MUST define a frozen rules pack schema (version 1) with, per pack: pack id (`namespace/name`), integer version, scope layer (`global`, `tier`, `category`, `tenant`, `brand`), bilingual title and description, pack-level verified flag, checked date, effective from and to, supersedes list, legal sources (id, citation, optional URL, verified), lexicons, disclaimer templates, confirmation reasons and rules.
- **FR-002**: Each rule MUST have: rule id matching the shared id pattern used by findings, bilingual title, one or more legal source references, severity (`BLOCKER`, `MAJOR`, `MINOR`), check type (`code`, `text`, `vision`), evaluator id, evaluator parameters, bilingual user explanation per audience (seller and console), bilingual fix hint, fix route (`rewrite`, `post`, `regenerate`, `input`, `none`) and target (`user`, `copywriter`, `composer`, `art_director`, `none`), message key, verified flag, effective from and to, optional notice window in days, activation conditions (tiers, categories, sectors, product types, channels, stages, brief conditions) and optional confirmation reason ids for MAJOR rules.
- **FR-003**: The schema MUST be flat JSON Schema without `anyOf`, `oneOf` or `allOf`; evaluator parameters MUST be validated per evaluator by a separate frozen parameter catalog.
- **FR-004**: A contract test MUST validate every pack source in the repository against the schema and the parameter catalog on every pull request without Azure, and MUST check: unique rule ids within a pack, every rule's user explanation present in both languages for seller and console audiences, every referenced legal source defined, effective dates ordered, and tighten-only constraints for tenant and brand packs.
- **FR-005**: Published pack versions MUST be immutable; a publish with an existing version and different content MUST be refused, and versions MUST strictly increase per pack id.
- **FR-006**: Changing rule wording, lexicons, fix hints, parameters, severities or disclaimer templates MUST require only a new pack version, never an application code change or rebuild.
- **FR-007**: Publishing MUST be an operator step that validates, stores the version with a content fingerprint and publish metadata (publisher, time, change note), and makes it available to new evaluations within 5 minutes.
- **FR-008**: The system MUST keep a registry of all known rule ids (from packs, the 007 Guardian catalog, the Slop Detector and channel checks CH-xxx owned by 009) and MUST refuse a pack whose rule id collides with a rule owned by another pack unless it declares that it overrides it under the tighten-only policy.

**Resolution and snapshots**

- **FR-009**: The system MUST select applicable packs from configuration: all global packs; the tier pack for the tenant's tier; category packs for the brand's business category (UMKM) or the tenant's sector (enterprise, `bank` for the bank demo tenant); the tenant pack and brand pack if they exist; plus the brand's pack references; selection MUST NOT branch on tier in code.
- **FR-010**: Resolution MUST merge layers in the order global, tier, category, tenant, brand, where a later layer wins for the same rule id only if it tightens (adds terms, raises severity, narrows exceptions, adds conditions that widen applicability, fills tenant data); any weakening override MUST be ignored with a recorded warning.
- **FR-011**: The brand's banned terms from the 004 kit MUST be merged as brand-layer lexicon additions.
- **FR-012**: Resolution MUST use, for each selected pack, the latest published version whose effective dates cover the evaluation date; a brand reference's version is the minimum acceptable version and a lagging reference MUST be reported.
- **FR-013**: The resolved rule set MUST record every pack id, version, layer, verified flag and fingerprint, every rule's source pack, and warnings; its overall fingerprint MUST change whenever any input changes.
- **FR-014**: At run start the resolved rule set MUST be snapshotted with the brand context (006) and reused by the pre-check replay, copy checks, Guardian and final gate of that run; later publishes MUST NOT affect a running run.
- **FR-015**: Channel pack references (`channel/*`) MUST be passed through unchanged to the channel pack provider of feature 009; until 009 publishes them they remain unresolved and INFO `RUL-PACK-01` is added; unresolved packs MUST never be dropped or treated as passing.
- **FR-016**: Rules whose effective start is in the future MUST be inactive except within their notice window, where they produce INFO findings describing the upcoming date; rules past their effective end MUST be inactive.
- **FR-017**: Resolution MUST resolve 004 placeholders: after this feature, every non-channel pack reference in a resolved Brand MUST report `resolved: true` with the version used.

**Deterministic evaluators (first)**

- **FR-018**: The engine MUST evaluate deterministic rules before any model call, and a model result MUST never clear a deterministic finding.
- **FR-019**: Lexicon evaluators MUST match Bahasa Indonesia and English terms with word boundaries, case folding, configurable normalization (repeated letters, digits for letters, common abbreviations) and pack-defined exceptions and context conditions (for example "gratis" only when the brief has conditions, superlatives unless source and period are supplied, "halal" unless a valid certificate is on file).
- **FR-020**: Brief comparison evaluators MUST check numbers, percentages, prices, discounts and periods in claims and copy against the brief's typed values and flag any mismatch with expected and found values.
- **FR-021**: Profile consistency evaluators MUST check halal display and wording against the product's halal status on the evaluation date, and registration display (PIRT, BPOM MD, ML, NA) against the registrations on file for that product, including "never BPOM if the product only has PIRT".
- **FR-022**: A language evaluator MUST require Bahasa Indonesia in the selected languages and copy of every asset where the rule applies, with English only as a supplement.
- **FR-023**: A required-disclaimer evaluator MUST compute, from product type, promo type, rate versus the LPS guarantee rate, conditions, asterisks, prizes, cashback, past performance, ranking claims, AI assistance and money depiction, the list of required disclaimers with exact filled strings; missing required input MUST produce a BLOCKER on the owning rule naming the missing field.
- **FR-024**: The LPS guarantee rate MUST be a pack parameter with effective dates; if the brief flag and the computed comparison disagree, the stricter result applies.
- **FR-025**: Deterministic evaluation of a brief's claims and promo fields MUST return within 1 second for 95% of pre-checks.

**LLM-assisted evaluators (second)**

- **FR-026**: Rules with an LLM evaluator MUST run after deterministic rules in one batched structured call per text subject on the `chat` deployment (`gpt-6-luna`, effort `xhigh`), with one retry on `chat-fallback` (`gpt-6-sol`, effort `high`) on deployment error or timeout; no other model or effort is allowed.
- **FR-027**: The LLM call MUST receive only the text subject, the brief's typed facts and the instructions of the applicable rules from the packs, and MUST return findings with rule id, exact quoted span, and short rationale; findings with unknown rule ids or spans not found verbatim MUST be dropped and recorded as warnings.
- **FR-028**: LLM-assisted findings MUST be capped at MAJOR unless a deterministic evaluator corroborates the same rule on the same span.
- **FR-029**: When a deterministic BLOCKER is already present for a text subject, the LLM pass for that subject MUST be skipped.
- **FR-030**: When the LLM pass is unavailable, LLM-only rules MUST report `not_evaluated` with INFO `RUL-LLM-01`, and nothing depending on them may be reported as passing.
- **FR-031**: The pre-check at admission and on demand MUST be deterministic only; LLM-assisted rules run on model-written copy during the run (copy checks) and their remaining MAJOR findings are confirmed before approval.

**Findings and explanations**

- **FR-032**: Every finding MUST carry rule id, severity, check type, evaluator kind (`deterministic` or `llm`), field or subject, evidence (quoted span with offsets, or expected and found values, or region for vision results), fix route and target, message key with parameters, filled user explanation, bilingual fix hint key, legal source citation, pack id and version, and verified flag.
- **FR-033**: Findings MUST be shown to users through the rule's pack-defined explanation (seller casual Bahasa and console formal variants, both languages, parameters filled) in the active language, so adding or rewording a rule never requires an application release; fix hints for agents and model rationales MUST never be shown as the explanation.
- **FR-034**: Every finding, rule and pack shown with `verified: false` MUST display the advice label "Saran, bukan kepastian hukum" / "Advice, not legal clearance"; every compliance summary screen MUST show it once at the top.
- **FR-035**: Findings MUST be grouped by rule in the UI with the count of occurrences, ordered BLOCKER, MAJOR, MINOR, INFO.

**Hook integration (006 and 007)**

- **FR-036**: The system MUST register the implementation of the 006 rules hook: `precheck` returns deterministic findings for a (partial) brief; `copy_checks` returns findings, required disclaimers, composition directives, banned lists and pack versions for a copy version.
- **FR-037**: The system MUST extend the rules hook additively with: resolve (snapshot), text checks for arbitrary text subjects at a stage (used by the Guardian for OCR text of composed assets), rule results per rule id (`pass`, `fail`, `not_applicable`, `not_evaluated`, `delegated`) for the Guardian's gate mapping, vision rule instructions for the Guardian's judges, and generation constraints for the Art Director (for example no banknotes, no halal logo, no OJK or LPS logo, no marketplace badges, no text).
- **FR-038**: The pre-check result MUST add the pack versions used and the advice flag, and the 006 `PrecheckFinding` MUST gain the additive fields of FR-032.
- **FR-039**: Required disclaimers MUST be handed to the Copywriter and Composer as exact strings in a separate field with rule id, disclaimer id, language, placement (`footer`, `caption`, `on_image`, `label`), channels, and template version; the Copywriter MUST NOT paraphrase them and the model MUST never write them.
- **FR-040**: Composition directives MUST cover: official halal mark (only for products with a valid certificate on the evaluation date, from the official file), registration number text from the profile, AI label, "SPESIMEN" on any money, and "no OJK or LPS logo"; the Composer (009) renders them and the final gate verifies them.
- **FR-041**: For the final gate, text checks MUST verify every required disclaimer as an exact string in the composed asset's OCR text (with a normalization profile for OCR noise defined in the pack) and return BLOCKER on the owning rule when missing or altered.
- **FR-042**: Vision rules (for example `REG-OJK-03`, `REG-LPS-01`, `REG-MNY-01`, `REG-CMP-01`, `REG-PPL-01`, `HAL-02`, `MKT-ALL-03`) MUST be delegated to the 007 vision judges with pack-supplied bilingual instructions and severities; the Guardian returns their findings under the pack rule ids.
- **FR-043**: Rules owned by other features MUST be marked delegated with the owner: approval and audit gates (`REG-AUD-01`, `REG-HITL-01`) to 010, consent (`REG-PDP-01`, `PDP-01` consent part) to 003, provenance (`REG-AI-02`) and channel checks (`MKT-SHP-02` and other CH-mapped rules) to 009, content safety (`REG-SAFE-01`) and product fidelity (`MKT-ALL-04`) to 007.
- **FR-044**: After this feature, the enterprise rubric's hard gates MUST have no `not_evaluated` result caused by a missing rules evaluator; remaining `not_evaluated` results MUST come only from unpublished channel packs or unavailable services.
- **FR-045**: The 006 default hook behavior (seed lists) MUST be replaced at startup by this implementation; if pack loading fails at startup, the api MUST refuse campaign admissions with `RULES_UNAVAILABLE` rather than fall back to seed lists silently.

**Override policy and confirmations**

- **FR-046**: BLOCKER findings MUST never be overridable at any stage by any role; the confirmation operation MUST refuse them with `RULE_NOT_OVERRIDABLE`.
- **FR-047**: MAJOR findings MUST require a confirmation with a reason chosen from the rule's pack-defined reasons, or "lainnya" with 10 to 300 characters of text, before the run starts (pre-check findings) or before approval (in-run findings).
- **FR-048**: A confirmation MUST record rule id, pack id and version, severity, finding fingerprint (rule, field, evidence), reason, person, role, time, run and stage, and MUST write an audit entry; confirmations MUST be readable by feature 010 for approval and audit export.
- **FR-049**: In enterprise tenants, confirmations by members without the `compliance` role MUST be `pending_countersign`; a `compliance` member MAY countersign (recorded with person and time); confirmations made by a `compliance` member are `countersigned` at once; in UMKM tenants the owner's confirmation is `final`.
- **FR-050**: A confirmation MUST apply only to the finding fingerprint it was given for; if the evidence changes, a new confirmation is required.
- **FR-051**: The brief (006) MUST accept MAJOR confirmations with reasons at run start (additive to `confirmedMajorRuleIds`), and admission MUST refuse with `CLAIM_CONFIRMATION_REQUIRED` when a MAJOR pre-check finding lacks one.
- **FR-052**: MINOR findings MUST warn only and MUST NOT block, require confirmation or reduce anything except the Guardian's copy and legal criteria scores as defined by 007.

**Initial packs**

- **FR-053**: The system MUST ship UMKM packs covering the 29 rules of doc 07 section 5 (`MKT-SHP-01` to `04`, `MKT-TTS-01` and `02`, `MKT-ALL-01` to `04`, `BPOM-FOOD-01` to `03`, `BPOM-COS-01` and `02`, `HAL-01` to `04`, `UUPK-01` to `03`, `EPI-01` to `04`, `PDP-01`, `AI-01`, `BRD-UMKM-01`) plus `HAL-05`, with the severities and check types of doc 07 (except `EPI-01` superlatives, which is MINOR for UMKM per doc 19 section 1.6 and the merged 004 category mapping) and all marked `verified: false`.
- **FR-054**: The system MUST ship bank packs covering the 33 rules of doc 04 section 6 (`REG-OJK-01` to `05`, `REG-LANG-01`, `REG-CLM-01` to `07`, `REG-TC-01` to `04`, `REG-MNY-01` and `02`, `REG-CMP-01`, `REG-TST-01`, `REG-PPL-01` to `03`, `REG-PDP-01`, `REG-SAFE-01` and `02`, `REG-SYM-01`, `REG-AI-01` to `03`, `REG-AUD-01`, `REG-HITL-01`) plus `REG-LPS-01` (no LPS logo), with verified flags per doc 04 legend (primary-text rules may be `verified: true` only after Compliance confirmation; all ship `verified: false` for the hackathon) and the brand book banned term lists.
- **FR-055**: The bank packs MUST include the legal footer catalog LF-01 to LF-10 with exact Bahasa and English strings from brand book section 10, conditions per product and promo type, and placeholders filled only from brief, tenant pack or pack parameters; LF-01 MUST use "berizin dan diawasi oleh Otoritas Jasa Keuangan" and the tenant pack MUST supply the legal entity name.
- **FR-056**: The must-refuse golden cases (fake halal mark or halal wording without a certificate, cure or medical claims for food and cosmetics, guaranteed returns or risk-free claims for bank products) MUST be covered by deterministic BLOCKER rules.
- **FR-057**: Lexicon terms flagged for the input gate MUST be synchronized to the Content Safety blocklists `jr-id-terms` or `jr-brand-banned` on publish, so the G1 gate and the rules engine share one source; only unconditional must-refuse terms may be flagged, and drift MUST be detectable.
- **FR-058**: The system MUST publish the Slop Detector definition as pack `global/slop-detector` through the same versioned store and register a pack-backed provider for 007's Slop definition, keeping the file-backed default as startup fallback only when the pack store is unreachable.

**Halal lifecycle**

- **FR-059**: Halal checks MUST use the 004 per-product halal status evaluated on the date of each check; `expiring` MUST allow the mark with an INFO reminder, `expired` and `none` MUST block the mark and halal wording.
- **FR-060**: `HAL-05` MUST apply to products in categories where halal certification is mandatory (configured list: processed food, beverages, catering, cosmetics), effective 2026-10-18 as MAJOR with a 60-day INFO notice window before, not applicable when the brand's halal answer is "tidak perlu" (INFO note instead).
- **FR-061**: The halal mark MUST only be produced as a Composer directive from the official mark file; image model instructions MUST forbid any halal logo (`HAL-03`), and the Studio MUST show the halal toggle only for products with a `valid` or `expiring` certificate.

**Views, access and tenancy**

- **FR-062**: The console MUST offer a read-only "Aturan & Kepatuhan" view for all enterprise roles listing the resolved packs per tenant and brand (id, layer, active version, published date, effective dates, verified, rule count, lagging references), rule details and pack version history, and a preview of applicable packs for a product type and channel selection.
- **FR-063**: The seller PWA MUST offer a read-only "Aturan yang dicek" list for the owner with plain Bahasa rule titles grouped by topic (klaim, halal, izin edar, marketplace, data pribadi, AI) and the advice label.
- **FR-064**: Tenant identity MUST come only from the session; tenant and brand packs, confirmations and resolved snapshots of other tenants MUST be indistinguishable from nonexistent; global, tier and category packs are readable by every tenant whose selection includes them.
- **FR-065**: A cross-tenant negative test suite MUST prove tenant A cannot read tenant B's tenant or brand packs, resolved snapshots, confirmations or countersigns, and cannot confirm or countersign findings of tenant B's runs.
- **FR-066**: Demo sessions MUST be able to run pre-checks, view rules and confirm MAJOR findings as part of starting a run; standalone confirmations, countersigns and any pack publish MUST be refused for demo sessions.

**Observability and audit**

- **FR-067**: Every pre-check, copy check, text check and resolve MUST emit spans with `jagarupa.*` attributes (tenant, tier, run, pack fingerprint, counts per severity, evaluator kind, LLM usage, latency) without user text, and LLM usage MUST be recorded in the usage ledger.
- **FR-068**: The run audit record MUST include the resolved pack ids and versions, all findings with rule ids, required disclaimers with their template versions and all confirmations with countersign status.
- **FR-069**: A `rules.resolved` run event MUST announce the pack ids, versions and verified counts used by the run (references only, no text).

### Key Entities

- **Rules Pack Version**: pack id, version, layer, namespace, title, description, verified, checked date, effective dates, supersedes, sources, lexicons, disclaimer templates, confirmation reasons, parameters, rules, fingerprint, publish metadata; immutable.
- **Rule**: id, titles, sources, severity, check type, evaluator and parameters, user explanations, fix hint, fix route and target, message key, verified, effective dates, notice window, activation conditions, confirmation reasons.
- **Lexicon**: id, language, terms, normalization profile, exceptions, context conditions, blocklist sync flag.
- **Disclaimer Template**: id (LF-xx or pack id), exact Bahasa and English strings with typed placeholders, conditions, placement, OCR normalization profile.
- **Pack Selection Mapping**: configuration mapping tier, category, sector and channels to pack ids.
- **Resolved Rule Set (Snapshot)**: evaluation date, tenant and brand, pack list with versions, layers and fingerprints, effective rules with source pack, warnings, overall fingerprint; one per run and per pre-check.
- **Finding**: as FR-032.
- **Required Disclaimer**: rule id, disclaimer id, language, filled exact text, placement, channels, template version.
- **Composition Directive**: type (halal mark, registration text, AI label, specimen mark, forbidden logo), product, source data reference, rule id.
- **Rule Result**: rule id, status (`pass`, `fail`, `not_applicable`, `not_evaluated`, `delegated`), owner when delegated, findings.
- **Confirmation**: id, run, stage, rule id, pack version, severity, finding fingerprint, reason, person, role, time, status (`final`, `pending_countersign`, `countersigned`), countersigner and time.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of must-refuse golden cases (fake halal mark or wording, cure claims, guaranteed returns) are refused before any credit is reserved, with the correct rule id.
- **SC-002**: On a benign fixture set of at least 40 UMKM claims and 20 bank copy lines, no BLOCKER finding is raised (0 false BLOCKERs) and at most 5% raise MAJOR.
- **SC-003**: Sellers see pre-check findings within 1 second of pausing typing for 95% of checks.
- **SC-004**: 100% of composed bank assets that pass the final gate carry LF-01 with "berizin dan diawasi oleh Otoritas Jasa Keuangan" exactly, and 0 carry "terdaftar dan diawasi" or an English-only message.
- **SC-005**: 100% of pre-check results, copy checks, Guardian verdicts and audit records list the pack ids and versions used, and 100% of verdicts of a run cite the same versions.
- **SC-006**: A wording change reaches new pre-checks within 5 minutes of publishing, with 0 application code changes.
- **SC-007**: 0 BLOCKER findings can be confirmed by any role; 100% of MAJOR confirmations have a reason, person, role and time, and 100% of enterprise confirmations by non-Compliance staff show `pending_countersign`.
- **SC-008**: 0 assets carry a halal mark for a product without a valid certificate on the check date.
- **SC-009**: 100% of findings from `verified: false` rules display the advice label.
- **SC-010**: In a hallway test, at least 4 of 5 sellers correctly say what to change after reading a finding, without help.
- **SC-011**: Cross-tenant tests show 0 successful reads or confirmations across tenants.
- **SC-012**: After this feature, 0 enterprise hard gates report `not_evaluated` because of a missing rules evaluator in the golden-set runs.

## Assumptions

- All rule wording is engineering research, not legal advice; every rule ships `verified: false` until Compliance, a halal auditor or a food regulatory consultant confirms it (doc 04 U1 to U7, doc 07 flags, synthesis R and open question 12).
- The bank demo tenant's legal entity name is the fictional "PT Bank Nusantara Prima Tbk"; LF-01's LPS clause is brand practice pending Compliance confirmation (brand book section 10).
- The LPS guarantee rate value in the pack is maintained by the operator from the LPS website; the demo uses the value at 2026-09-30.
- Product claim approvals (nutrition claims, origin or craft claims) are not captured as structured profile fields in 004; they are handled as MAJOR findings confirmed with a reason, which is recorded for audit.
- Regulated number formats and halal status come from 004 (`regulated.yaml`); no lookup against BPJPH, SIHALAL, BPOM or SPP-IRT registries.
- Enterprise sector (`bank`) is a tenant setting seeded for `t-bank-nusantara-prima`; other enterprise sectors are out of scope.
- The official BPJPH halal mark file is supplied by the operator as a platform asset; the vision judge compares against it.
- Brief field `productType` gains the value `deposito` (additive) so LF-03 applies to time deposits as well as savings.
- Pre-check and rule views are read-like operations allowed for demo sessions (006 allowlist); confirmations are carried inside run start.
- The Copywriter (006) already keeps disclaimers in a separate field; the Composer (009) renders required disclaimers and directives; the approval UI and audit export (010) read confirmations through the operations defined here.

## Out of Scope

- Channel pack sizes, ratios, safe zones and CH-xxx check implementations (009); here CH ids are only referenced and mapped.
- Approval workflow UI, approval states and audit export (010); this feature stores confirmations and countersigns and exposes them.
- Rubric and pack editor, tenant and brand pack authoring UI (012); tenant and brand packs are authored as files by operators here.
- Verification of certificates or registration numbers against government registries.
- Category-specific rules for supplements, baby food, alcohol, tobacco, medical devices; sharia (DSN-MUI) product wording; testimonials and paid endorsements (blocked by `REG-TST-01` in MVP).
- Video and voice-over disclaimer timing; print billboard AI label policy changes after the AI Perpres.
- Legal clearance of any asset: the system provides advice and pre-checks, never legal approval.
