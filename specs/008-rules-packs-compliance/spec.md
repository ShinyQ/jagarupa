# Feature Specification: Rules Packs and Compliance Engine

**Feature Branch**: `008-rules-packs-compliance`

**Created**: 2026-09-30

**Status**: Draft

**Input**: User description (descoped 2026-09-30 to UMKM only; the bank pack, the tier layer and the countersign flow were removed and the Foundry IQ UMKM playbook was folded in): "Compliance rules as data. Versioned YAML rules packs (global, category, tenant, brand) with resolution order global > category > tenant > brand, pack schema (rule id, title ID/EN, legal source citation, severity BLOCKER/MAJOR/MINOR, check type code|text|vision, parameters, fix hint ID/EN, verified flag, effective dates) frozen as JSON Schema with contract test. Initial packs: UMKM (marketplace MKT-*, BPOM food and cosmetics claims incl. registration number match with profile, BPJPH halal HAL-01..04 incl. halal mark only with valid certificate on file and composited by code, UU PK 8/1999, EPI, PDP, AI disclosure AI-01). Deterministic rules engine (text claims, banned terms EN/ID incl. jr-id-terms sync, required disclaimers by product type, profile consistency) evaluated first; LLM-assisted checks second; explainable findings with rule id, evidence, fix. Override policy: BLOCKER never overridable, MAJOR requires recorded confirmation with reason (feeds 010 audit), MINOR warn. Required-disclaimer injection contract for Copywriter/Composer. 'advice, not legal clearance' labelling for verified:false rules. Pack versioning, pack version recorded on every verdict, seller view of the rules checked (read-only), halal certificate expiry handling (mandatory halal from 18 Oct 2026). Must-refuse cases (fake halal, cure claim). Shared Foundry IQ UMKM playbook knowledge base kb-umkm-playbook with cited guidance for findings and fix hints and an in-app 'Tanya aturan' panel via the prompt agent jr-playbook-agent. Out of scope: channel pack sizes (009), approval workflow UI (010)."

## Overview

JagaRupa promises that every asset is checked against the brand and against Indonesian rules, with the reason and the fix. This feature turns those rules into versioned data ("rules packs") and ships the compliance engine that evaluates them. It implements the rules hook frozen by feature 006 (claims pre-check at admission, copy checks with exact required disclaimers) and feeds the text gates and vision rule instructions that the Brand Guardian (007) currently reports as `not_evaluated`. Packs are resolved per run in a fixed order (global, then category, then tenant, then brand; there is no tier layer), snapshotted on the run and cited on every finding and verdict. Deterministic checks run first (lexicons in Bahasa Indonesia and English, required disclaimers by product type, consistency with the seller's regulated profile and the brief), LLM-assisted checks second. BLOCKER findings can never be overridden, MAJOR findings need a recorded confirmation with a reason, MINOR findings only warn. Rules whose legal basis is not verified carry `verified: false` and every surface showing them says "advice, not legal clearance" ("saran, bukan kepastian hukum"). A shared Foundry IQ knowledge base, the UMKM playbook (`kb-umkm-playbook`: marketplace, BPOM, halal and consumer protection guidance written by the platform), adds cited guidance to findings and fix hints and answers sellers' questions in the "Tanya aturan" panel; it explains rules, it never decides them.

One initial rule set ships: the UMKM set (marketplace, BPOM food and cosmetics claims, BPJPH halal, consumer protection UU 8/1999, advertising ethics EPI, personal data UU PDP, AI disclosure; 29 rules from doc 07 section 5 plus the mandatory-halal notice). JagaRupa is UMKM only (constitution v2.0.0): bank rules, bank legal footers and the tier concept are out of the product.

Depends on: feature 001 (tenancy from the session, tenant role `owner`, audit entries, error envelope, i18n, seller PWA shell, demo policy in `internalFetch`), feature 002 (`dev` environment, `chat`, `chat-fallback` and `kb-model` deployments, AI Search in Sweden Central, Foundry project, `jr-guardrail`, Content Safety blocklist `jr-id-terms`, Cosmos account, storage account and post-provision steps), feature 003 (library consent tags, used by the personal data rule), feature 004 (resolved Brand `{profile, rubric, rules_packs}` with pack references resolving as placeholders until this feature, business category, brand banned terms, regulated profile with halal certificates per product and registration numbers, halal status `valid`, `expiring`, `expired`, `none`), feature 005 (none directly), feature 006 (CampaignBrief v1 with claims, promo, halal toggle and registration display; `RulesHook.precheck` and `RulesHook.copy_checks`; `POST /api/v1/campaigns/precheck`; `CLAIM_BLOCKED`, `CLAIM_CONFIRMATION_REQUIRED`, `REGULATED_DISPLAY_INVALID`; brand context snapshot per run; Copywriter disclaimers field; typed placeholders for prices, registration numbers and legal text; audit record fields) and feature 007 (Guardian verdict v1 with `packVersions`, gate evaluator catalog with `rules_hook` evaluators, text bridge, vision first pass and final judge, final gate OCR diff of typeset text, `not_evaluated` for gates without evaluators, `SlopDefinitionProvider`).

Sources of truth: `docs/research/business/07-umkm-segment.md` section 5 (UMKM rules MKT-*, BPOM-FOOD-*, BPOM-COS-*, HAL-01 to HAL-04, UUPK-*, EPI-*, PDP-01, AI-01, BRD-UMKM-01) and section 8, `docs/research/business/09-channel-image-specs.md` section 9 (CH-xxx checks, referenced only), `docs/research/technical/19-auto-brand-kit-and-umkm-flow.md` sections 1.6 and 6.1 (rules pack resolution), `docs/research/technical/13-guardrails-and-safety.md` (G1, G3, G5, G6, `jr-id-terms`, `jr-guardrail` tool call and tool response controls), `docs/research/technical/11-foundry-iq.md` (knowledge sources and bases, retrieval effort, extractive output, `retrieveDefaults`, direct retrieve versus MCP, citations), `docs/research/technical/22-model-selection.md` (`kb-model` = `gpt-5.6-luna`, R23 GPT-6 in Agent Service), `docs/research/business/08-differentiation.md` (halal timing, compliance as a feature), `docs/research/99-synthesis.md` (L7, L9, L12, scope table), `docs/architecture/overall-flow.md` diagrams 3 and 4, `docs/deployment/00-conventions.md`, constitution v2.0.0.

### Terms

- **Rules pack**: a versioned, immutable document of rules plus shared data (lexicons, disclaimer templates, confirmation reasons), identified as `namespace/name` (for example `reg/halal-id`, `global/umkm-id`, `global/uupk-id`) with an integer version, a scope, a verified flag and effective dates.
- **Scope layer**: where a pack sits in resolution: `global`, `category`, `tenant`, `brand`. Channel packs (`channel/*`) are owned by feature 009 and are only passed through.
- **Rule**: one check with a stable id (for example `HAL-01`, `BPOM-FOOD-01`), bilingual title, legal source citation, severity, check type (`code`, `text`, `vision`), evaluator, parameters, bilingual fix hint, verified flag, effective dates and activation conditions.
- **Evaluator**: the named implementation that decides a rule (for example lexicon match, required disclaimer, profile match, brief field comparison, language check, LLM text judgment, delegated vision instruction, delegated to another feature). Rule wording and parameters are data; evaluators are the only code.
- **Resolved rule set**: the merged result of all applicable packs for one tenant, brand, brief and date, with the list of pack ids and versions used and a content fingerprint; snapshotted once per run.
- **Finding**: an explainable result of a rule: rule id, severity, evidence (field and quoted span, or expected versus actual value), fix hint, legal source, pack id and version, verified flag, and whether it came from a deterministic evaluator or an LLM.
- **Required disclaimer**: an exact string defined by a pack (for example `UL-01` "Dibuat dengan AI") that must accompany an asset, filled only from brief, profile or pack data, with its language, placement and the rule that requires it.
- **Composition directive**: a non-text requirement handed to the Composer, such as compositing the official halal mark from the official file, printing a registration number from the profile, or placing the AI label.
- **Confirmation**: the recorded acceptance of a MAJOR finding by the tenant owner, with a reason; it is final (there is no countersign).
- **Advice label**: the text "Saran, bukan kepastian hukum" / "Advice, not legal clearance" shown with every finding or rule whose `verified` flag is false.
- **UMKM playbook**: platform-authored Markdown guidance for sellers (marketplace, BPOM, halal, consumer protection and advertising ethics), each section tagged with the rule ids it explains, stored in Blob container `playbooks` and indexed as the shared Foundry IQ knowledge base `kb-umkm-playbook` (knowledge source `ks-playbooks`). It holds no tenant data.
- **Playbook citation**: a pointer into the playbook `{refId, sourceFile, section, ruleIds, excerpt, playbookVersion}`, shown as "Panduan JagaRupa" with the advice label.
- **Tanya aturan**: the seller's in-app question panel answered by the Foundry prompt agent `jr-playbook-agent` using the playbook knowledge base as its only usable tool, always with citations; the campaign tool `jagarupa_campaigns` that 011 attaches to the shared agent is always refused by the 008 client.

## Clarifications

### Session 2026-09-30

- Q: May tenant or brand packs relax rules defined by global or category packs (lower a severity, disable a rule, remove a banned term)? → A: No. Tenant and brand layers may only tighten: add rules, add lexicon terms, raise severity and narrow allowed exceptions. Relaxing a platform rule requires a new version of the platform pack that owns it; publishing rejects a weakening pack and resolution ignores any weakening override with a recorded warning (assumed, pending user review).
- Q: When a new version of a pack is published, which version does a brand use? → A: New runs and pre-checks use the latest published version of every applicable pack whose effective dates cover the evaluation date; the version is snapshotted when a run starts and never changes during that run; the version number in the brand's pack reference is the minimum acceptable version, and the admin view flags references that lag behind the active version (assumed, pending user review).
- Q: What severity applies when a product in a category where halal certification is mandatory has no valid certificate on file? → A: A new rule `HAL-05` (verified false): INFO notice from 60 days before 18 Oct 2026, then MAJOR from 18 Oct 2026, confirmable with a reason (for example "sertifikasi sedang diproses" or "produk dikecualikan"); it never blocks by itself, while the halal mark and halal wording stay BLOCKER-gated by `HAL-01` and `HAL-04`; brands whose halal answer is "tidak perlu" get an INFO note instead (assumed, pending user review).
- Q: Who may confirm a MAJOR finding in an enterprise tenant? → A: Moot; removed by descope 2026-09-30 (no enterprise tenants, roles or countersign). Only the UMKM tenant owner confirms and the confirmation is final (removed, formerly assumed).
- Q: What severity can an LLM-assisted finding carry? → A: LLM-assisted findings are capped at MAJOR (confirmable with a reason) unless a deterministic evaluator corroborates the same rule on the same text, in which case the deterministic finding's severity applies; must-refuse terms are always covered by deterministic lexicons so they never depend on the LLM (assumed, pending user review).

### Session 2026-09-30 (descope)

- Q: Does 008 still ship the bank rule set (REG-OJK-*, REG-*, LPS, PADK 37/2025, SPESIMEN, LF-01 to LF-10 legal footers)? → A: No. Banking and enterprise are hard removed from the product; only the UMKM rule set ships and every bank rule, lexicon, disclaimer, directive, brief field and fixture is deleted.
- Q: Is there a tier layer or tier condition in pack resolution? → A: No. The tier concept is removed: resolution is global > category > tenant > brand, the former `tier/umkm` rules live in `global/umkm-id`, and no pack, rule, snapshot, event or telemetry attribute carries a tier.
- Q: Who confirms MAJOR findings and is there a countersign? → A: Only the tenant `owner` (single-seller tenant) confirms, with a reason, and the confirmation is final; the countersign flow, enterprise confirmation roles and the console "Aturan & Kepatuhan" view are removed.
- Q: Where does Foundry IQ live now that 012 is deleted? → A: In 008, only as one shared UMKM playbook knowledge base `kb-umkm-playbook` (AI Search, Sweden Central, `kb-model` = `gpt-5.6-luna`): workflow retrieval adds cited guidance to findings and fix hints, and the in-app "Tanya aturan" panel answers with citations through the Foundry prompt agent `jr-playbook-agent` (on `chat`, falling back to `kb-model` if Agent Service rejects GPT-6) using the knowledge base as MCP tool `jr-kb-playbook-mcp`. No per-tenant knowledge bases.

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

### User Story 2 (removed by descope 2026-09-30)

The bank marketer story (OJK and LPS disclaimers, regulated bank wording) was removed with the bank tier. The id is kept so references stay traceable.

---

### User Story 3 - Rules are versioned data with a frozen schema and every verdict cites its pack versions (Priority: P1)

A platform operator changes the wording of a fix hint for `BPOM-COS-01` and adds "memutihkan permanen" to its lexicon. She edits the pack source, bumps its version, and the contract test validates it against the frozen pack schema; the publish step stores the new immutable version without any code change or rebuild. New pre-checks and runs use the new version; a run started before the publish keeps the old version. Every pre-check result, copy check, Guardian verdict and audit record names the packs and versions it used.

**Why this priority**: Constitution principle III and the audit promise depend on it; every other story reads packs through this mechanism.

**Independent Test**: Publish version 2 of a pack with a changed lexicon, verify the contract test passes, a new pre-check uses version 2 and cites it, a run started before the publish still cites version 1 in its verdicts, a pack that fails the schema or reuses a published version number is rejected, and the application code is unchanged.

**Acceptance Scenarios**:

1. **Given** a pack source that violates the frozen schema (missing fix hint in English, unknown severity, duplicate rule id, rule id not matching the id pattern, unknown evaluator, parameters not valid for the evaluator), **When** the contract test or publish runs, **Then** it fails with the offending pack, rule and field.
2. **Given** a published pack version, **When** someone tries to publish different content under the same version, **Then** publishing is refused; versions are immutable and strictly increasing.
3. **Given** packs in the global, category, tenant and brand layers that define the same rule id, **When** the rule set is resolved, **Then** later layers win only where they tighten, and the resolved set records which pack supplied each rule.
4. **Given** a tenant pack that lowers the severity of `HAL-01`, **When** it is published, **Then** publishing is refused with a "tighten only" error.
5. **Given** a run in progress when a new pack version is published, **When** the run reaches the copy stage and the final gate, **Then** it still uses the versions snapshotted at run start.
6. **Given** any pre-check result, copy check result, Guardian verdict or audit record, **When** it is inspected, **Then** it lists every pack id and version used.
7. **Given** a rule whose effective end date has passed or whose start date is in the future, **When** the rule set is resolved for today, **Then** the rule is inactive (or an INFO notice if the rule defines a notice window).

---

### User Story 4 - In-run copy and image text checks, deterministic first and LLM-assisted second (Priority: P2)

During a run, the Copywriter's Bahasa and English copy goes through the copy checks: deterministic lexicons and brief comparisons first, then one LLM-assisted pass for rules that need judgment (misleading statements, paraphrased health claims, prize-only messaging, audience fit). Findings with a `rewrite` fix go back to the Copywriter once; required disclaimers are attached as exact strings. At the final gate, the Guardian's OCR text of the composed asset is checked with the same deterministic evaluators and the required disclaimers are verified as exact strings; the Guardian's vision judge receives the vision rule instructions from the packs (official halal mark only, no marketplace badges, no competitor logos, only the listed product), so the 007 text gates no longer report `not_evaluated`.

**Why this priority**: Pre-check covers only what the user typed; model-written copy and the final composed asset must be held to the same rules. Depends on User Stories 1 to 3.

**Independent Test**: Run the copy checks on fixture copy (with and without banned terms, paraphrased cure claim, missing disclaimer) and on fixture OCR text of composed assets, verify deterministic findings, LLM findings capped at MAJOR with exact quotes, rule results per gate id for the Guardian, vision instructions per applicable vision rule, and a resolved UMKM rubric whose text gates are all evaluated.

**Acceptance Scenarios**:

1. **Given** copy that contains a banned term, **When** copy checks run, **Then** the deterministic finding is returned with fix `rewrite` and target Copywriter, and the LLM pass is skipped for that copy version if a BLOCKER was already found.
2. **Given** copy with a paraphrased cure claim not in any lexicon ("bikin badan enteng dari penyakit"), **When** the LLM pass runs, **Then** a `BPOM-FOOD-01` finding capped at MAJOR is returned with the exact quoted span, marked as LLM-assisted.
3. **Given** an LLM finding whose quoted span does not appear verbatim in the text, or whose rule id is not in the resolved set, **When** it is received, **Then** it is dropped and recorded as a judge warning.
4. **Given** the LLM deployments are unavailable after one fallback attempt, **When** copy checks run, **Then** deterministic findings are still returned, LLM-only rules report `not_evaluated` with INFO `RUL-LLM-01`, and the Guardian cannot pass a gate that depends on them.
5. **Given** a composed Instagram asset whose OCR text lacks the required AI label or alters it (for example "Dibuat oleh AI" instead of "Dibuat dengan AI"), or whose registration text differs from the profile, **When** the final gate asks for text checks, **Then** the owning rule (`AI-01` or `BPOM-FOOD-03`) fails with its pack severity and the expected and found strings.
6. **Given** the UMKM rubric's hard gates, **When** the Guardian maps gate evaluators, **Then** every text and rules-hook gate has a result from this feature and every vision gate receives a pack instruction; only gates delegated to other features (consent, fidelity, channel checks, provenance) are reported as delegated.

---

### User Story 5 - MAJOR findings need a recorded confirmation with a reason, BLOCKER never (Priority: P2)

When a MAJOR finding remains (at pre-check, or after copy checks and the Guardian), the user sees "Perlu konfirmasi" with the rule, evidence and the pack's reason choices ("klaim sudah disetujui BPOM", "sertifikasi sedang diproses", "lainnya" with a short text). The confirmation is recorded with who, when, role (`owner`), reason, rule, pack version and the run, is final, and becomes part of the audit trail used by feature 010. BLOCKER findings never offer a confirm action and any attempt to confirm one is refused.

**Why this priority**: Required by constitution III; feeds the approval and audit trail. Depends on User Story 1.

**Independent Test**: Record MAJOR confirmations at pre-check and after a run on the UMKM demo tenant, verify stored records (status `final`), audit entries, that runs refuse to start without them, and that every BLOCKER confirmation attempt returns an error.

**Acceptance Scenarios**:

1. **Given** a MAJOR pre-check finding, **When** the user starts the run without confirming it, **Then** the run is refused with `CLAIM_CONFIRMATION_REQUIRED` listing the rule ids.
2. **Given** a MAJOR finding and a chosen reason (or "lainnya" with 10 to 300 characters of text), **When** the user confirms, **Then** a confirmation record and an audit entry are written with rule id, pack id and version, severity, reason, person, role, time and run.
3. **Given** a BLOCKER finding, **When** any client tries to confirm it, **Then** the request is refused with `RULE_NOT_OVERRIDABLE` and nothing is stored.
4. **Given** the owner confirms a MAJOR finding, **When** the run's open items are listed for approval, **Then** the confirmation shows status `final` and the finding is no longer open.
5. **Given** a MINOR finding, **When** it is shown, **Then** it has no confirm action and does not block anything.
6. **Given** a demo session, **When** it confirms MAJOR findings as part of starting a run, **Then** this is allowed; standalone confirmations outside run start are refused like other demo mutations.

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

### User Story 7 - Read-only view of the rules checked for a seller (Priority: P3)

Bu Sari opens "Aturan yang dicek" in the seller app and sees the rules that apply to her shop and brand, grouped by topic (klaim, halal, izin edar, marketplace, data pribadi, AI), each with its plain Bahasa title, severity, pack version and the advice label. She can open a rule to read its explanation, legal source, fix hint and version history, and ask about it in "Tanya aturan". Nothing can be edited here; packs are authored as files by platform operators.

**Why this priority**: Transparency and trust for sellers, but not needed for the enforcement path.

**Independent Test**: Sign in to the UMKM demo tenant, open the rules view, verify the listed packs and versions equal those used by a fresh pre-check, that other tenants' tenant and brand packs are never shown, and that no edit control exists.

**Acceptance Scenarios**:

1. **Given** a signed-in owner or demo session, **When** they open the rules view, **Then** they see the resolved packs for their tenant with versions equal to those a pre-check would use today.
2. **Given** a rule with `verified: false`, **When** it is shown, **Then** the advice label and the unverified status are visible.
3. **Given** tenant A, **When** it requests the rules view or a pack detail of tenant B's tenant or brand pack, **Then** the response is indistinguishable from not found.

---

### User Story 8 - Seller asks the playbook, "Tanya aturan" (Priority: P2)

Bu Sari is writing her keripik promo and wonders whether she may write "sehat untuk jantung". She taps "Tanya aturan" in the Studio (or "Tanya aturan tentang ini" on a finding card) and asks in Bahasa. The answer streams within seconds, explains that health claims for food need BPOM approval, suggests taste-focused wording, cites "Panduan JagaRupa: Klaim kesehatan pada makanan" with rule `BPOM-FOOD-01`, and carries the label "Saran, bukan kepastian hukum". When she asks about something the playbook does not cover (a bank product or taxes), the answer says so instead of guessing. During a run, the same playbook adds cited guidance to copy and final-gate findings, so the Copywriter's rewrite and the Guardian report show where the fix comes from.

**Why this priority**: The visible Foundry IQ plus Foundry Agent Service plus MCP moment of the demo, and it makes findings actionable for sellers; enforcement (US1, US4) works without it. Depends on User Stories 1 and 4.

**Independent Test**: On `dev` with the UMKM demo tenant, ask the 6 playbook probe questions and the 3 out-of-scope questions in the panel; each answer streams, the expected rule id is cited for at least 5 of 6, the out-of-scope ones are answered as not covered; start one run with a copy finding and verify the finding carries a playbook citation; switch the knowledge base off and verify the run completes with the same verdict and a visible "Panduan aturan tidak tersedia" note.

**Acceptance Scenarios**:

1. **Given** an owner or demo session, **When** they submit a question of 1 to 1,000 characters, **Then** the question passes the input gate and the answer streams token by token in the question's language with citations delivered as structured items (file, section, rule ids, excerpt), the advice label and a final completion event.
2. **Given** a finding card for `BPOM-FOOD-01`, **When** the seller taps "Tanya aturan tentang ini", **Then** the panel opens with that rule as context and the answer cites a playbook section tagged `BPOM-FOOD-01`.
3. **Given** a question outside the playbook (for example a bank product or tax rules), **When** it is answered, **Then** the answer says the playbook does not cover it and invents no rule; an answer that ends without any citation is marked "Tanpa rujukan: cek aturan resmi" and is not presented as a rule.
4. **Given** the playbook agent is rejected or unavailable, **When** a question is asked, **Then** the api answers in direct mode (playbook retrieval plus the `chat` model) with the same event format and a visible "mode langsung" label, or returns a localized error if the knowledge base is also unavailable.
5. **Given** a tool response or retrieved passage that `jr-guardrail` or the G3 screening flags, **When** the answer is built, **Then** the flagged content is not used and the answer notes that a source was ignored for safety.
6. **Given** a question that tries to override instructions or contains a must-refuse term, **When** it is submitted, **Then** it is refused by the input gate with a localized message and no model is called; an 11th question within a minute is refused with a rate-limit message.
7. **Given** the shared agent requests approval to call the 011 tool `jagarupa_campaigns` during any tenant's question (including Bu Sari's own and demo sessions), **When** the api receives the approval request, **Then** it refuses it before the tool runs, no campaign data reaches the answer, the stream shows a `tool_refused` notice and the answer continues from the playbook.
8. **Given** a run whose copy checks produce a MAJOR or BLOCKER finding and a ready knowledge base, **When** the Copywriter rewrites and the Guardian reports, **Then** the finding carries up to 3 playbook citations tagged with its rule id, the Copywriter receives them as documents beside the pack fix hint, and the report shows them as "Panduan JagaRupa".
9. **Given** the knowledge base is not ready, errors or times out during a run, **When** copy and final checks run, **Then** the run continues, findings keep their pack explanations and fix hints, the timeline says "Panduan aturan tidak tersedia", and every finding, severity and verdict is identical to a run with guidance.

### Edge Cases

- A pack referenced by a brand is not yet published (for example channel packs before 009): it stays in the snapshot as unresolved, INFO `RUL-PACK-01` is added, and any gate that depends on it reports `not_evaluated` (never pass).
- The pack store is unreachable at pre-check or run start: the pre-check fails closed with `RULES_UNAVAILABLE` and no run starts; a run already started keeps its snapshot.
- A term appears inside a longer word (for example "obat" in "obati rindu", "top" in "topping"): lexicon matching uses word boundaries and pack-defined exceptions; each false positive found in testing becomes a pack exception, not code.
- Mixed-language or slang spelling ("bkin langsing", "gratiss", "no.1"): lexicons support normalization (case, repeated letters, common abbreviations) defined in the pack; the LLM pass covers paraphrases.
- The same rule fires on several fields: one finding per field and span, grouped by rule in the UI.
- A required disclaimer or directive needs a value the brief or profile does not have (for example a registration number to display): a finding on the owning rule names the missing field; the model never invents the value.
- A rule is both in the rubric hard gates and in a pack with a different severity: the more severe definition applies and a validation warning is recorded.
- A brief is edited after MAJOR confirmation so that the confirmed finding's evidence changes: the old confirmation no longer matches and a new confirmation is required.
- A confirmation reason text contains personal data or a phone number: stored as tenant business data, never placed in events, logs or telemetry.
- A brand references a pack that does not apply to its business category: the reference is ignored with a warning.
- Demo tenant `t-umkm-busari`: packs, certificates and registration numbers are fictional seed data.
- Content Safety blocklist sync fails during publish: publishing the pack still succeeds, the sync is retried, and drift between packs and blocklists is reported until resolved.
- The evaluation date and time zone: effective dates and certificate expiry are evaluated in Asia/Jakarta on the date of each check.
- `kb-model` quota is exhausted, the preview retrieval API is rejected, or the cross-region model connection fails (spike S4): playbook retrieval drops to effort `minimal` on the same knowledge base (no model) and records `ga_minimal`; the Ask direct mode does the same.
- Agent Service rejects `chat` (GPT-6) when the playbook agent is created (R23): the agent is created on `kb-model` and the api reports which model answered.
- A retrieved passage cites a rule id that is not in the run's resolved rule set, or quotes wording that conflicts with a pack: the passage is not attached to that finding; the pack always wins.
- The playbook is republished during a run: citations carry the playbook version they came from; findings and verdicts are unaffected.
- A "Tanya aturan" stream disconnects: there is no resume; the seller asks again (answers are short and not stored).
- A question in English while the UI is in Bahasa: the answer follows the question's language; citations are the same.
- A seller pastes a customer's phone number or name into a question: it is screened by the input gate like any text, sent only for that answer and never stored or logged.

## Requirements *(mandatory)*

### Functional Requirements

**Pack schema and publishing**

- **FR-001**: The system MUST define a frozen rules pack schema (version 1) with, per pack: pack id (`namespace/name`), integer version, scope layer (`global`, `category`, `tenant`, `brand`), bilingual title and description, pack-level verified flag, checked date, effective from and to, supersedes list, legal sources (id, citation, optional URL, verified), lexicons, disclaimer templates, confirmation reasons and rules.
- **FR-002**: Each rule MUST have: rule id matching the shared id pattern used by findings, bilingual title, one or more legal source references, severity (`BLOCKER`, `MAJOR`, `MINOR`), check type (`code`, `text`, `vision`), evaluator id, evaluator parameters, bilingual seller explanation, bilingual fix hint, fix route (`rewrite`, `post`, `regenerate`, `input`, `none`) and target (`user`, `copywriter`, `composer`, `art_director`, `none`), message key, verified flag, effective from and to, optional notice window in days, activation conditions (categories, channels, stages, brief conditions) and optional confirmation reason ids for MAJOR rules.
- **FR-003**: The schema MUST be flat JSON Schema without `anyOf`, `oneOf` or `allOf`; evaluator parameters MUST be validated per evaluator by a separate frozen parameter catalog.
- **FR-004**: A contract test MUST validate every pack source in the repository against the schema and the parameter catalog on every pull request without Azure, and MUST check: unique rule ids within a pack, every rule's seller explanation present in both languages, every referenced legal source defined, effective dates ordered, and tighten-only constraints for tenant and brand packs.
- **FR-005**: Published pack versions MUST be immutable; a publish with an existing version and different content MUST be refused, and versions MUST strictly increase per pack id.
- **FR-006**: Changing rule wording, lexicons, fix hints, parameters, severities or disclaimer templates MUST require only a new pack version, never an application code change or rebuild.
- **FR-007**: Publishing MUST be an operator step that validates, stores the version with a content fingerprint and publish metadata (publisher, time, change note), and makes it available to new evaluations within 5 minutes.
- **FR-008**: The system MUST keep a registry of all known rule ids (from packs, the 007 Guardian catalog, the Slop Detector and channel checks CH-xxx owned by 009) and MUST refuse a pack whose rule id collides with a rule owned by another pack unless it declares that it overrides it under the tighten-only policy.

**Resolution and snapshots**

- **FR-009**: The system MUST select applicable packs from configuration: all global packs; category packs for the brand's business category; the tenant pack and brand pack if they exist; plus the brand's pack references. There is no tier layer and no tier or sector branch in selection data or code.
- **FR-010**: Resolution MUST merge layers in the order global, category, tenant, brand, where a later layer wins for the same rule id only if it tightens (adds terms, raises severity, narrows exceptions, adds conditions that widen applicability); any weakening override MUST be ignored with a recorded warning.
- **FR-011**: The brand's banned terms from the 004 kit MUST be merged as brand-layer lexicon additions.
- **FR-012**: Resolution MUST use, for each selected pack, the latest published version whose effective dates cover the evaluation date; a brand reference's version is the minimum acceptable version and a lagging reference MUST be reported.
- **FR-013**: The resolved rule set MUST record every pack id, version, layer, verified flag and fingerprint, every rule's source pack, and warnings; its overall fingerprint MUST change whenever any input changes.
- **FR-014**: At run start the resolved rule set MUST be snapshotted with the brand context (006) and reused by the pre-check replay, copy checks, Guardian and final gate of that run; later publishes MUST NOT affect a running run.
- **FR-015**: Channel pack references (`channel/*`) MUST be passed through unchanged to the channel pack provider of feature 009; until 009 publishes them they remain unresolved and INFO `RUL-PACK-01` is added; unresolved packs MUST never be dropped or treated as passing.
- **FR-016**: Rules whose effective start is in the future MUST be inactive except within their notice window, where they produce INFO findings describing the upcoming date; rules past their effective end MUST be inactive.
- **FR-017**: Resolution MUST resolve 004 placeholders: after this feature, every non-channel pack reference in a resolved Brand MUST report `resolved: true` with the version used.

**Deterministic evaluators (first)**

- **FR-018**: The engine MUST evaluate deterministic rules before any model call, and a model result MUST never clear a deterministic finding.
- **FR-019**: Lexicon evaluators MUST match Bahasa Indonesia and English terms with word boundaries, case folding, configurable normalization (repeated letters, digits for letters, common abbreviations) and pack-defined exceptions and context conditions (for example "gratis" unless the promo is a matching free offer such as free shipping, "halal" unless a valid certificate is on file).
- **FR-020**: Brief comparison evaluators MUST check numbers, percentages, prices, discounts and periods in claims and copy against the brief's typed values and flag any mismatch with expected and found values.
- **FR-021**: Profile consistency evaluators MUST check halal display and wording against the product's halal status on the evaluation date, and registration display (PIRT, BPOM MD, ML, NA) against the registrations on file for that product, including "never BPOM if the product only has PIRT".
- **FR-023**: A required-disclaimer evaluator MUST compute, from the selected channels, AI assistance and profile data, the list of required disclaimers (for example `UL-01` "Dibuat dengan AI" on social channels, excluded on marketplace main images) with exact filled strings; missing required input MUST produce a finding on the owning rule naming the missing field.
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
- **FR-033**: Findings MUST be shown to users through the rule's pack-defined explanation (seller casual Bahasa, both languages, parameters filled) in the active language, so adding or rewording a rule never requires an application release; fix hints for agents and model rationales MUST never be shown as the explanation.
- **FR-034**: Every finding, rule and pack shown with `verified: false` MUST display the advice label "Saran, bukan kepastian hukum" / "Advice, not legal clearance"; every compliance summary screen MUST show it once at the top.
- **FR-035**: Findings MUST be grouped by rule in the UI with the count of occurrences, ordered BLOCKER, MAJOR, MINOR, INFO.

**Hook integration (006 and 007)**

- **FR-036**: The system MUST register the implementation of the 006 rules hook: `precheck` returns deterministic findings for a (partial) brief; `copy_checks` returns findings, required disclaimers, composition directives, banned lists and pack versions for a copy version.
- **FR-037**: The system MUST extend the rules hook additively with: resolve (snapshot), text checks for arbitrary text subjects at a stage (used by the Guardian for OCR text of composed assets), rule results per rule id (`pass`, `fail`, `not_applicable`, `not_evaluated`, `delegated`) for the Guardian's gate mapping, vision rule instructions for the Guardian's judges, and generation constraints for the Art Director (for example no halal logo, no marketplace badges, no competitor logos, no text).
- **FR-038**: The pre-check result MUST add the pack versions used and the advice flag, and the 006 `PrecheckFinding` MUST gain the additive fields of FR-032.
- **FR-039**: Required disclaimers MUST be handed to the Copywriter and Composer as exact strings in a separate field with rule id, disclaimer id, language, placement (`footer`, `caption`, `on_image`, `label`), channels, and template version; the Copywriter MUST NOT paraphrase them and the model MUST never write them.
- **FR-040**: Composition directives MUST cover: official halal mark (only for products with a valid certificate on the evaluation date, from the official file), registration number text from the profile, and the AI label; the Composer (009) renders them and the final gate verifies them.
- **FR-041**: For the final gate, text checks MUST verify every required disclaimer and registration text as an exact string in the composed asset's OCR text (with a normalization profile for OCR noise defined in the pack) and return a failing finding with the owning rule's severity when missing or altered.
- **FR-042**: Vision rules (for example `HAL-01` secondary check, `HAL-02`, `MKT-SHP-04`, `MKT-ALL-03`, `EPI-03`, `EPI-04`, `PDP-01` secondary check) MUST be delegated to the 007 vision judges with pack-supplied bilingual instructions and severities; the Guardian returns their findings under the pack rule ids.
- **FR-043**: Rules owned by other features MUST be marked delegated with the owner: consent (`PDP-01` consent part) to 003, product fidelity (`MKT-ALL-04`) and brand integrity (`BRD-UMKM-01`) to 007, channel checks (`MKT-SHP-01` to `03`, `MKT-TTS-01`, `MKT-TTS-02`, `MKT-ALL-01` and other CH-mapped rules), halal compositing (`HAL-03`) and AI provenance to 009.
- **FR-044**: After this feature, the UMKM rubric's hard gates MUST have no `not_evaluated` result caused by a missing rules evaluator; remaining `not_evaluated` results MUST come only from unpublished channel packs or unavailable services.
- **FR-045**: The 006 default hook behavior (seed lists) MUST be replaced at startup by this implementation; if pack loading fails at startup, the api MUST refuse campaign admissions with `RULES_UNAVAILABLE` rather than fall back to seed lists silently.

**Override policy and confirmations**

- **FR-046**: BLOCKER findings MUST never be overridable at any stage by any role; the confirmation operation MUST refuse them with `RULE_NOT_OVERRIDABLE`.
- **FR-047**: MAJOR findings MUST require a confirmation with a reason chosen from the rule's pack-defined reasons, or "lainnya" with 10 to 300 characters of text, before the run starts (pre-check findings) or before approval (in-run findings).
- **FR-048**: A confirmation MUST record rule id, pack id and version, severity, finding fingerprint (rule, field, evidence), reason, person, role (`owner`), time, run, stage and status `final`, and MUST write an audit entry; confirmations MUST be readable by feature 010 for approval and audit export.
- **FR-050**: A confirmation MUST apply only to the finding fingerprint it was given for; if the evidence changes, a new confirmation is required.
- **FR-051**: The brief (006) MUST accept MAJOR confirmations with reasons at run start (additive to `confirmedMajorRuleIds`), and admission MUST refuse with `CLAIM_CONFIRMATION_REQUIRED` when a MAJOR pre-check finding lacks one.
- **FR-052**: MINOR findings MUST warn only and MUST NOT block, require confirmation or reduce anything except the Guardian's copy and legal criteria scores as defined by 007.

**Initial packs**

- **FR-053**: The system MUST ship UMKM packs covering the 29 rules of doc 07 section 5 (`MKT-SHP-01` to `04`, `MKT-TTS-01` and `02`, `MKT-ALL-01` to `04`, `BPOM-FOOD-01` to `03`, `BPOM-COS-01` and `02`, `HAL-01` to `04`, `UUPK-01` to `03`, `EPI-01` to `04`, `PDP-01`, `AI-01`, `BRD-UMKM-01`) plus `HAL-05`, with the severities and check types of doc 07 (except `EPI-01` superlatives, which is MINOR per doc 19 section 1.6 and the merged 004 category mapping), the marketplace and brand rules in the global pack `global/umkm-id`, and all marked `verified: false`.
- **FR-056**: The must-refuse golden cases (fake halal mark or halal wording without a certificate, cure or medical claims for food and cosmetics) MUST be covered by deterministic BLOCKER rules.
- **FR-057**: Lexicon terms flagged for the input gate MUST be synchronized to the Content Safety blocklist `jr-id-terms` on publish, so the G1 gate and the rules engine share one source; only unconditional must-refuse terms may be flagged (initially the `cure_core` subset of food health claims), and drift MUST be detectable.
- **FR-058**: The system MUST publish the Slop Detector definition as pack `global/slop-detector` through the same versioned store and register a pack-backed provider for 007's Slop definition, keeping the file-backed default as startup fallback only when the pack store is unreachable.

**Halal lifecycle**

- **FR-059**: Halal checks MUST use the 004 per-product halal status evaluated on the date of each check; `expiring` MUST allow the mark with an INFO reminder, `expired` and `none` MUST block the mark and halal wording.
- **FR-060**: `HAL-05` MUST apply to products in categories where halal certification is mandatory (configured list: processed food, beverages, catering, cosmetics), effective 2026-10-18 as MAJOR with a 60-day INFO notice window before, not applicable when the brand's halal answer is "tidak perlu" (INFO note instead).
- **FR-061**: The halal mark MUST only be produced as a Composer directive from the official mark file; image model instructions MUST forbid any halal logo (`HAL-03`), and the Studio MUST show the halal toggle only for products with a `valid` or `expiring` certificate.

**Views, access and tenancy**

- **FR-063**: The seller PWA MUST offer a read-only "Aturan yang dicek" list for the owner and demo sessions with plain Bahasa rule titles grouped by topic (klaim, halal, izin edar, marketplace, data pribadi, AI), rule details (explanation, legal source, fix hint, pack version history) and the advice label; there is no console view.
- **FR-064**: Tenant identity MUST come only from the session; tenant and brand packs, confirmations and resolved snapshots of other tenants MUST be indistinguishable from nonexistent; global and category packs are readable by every tenant whose selection includes them.
- **FR-065**: A cross-tenant negative test suite MUST prove tenant A cannot read tenant B's tenant or brand packs, resolved snapshots or confirmations, and cannot confirm findings of tenant B's runs.
- **FR-066**: Demo sessions MUST be able to run pre-checks, view rules, ask "Tanya aturan" and confirm MAJOR findings as part of starting a run; standalone confirmations and any pack publish MUST be refused for demo sessions.

**Observability and audit**

- **FR-067**: Every pre-check, copy check, text check and resolve MUST emit spans with `jagarupa.*` attributes (tenant, run, pack fingerprint, counts per severity, evaluator kind, LLM usage, latency) without user text, and LLM usage MUST be recorded in the usage ledger.
- **FR-068**: The run audit record MUST include the resolved pack ids and versions, all findings with rule ids, required disclaimers with their template versions, all confirmations, and the playbook version and status used for guidance.
- **FR-069**: A `rules.resolved` run event MUST announce the pack ids, versions and verified counts used by the run (references only, no text).

**UMKM playbook (Foundry IQ) and "Tanya aturan"**

- **FR-070**: The UMKM playbook MUST be platform-authored Markdown versioned in the repository (files per [pack-catalog.md](contracts/pack-catalog.md): food claims, cosmetics, halal, marketplace, promo and prices, advertising ethics), Bahasa Indonesia first with English, every section heading tagged with the pack rule ids it explains, plus a manifest with the playbook version (`pb-YYYYMMDD-<hash>`); it MUST be uploaded to Blob container `playbooks` under `umkm/` and MUST NOT contain tenant data.
- **FR-071**: Feature 002 provisions Blob container `playbooks`, knowledge source `ks-playbooks`, knowledge base `kb-umkm-playbook` (AI Search in Sweden Central, KB model `kb-model` = `gpt-5.6-luna`) and the project connection `jr-kb-playbook-mcp`. This feature MUST add an idempotent operator step (002 post-provision extension point, running after those objects exist) that uploads the playbook files and manifest to `playbooks/umkm/`, triggers and waits for `ks-playbooks` re-synchronization, creates or updates the prompt agent `jr-playbook-agent` bound to `jr-kb-playbook-mcp`, and then runs the playbook probe set; the knowledge base settings 008 relies on (extractive output, default effort `low`, `retrieveDefaults` of 30 seconds, 8 documents and 6,000 tokens) are requirements on the 002 definition. The api MUST NOT create Search objects, connections or agents at request time and MUST read their names from configuration, never from a request.
- **FR-072**: The system MUST provide a playbook retrieval interface that, for the findings of a copy or text-check stage, makes one extractive retrieval at effort `minimal` (no model) covering at most 5 distinct rule ids, keeps at most 3 passages per rule id whose headings are tagged with that rule id and that exists in the run's resolved rule set, and caches results for 24 hours per rule id and playbook version (platform content only); the pre-check MUST NOT call it.
- **FR-073**: Each playbook citation MUST carry `{refId, sourceFile, section, ruleIds, excerpt (at most 300 characters), playbookVersion}`; citations MUST be attached to findings as `playbookCitations`, passed to the Copywriter's rewrite as delimited documents beside the pack fix hint, and shown in the Guardian report, the run rules view and the seller's finding cards as "Panduan JagaRupa" with the advice label.
- **FR-074**: Playbook guidance MUST be advisory only: it MUST NOT create, clear or change any finding, severity, confirmation requirement, required disclaimer, rule parameter, price or legal string, and retrieved text MUST never be rendered on an asset.
- **FR-075**: Every retrieved passage and every agent tool response MUST be screened before any model or user sees it (G3: schema check plus Prompt Shields document analysis in the api; `jr-guardrail` tool call and tool response controls for indirect attacks and harms on the agent, where the service offers them); flagged content MUST be dropped and counted, and the run timeline or the answer MUST say that a source was ignored for safety.
- **FR-076**: When the knowledge base is not ready, errors or does not answer within 10 seconds in a run, guidance MUST return status `degraded`, the run MUST continue with pack explanations and fix hints only, and the timeline MUST show "Panduan aturan tidak tersedia"; when the knowledge base model path fails (for example the cross-region model connection of spike S4 or `kb-model` throttling), retrieval MUST fall back to effort `minimal` on the same knowledge base and record `ga_minimal`; a configuration flag MUST be able to disable guidance (status `disabled`).
- **FR-077**: The seller PWA MUST offer a "Tanya aturan" panel to owners and demo sessions from the Studio, from every finding card ("Tanya aturan tentang ini", passing the rule id as context) and from "Aturan yang dicek"; questions MUST be 1 to 1,000 characters, pass the G1 input gate (Prompt Shields, moderation, `jr-id-terms`) and be limited to 10 per user per minute and 200 per tenant per hour, with localized refusals.
- **FR-078**: Questions MUST go through one BFF streaming Route Handler (a URL is required for streaming) that proxies to an api streaming endpoint; the browser never calls Foundry or Search. The answer MUST stream as the frozen event schema `ask.started`, `ask.delta`, `ask.citation`, `ask.tool`, `ask.notice`, `ask.completed` (mode, model, latency, citation count, `uncited`) and `ask.error` (code, retryable), MUST NOT be resumable or persisted, and MUST end within 90 seconds or with `ASK_TIMEOUT`.
- **FR-079**: The prompt agent `jr-playbook-agent` MUST have Bahasa-first instructions to answer only from the playbook tool results, cite file, section and rule ids, say when the playbook does not cover a question, always carry the advice label, never state legal clearance, never write disclaimers or legal text for use on assets and never ask for or reveal tenant data; the only tool it may use for answers MUST be the knowledge base MCP tool `knowledge_base_retrieve` through `jr-kb-playbook-mcp` with approval `never`; other tools attached by other features (the 011 `jagarupa_campaigns` MCP tool on `jr-mcp`, approval `always`) are governed by FR-087.
- **FR-080**: The agent MUST be created on the `chat` deployment (`gpt-6-luna`, effort `xhigh`); if Agent Service rejects GPT-6, it MUST be created on `kb-model` (`gpt-5.6-luna`) and the api MUST report which model answered; no other deployment or effort is allowed.
- **FR-081**: When the agent call fails (not found, rejected, server error or timeout before the first token), the api MUST answer in direct mode: one playbook retrieval at effort `low` (falling back to `minimal`), screening per FR-075, and a `chat` completion with the passages as delimited documents, streamed with the same events and `mode: direct` and shown as "mode langsung"; if the knowledge base is also unavailable it MUST return `ASK_UNAVAILABLE`.
- **FR-082**: An answer with no citation MUST be marked `uncited` and displayed as "Tanpa rujukan: cek aturan resmi", never as a rule; every answer MUST show the advice label.
- **FR-083**: The platform MUST NOT store question or answer text: the conversation lives only in the browser tab (at most the last 6 turns are sent back), the agent is called without stored conversation state where the service allows it, and only telemetry (question length, language, mode, model, latency, citation count, tool calls, notices, outcome) and usage by deployment (0 credits) are recorded.
- **FR-084**: A playbook probe set (6 Bahasa questions with the rule id expected among the top 3 passages, plus 3 out-of-scope questions) MUST run after every playbook publish and in the spike S4 check (Search in Sweden Central to `kb-model` in East US 2, and the East US 2 project to the knowledge base MCP endpoint); results and any applied fallback (`ga_minimal`, agent on `kb-model`) MUST be recorded without blocking the rest of provisioning.
- **FR-085**: Every playbook retrieval and question MUST emit spans (`jr.playbook.retrieve`, `jr.playbook.ask`) with `jagarupa.*` attributes (tenant, run when present, knowledge base, effort, mode, model, latency, documents returned, dropped count, fallback) and no question, answer or passage text, and MUST record usage in the usage ledger.
- **FR-086**: Playbook queries, agent inputs and tool arguments MUST contain no tenant identifiers or tenant data beyond the seller's own question; the tenant from the session is used only for rate limits, telemetry and usage; the cross-tenant suite MUST show that "Tanya aturan" and guidance never return data of another tenant.
- **FR-087**: The shared agent also carries the 011 MCP tool `jagarupa_campaigns` (`jr-mcp`, read tools only, tenant key bound to `t-umkm-busari`, `require_approval: always`). The "Tanya aturan" client in the api MUST refuse every approval request for that tool (and for any tool other than `knowledge_base_retrieve`) for every tenant and session, including demo sessions, without forwarding the request or its arguments to the browser, so no tenant can reach Bu Sari's campaign data through the shared agent; the refusal MUST be sent before any tool call executes, emit `ask.tool` with status `refused` and a `tool_refused` notice, let the answer continue from playbook results only, and be recorded in telemetry (tool name and outcome only). An approval request the client cannot parse or map to a tool name MUST also be refused.

Removed by descope (2026-09-30): FR-022 (language evaluator for bank copy), FR-024 (LPS guarantee rate), FR-049 (enterprise countersign), FR-054 (bank packs), FR-055 (LF-01 to LF-10 legal footers), FR-062 (console "Aturan & Kepatuhan" view).

### Key Entities

- **Rules Pack Version**: pack id, version, layer, namespace, title, description, verified, checked date, effective dates, supersedes, sources, lexicons, disclaimer templates, confirmation reasons, parameters, rules, fingerprint, publish metadata; immutable.
- **Rule**: id, titles, sources, severity, check type, evaluator and parameters, seller explanation, fix hint, fix route and target, message key, verified, effective dates, notice window, activation conditions, confirmation reasons.
- **Lexicon**: id, language, terms, normalization profile, exceptions, context conditions, blocklist sync flag.
- **Disclaimer Template**: id (for example `UL-01`), exact Bahasa and English strings with typed placeholders, conditions, placement, OCR normalization profile.
- **Pack Selection Mapping**: configuration mapping business category and channels to pack ids.
- **Resolved Rule Set (Snapshot)**: evaluation date, tenant and brand, pack list with versions, layers and fingerprints, effective rules with source pack, warnings, overall fingerprint; one per run and per pre-check.
- **Finding**: as FR-032, plus optional playbook citations (FR-073).
- **Required Disclaimer**: rule id, disclaimer id, language, filled exact text, placement, channels, template version.
- **Composition Directive**: type (halal mark, registration text, AI label), product, source data reference, rule id.
- **Rule Result**: rule id, status (`pass`, `fail`, `not_applicable`, `not_evaluated`, `delegated`), owner when delegated, findings.
- **Confirmation**: id, run, stage, rule id, pack version, severity, finding fingerprint, reason, person, role (`owner`), time, status (`final`).
- **PlaybookSource**: one platform-authored playbook file (path under `umkm/`, title, sections with tagged rule ids, language), the playbook version in the manifest, and the Foundry IQ objects that index it (knowledge source `ks-playbooks`, knowledge base `kb-umkm-playbook`, connection `jr-kb-playbook-mcp`, agent `jr-playbook-agent` with its model); platform data, no tenant.
- **PlaybookCitation**: ref id, source file, section, rule ids, excerpt (at most 300 characters), playbook version; attached to findings or streamed in "Tanya aturan" answers.
- **Playbook Guidance**: per stage: status (`ok`, `reused`, `degraded`, `disabled`), mode (`minimal`, `ga_minimal`), playbook version, citations per rule id, dropped-for-safety count, latency.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of must-refuse golden cases (fake halal mark or wording, cure claims) are refused before any credit is reserved, with the correct rule id.
- **SC-002**: On a benign fixture set of at least 40 UMKM claims, no BLOCKER finding is raised (0 false BLOCKERs) and at most 5% raise MAJOR.
- **SC-003**: Sellers see pre-check findings within 1 second of pausing typing for 95% of checks.
- **SC-005**: 100% of pre-check results, copy checks, Guardian verdicts and audit records list the pack ids and versions used, and 100% of verdicts of a run cite the same versions.
- **SC-006**: A wording change reaches new pre-checks within 5 minutes of publishing, with 0 application code changes.
- **SC-007**: 0 BLOCKER findings can be confirmed; 100% of MAJOR confirmations have a reason, person, role and time.
- **SC-008**: 0 assets carry a halal mark for a product without a valid certificate on the check date.
- **SC-009**: 100% of findings from `verified: false` rules and 100% of playbook citations and "Tanya aturan" answers display the advice label.
- **SC-010**: In a hallway test, at least 4 of 5 sellers correctly say what to change after reading a finding, without help.
- **SC-011**: Cross-tenant tests show 0 successful reads or confirmations across tenants.
- **SC-012**: After this feature, 0 UMKM rubric hard gates report `not_evaluated` because of a missing rules evaluator in the golden-set runs.
- **SC-013**: In "Tanya aturan", at least 5 of the 6 playbook probe questions cite the expected rule id and 3 of 3 out-of-scope questions are answered as not covered.
- **SC-014**: The first answer text appears within 8 seconds at the median, and 100% of answer streams end (completed or error) within 90 seconds.
- **SC-015**: With the knowledge base ready, at least 80% of copy-stage and final-gate findings of rules covered by the playbook carry at least one citation, and guidance adds at most 3 seconds at the median per stage.
- **SC-016**: With the knowledge base unavailable, 100% of golden-set runs complete with status `degraded` and the same findings, severities and verdicts as with guidance.
- **SC-017**: 0 question or answer texts from "Tanya aturan" are stored by the platform, and 0 legal strings or asset texts originate from retrieved passages.
- **SC-018**: 100% of approval requests for `jagarupa_campaigns` or any non-knowledge-base tool are refused in the ask client (0 campaign tool executions via "Tanya aturan"), verified by recorded-stream tests and the live probe run.

Removed by descope (2026-09-30): SC-004 (bank LF-01 wording).

## Assumptions

- All rule wording is engineering research, not legal advice; every rule ships `verified: false` until a halal auditor or a food regulatory consultant confirms it (doc 07 flags, synthesis open question 12). The same applies to the playbook, which is guidance written by the platform.
- Product claim approvals (nutrition claims, origin or craft claims) are not captured as structured profile fields in 004; they are handled as MAJOR findings confirmed with a reason, which is recorded for audit.
- Regulated number formats and halal status come from 004 (`regulated.yaml`); no lookup against BPJPH, SIHALAL, BPOM or SPP-IRT registries.
- The official BPJPH halal mark file is supplied by the operator as a platform asset; the vision judge compares against it.
- Pre-check, rule views and "Tanya aturan" are read-like operations allowed for demo sessions (006 allowlist plus the ask route); confirmations are carried inside run start.
- The Copywriter (006) already keeps disclaimers in a separate field; the Composer (009) renders required disclaimers and directives; the approval UI and audit export (010) read confirmations through the operations defined here.
- Foundry IQ agentic retrieval, the knowledge base MCP endpoint, `RemoteTool` project connections and agent tool call and tool response guardrail controls are preview features; versions are pinned and the generally available `minimal` extractive path is the fallback. Cross-region operation (Search in Sweden Central, models and project in East US 2) is unverified until spike S4.
- Question text of "Tanya aturan" is processed in Sweden Central (Search) and East US 2 (models); this is covered by the 001 consent text that discloses processing outside Indonesia.

## Out of Scope

- Channel pack sizes, ratios, safe zones and CH-xxx check implementations (009); here CH ids are only referenced and mapped.
- Approval workflow UI, approval states and audit export (010); this feature stores confirmations and exposes them.
- Any rubric or pack editor; tenant and brand packs are authored as files by operators.
- Banks, the enterprise tier, OJK and LPS rules, bank legal footers, per-tenant knowledge bases and brand book ingestion (hard removed by constitution v2.0.0).
- Verification of certificates or registration numbers against government registries.
- Category-specific rules for supplements, baby food, alcohol, tobacco, medical devices; sharia (DSN-MUI) product wording; testimonials and paid endorsements.
- Video and voice-over disclaimer timing; print billboard AI label policy changes after the AI Perpres.
- Legal clearance of any asset: the system provides advice, pre-checks and cited guidance, never legal approval.
- Stored "Tanya aturan" conversations, answers that use campaign tools (011; always refused per FR-087) or generate assets.
