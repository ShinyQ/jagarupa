# Feature Specification: Enterprise Brand Book, Foundry IQ and Rubric Editor

**Feature Branch**: `012-enterprise-brand-book`

**Created**: 2026-09-30

**Status**: Draft

**Input**: User description: "Enterprise brand book, Foundry IQ and rubric editor. Brand book PDF upload per enterprise tenant to Blob `brandbooks` (container per enterprise tenant), plus brand-rules.md with rule ids; Foundry IQ knowledge source ks-brandbooks and one knowledge base per enterprise tenant (kb-brand for Nusantara Prima) plus shared UMKM playbook KB; agentic retrieval with extractive answers, retrieval effort low by default and minimal for refine lookups, kb-model gpt-5.6-luna; workflow calls retrieve directly and caches a BrandContext per run with citations; 'Ask the brand book' Foundry prompt agent jr-brand-agent (on chat, fall back to kb-model if Agent Service rejects GPT-6) with the KB as MCP tool (jr-kb-brand-mcp) and jr-guardrail tool-response controls, exposed in the console as a chat panel with cited answers (BFF streaming route); curated rubric YAML in brand book section 12 shape (8 weighted criteria, 22 hard gates, pass 80, loop cap 3, JUDGE_ESCALATION_MODE always) resolved into the shared Brand object; brand book manager + rubric editor UI for Admin (edit weights, gates, banned terms, enabled packs with validation, versioning, diff, rollback, audit); sub-brands; co-brand rules with merchant brand. Indexing status and re-index flow. Demo seed: Nusantara Prima brand book rendered PDF. Cross-tenant tests (KB per tenant). Out of scope: UMKM kit (004)."

## Overview

Banks do not start from a few phone photos: they already own a brand book and a compliance culture. This feature gives the enterprise tier its brand source: the tenant's brand book PDF plus a small machine-readable `brand-rules.md` become a **Foundry IQ knowledge base** that the campaign engine and people can ask, and a **curated rubric** in the brand book section 12 shape becomes the enterprise side of the shared Brand object `{profile, rubric, rules_packs}` that every later step already consumes (synthesis L4, C9, C13, scope rows "Ask the brand book" Must, "Brand book manager / rubric editor" Should, "Multi-brand, sub-brands" Must, "Co-brand composer" Should).

Four things ship together:

- **Brand book manager** (console, Admin): upload the brand book PDF, `brand-rules.md` with stable rule ids, approved logo files and the curated rubric; watch validation, indexing and a quality probe; activate a version; re-index; see which version every run used.
- **Brand knowledge for runs**: the enterprise implementation of the 006 Brand Knowledge hook calls the tenant's knowledge base directly (extractive, effort `low`), builds a `BrandContext` with citations once per run, caches it, and serves targeted `minimal` lookups on refine loops. The shared UMKM playbook knowledge base (platform content: marketplace, claims, halal and BPOM guidance) is served to UMKM runs through the same hook.
- **"Tanya brand book" (Ask the brand book)**: a console chat panel backed by the Foundry prompt agent `jr-brand-agent`, which uses the tenant's knowledge base as an MCP tool (`jr-kb-brand-mcp`) and the read-only campaign tools of 011 (`jr-mcp`), protected by `jr-guardrail` tool call and tool response controls, answering with citations to brand book pages and rule ids.
- **Rubric editor** (console, Admin with Compliance co-approval for loosening): edit criterion weights, brand gates, banned terms and enabled rules packs with validation against locked tier and regulatory floors, versioning, diff, rollback and audit; manage sub-brands (for example "Prima Muda") and co-brand rules for campaigns featuring a partner merchant.

Depends on: feature 001 (tenancy from the session, `TenantContext`, enterprise roles `marketing`, `designer`, `compliance`, `admin`, run lifecycle with `202 {runId}` and resumable SSE, audit writer, usage ledger, i18n, console shell, demo policy in `internalFetch`, blob path helper with enterprise container `ent-<tenantId>` and per-blob read links), 002 (`srch-jr-dev-*` in Sweden Central with semantic ranker, `kb-model` and `embed` deployments, `ks-brandbooks`, `kb-brand` and `jr-kb-brand-mcp` created by post-provision with a generally available no-model fallback, the post-provision extension point, Search identity and project identity roles, `proj-jr-dev`, `jr-guardrail`), 004 (Brand, Brand Kit Version and Draft documents in `brands`, `rubric.v1`, `resolved-brand.v1`, `BrandService.resolve`, versioning with history and rollback), 006 (Brand Knowledge hook `BrandKnowledgeHook.resolve(ctx, sku_cluster_id) -> BrandContext` with citations, run pinning, G3 tool output middleware, enterprise brief, Art Director refine inputs), 007 (Guardian consumes rubric pass marks, weights, criteria and gates; gate evaluator catalog; `JUDGE_ESCALATION_MODE` defaults `enterprise=always`; calibrated thresholds are platform-owned), 008 (rules packs, layers and resolution, tighten-only tenant and brand packs, disclaimer catalog LF-01 to LF-10 with exact strings, the read-only "Aturan & Kepatuhan" view that this feature makes editable for pack selection), 009 (partner brand assets with usage permission and the co-brand layout that reads co-brand rules), 010 (approval and audit chain), 011 (`jr-mcp` connection bound to the Nusantara Prima tenant key and the read-only tool attachment on `jr-brand-agent`).

Sources of truth: `docs/research/technical/11-foundry-iq.md` (knowledge sources and bases, retrieval effort, extractive output, `retrieveDefaults`, direct retrieve versus MCP, citations, `brand-rules.md`, query patterns, risks), `docs/research/assets/brand-book-spec.md` (Nusantara Prima: palette, logo rules, typography, tone, channel specs, LF-01 to LF-10, section 12 YAML rubric, Tabungan Prima Muda, "Prima Muda" may use "kamu"), `22-model-selection.md` (`kb-model` = `gpt-5.6-luna`, `jr-brand-agent` on `chat` with fallback to `kb-model`, R23), `21-region-placement.md` (Search and Foundry IQ in Sweden Central, flows F6 and F7, what leaves Indonesia), `13-guardrails-and-safety.md` (agent guardrails with tool call and tool response controls, G3 screening, indirect prompt injection), `business/03-personas-and-jtbd.md` (Rina, Dimas, Sari), `business/04-regulatory-and-brand-rules.md`, `18-risks-and-spikes.md` (S4: correct rule in top 3 for 6 of 6 queries, `minimal` under 3 s), `docs/research/99-synthesis.md` (L3, L4, C9, C13, C20, R23, scope table, demo storyline 2:40 to 3:50), `docs/architecture/overall-flow.md` (brand book ingestion and Ask the brand book diagrams), `docs/deployment/00-conventions.md`, constitution v1.0.0.

### Terms

- **Brand book version**: one uploaded set of brand source files for one enterprise brand (brand book PDF, `brand-rules.md`, optional approved logo files) with a version number and a lifecycle (`uploaded`, `validating`, `rejected`, `ready_to_activate`, `activating`, `active`, `superseded`, `failed`).
- **brand-rules.md**: a short Markdown file that restates machine-checkable brand rules as numbered items with stable ids (brand rules `BRD-<AREA>-NN`, plus references to pack rule ids such as `REG-OJK-01` or `LF-01` where the brand book restates them), bilingual (Bahasa Indonesia and English), so citations map to rules.
- **Knowledge source** and **knowledge base (KB)**: Foundry IQ objects on the Search service. Each enterprise tenant has exactly one knowledge source over its own brand book folder and one KB; Nusantara Prima uses the conventional names `ks-brandbooks` and `kb-brand`. The **UMKM playbook KB** (`kb-umkm-playbook` over `ks-umkm-playbook`) holds platform-authored guidance only, never tenant data.
- **Knowledge registry**: the per-tenant record naming the tenant's knowledge source, KB, KB MCP connection and brand agent, and their provisioning state. The app never derives these names from a request.
- **BrandContext**: the per-run brand knowledge built by the Brand Knowledge hook: the resolved Brand (profile, rubric, rules packs) plus cited brand book passages grouped by topic (logo, palette, typography, tone, photography, disclaimers, channel), each with its citation.
- **Citation**: `{refId, sourceFile, page (when known), ruleIds[], excerpt}` pointing into a brand book version; shown as "Brand book hlm. 14" or "brand-rules.md BRD-LOGO-01".
- **Probe set**: up to 10 tenant-defined questions, each with the rule id that must appear in the top 3 results; run after every indexing to produce a KB quality score (Nusantara Prima: the 6 S4 queries).
- **Curated rubric**: the enterprise rubric in `rubric.v1` shape (section 12): 8 weighted criteria, hard gates, pass threshold, minimum criterion ratio, refine settings and banned terms.
- **Locked values**: rubric values the editor cannot change because they come from tier data or regulatory packs: loop cap (enterprise 3), escalation mode (`always`), tier pass floor (80), `evaluation_order`, scoring formula, and every hard gate and banned term contributed by a rules pack.
- **Loosening change**: a rubric or pack edit that could let more candidates pass: lower pass threshold, lower `legal_and_claims` weight, lower minimum criterion ratio, removal of a brand gate, removal of a brand banned term, disabling an optional pack, or relaxing a co-brand rule.
- **Sub-brand**: a brand inside the same enterprise tenant (for example "Prima Muda" for the youth savings line) that inherits the parent brand and overrides an allowlisted set of profile fields while its rubric can only tighten the parent's.
- **Co-brand rules**: brand data that governs a campaign featuring a partner merchant (partner mark scale, placement, joining label, partner palette share, partner claims), consumed by the 009 co-brand layout and the Guardian.
- **Ask session**: one "Tanya brand book" conversation in a browser tab.

## Clarifications

### Session 2026-09-30

- Q: How are the per-tenant Foundry IQ objects (knowledge source, KB, KB MCP connection, brand agent) created for an enterprise tenant? → A: By an idempotent operator provisioning step per enterprise tenant (post-provision extension, rerunnable with a tenant argument) that creates the tenant's brand book folder in `ent-<tenantId>`, grants the Search identity read access to that container only, creates the knowledge source (folder `brandbooks/active/`), the KB, the KB MCP project connection and the tenant's brand agent, and writes the knowledge registry; Nusantara Prima keeps the conventional names `ks-brandbooks`, `kb-brand`, `jr-kb-brand-mcp`, `jr-brand-agent`, other tenants get the same names suffixed with a short tenant slug; the console shows "Basis pengetahuan belum disiapkan" until the registry says `ready`; the api never creates role assignments or Search objects at request time (assumed, pending user review).
- Q: Who may publish rubric and pack changes, and which values are locked? → A: Admins edit drafts and publish tightening changes alone; any loosening change needs a second person with the Compliance role to approve the draft before it publishes (the Admin cannot approve their own draft even if they also hold Compliance); tier values (loop cap 3, escalation `always`, pass floor 80, evaluation order, formula) and every hard gate, banned term and mandatory pack contributed by a rules pack are locked; every step is audited (assumed, pending user review).
- Q: Are "Tanya brand book" conversations stored? → A: No server-side transcript: the conversation lives only in the browser tab (up to the last 6 turns are sent back as context), the agent call is made without stored conversation state where the service allows it, and the platform keeps only telemetry and usage (question length, language, citations count, latency, model, outcome), never the question or answer text (assumed, pending user review).
- Q: How do sub-brands relate to the parent brand? → A: Inheritance with overrides: a sub-brand has its own versioned record holding only overrides of an allowlisted set of profile fields (name, tagline, logo files, accent color from the parent palette, tone `sapaan` and register, photography notes, product lines, extra do and don't) and a rubric overlay that can only tighten the parent (add brand gates and banned terms, raise the pass threshold, shift weight toward `legal_and_claims`); it resolves as parent active version plus overlay into one Brand object, shares the tenant's KB, and is re-resolved automatically when the parent publishes (assumed, pending user review).
- Q: What happens to an enterprise run when the tenant's KB cannot be retrieved (not provisioned, indexing failed, service error)? → A: The run continues with the resolved Brand (profile, curated rubric, rules packs, exact disclaimers from packs), which is where enforcement lives; BrandContext is marked `degraded` with no passages, the timeline and result show "Rujukan brand book tidak tersedia", every final asset of that run is flagged for Compliance review, and the Guardian's scoring is unchanged; the run never silently passes as if citations existed (assumed, pending user review).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Admin uploads and activates the brand book, with indexing status and re-index (Priority: P1)

An Admin of Bank Nusantara Prima opens "Brand Book" in the console, uploads `nusantara-prima-brand-book.pdf` (40 pages) and `brand-rules.md`, and sees each file validated (type, size, pages, text layer, rule id format, duplicate ids, content screening). The upload screen discloses that brand book text is indexed in Sweden Central and processed by models in the United States while files stay in Indonesia Central. She activates the version: a background job places the files into the tenant's indexed folder, starts indexing, shows progress (documents processed, failed items, elapsed time), runs the probe set and reports "Kualitas basis pengetahuan 6/6". Later she clicks "Indeks ulang" after a failed item and watches it recover.

**Why this priority**: Without an indexed brand book there is no Foundry IQ story, no cited brand knowledge in runs and no Ask panel; every other enterprise brand capability depends on it.

**Independent Test**: On `dev` with the bank demo tenant, upload the seeded PDF and `brand-rules.md`, activate, wait for `active`, confirm the probe score and that runs admitted afterwards pin the new version; upload a password-protected PDF and a `brand-rules.md` with a duplicate id and confirm both are rejected with reasons.

**Acceptance Scenarios**:

1. **Given** an Admin of an enterprise tenant whose knowledge registry is `ready`, **When** she uploads a valid PDF and `brand-rules.md`, **Then** a brand book version is created as `ready_to_activate` with a validation report listing page count, text-layer coverage, rule ids found and warnings.
2. **Given** a `ready_to_activate` version, **When** she activates it, **Then** a background run returns `202 {runId}`, progress events show copy, indexing and probe steps, and on success the version becomes `active`, the previous one `superseded`, and the KB quality score is shown with each probe's result.
3. **Given** indexing finishes with failed items or the probe score is below the tenant's minimum (default 5 of 6 for Nusantara Prima), **When** the run ends, **Then** the version is `failed` with the reason, the previous active version stays active and is still what runs use, and the Admin can retry or re-index.
4. **Given** an active version, **When** the Admin clicks "Indeks ulang", **Then** a re-index run starts (at most one at a time per tenant and at most once per 10 minutes), status moves `indexing` to `ready` or `degraded`, and the probe set is re-run.
5. **Given** a Marketing, Designer or Compliance user, **When** they open "Brand Book", **Then** they see the active version, its status, quality score and history but cannot upload, activate or re-index.
6. **Given** a PDF that is encrypted, over 50 MB, over 300 pages, not a PDF by content, or whose extracted text contains a prompt attack, **When** it is uploaded, **Then** it is rejected with a specific reason and nothing reaches the indexed folder.

---

### User Story 2 - Enterprise runs use cited brand knowledge from the tenant's own knowledge base (Priority: P1)

Rina (Marketing) starts a Tabungan Prima Muda Instagram campaign. The Brand Knowledge step asks the tenant's KB once, at effort `low`, for logo placement and clear space, palette, typography, photography do and don't, tone of voice and channel rules for this product, channel and audience, and builds a BrandContext with citations. The Art Director uses it for the shot spec; when the Guardian fails a criterion, the refine loop asks a targeted `minimal` lookup for that criterion only. Exact legal footers still come from the 008 disclaimer catalog, never from retrieved text. The run timeline shows "Brand Knowledge: 7 rujukan dari Brand Book v2" and the result lists the citations; Sari sees which brand book version was used.

**Why this priority**: This is the "Foundry IQ grounds the agents" proof for the enterprise tier and feeds cited rule ids into the Guardian report that Compliance relies on.

**Independent Test**: With the bank demo tenant on `dev`, start one enterprise campaign run and inspect the run: one `low` retrieval at Brand Knowledge, a BrandContext with at least 5 citations including a logo rule and a palette rule, the pinned brand book version, `minimal` lookups only on refine loops, and all citations resolving to the tenant's own files.

**Acceptance Scenarios**:

1. **Given** an enterprise run with an active brand book, **When** Brand Knowledge runs, **Then** exactly one retrieval at effort `low` is made against the tenant's KB with product, channel, occasion and audience from the brief, and the BrandContext stores up to 12 passages with citations and the brand book version.
2. **Given** a second run for the same brand, brand version, brand book version, product line, channel set and occasion within 24 hours, **When** Brand Knowledge runs, **Then** the cached BrandContext is reused and no retrieval is made, and the timeline says the context was reused.
3. **Given** a refine loop where criterion `logo_integrity` failed, **When** the Art Director prepares the next attempt, **Then** one `minimal` retrieval for that criterion is made (at most 3 per loop), its passages are appended with citations, and no `low` retrieval happens after Brand Knowledge.
4. **Given** retrieved passages, **When** they reach any model, **Then** they have been screened by G3 as documents and any attacked passage is dropped with a visible note "1 rujukan diabaikan demi keamanan".
5. **Given** the KB is not provisioned, indexing, failed or returns an error, **When** Brand Knowledge runs, **Then** the run continues with the resolved Brand, BrandContext is `degraded`, the timeline and result say "Rujukan brand book tidak tersedia", and the final assets are flagged for Compliance review.
6. **Given** a retrieved chunk whose source file belongs to a brand book version other than the one pinned by the run, **When** BrandContext is built, **Then** that chunk is discarded.

---

### User Story 3 - "Tanya brand book": cited answers in the console (Priority: P1)

Dimas (Designer) opens the "Tanya brand book" panel beside the Studio and asks "Berapa clear space minimum logo di Instagram story?". The answer streams in Bahasa within seconds, citing "Brand Book hlm. 3" and "BRD-LOGO-02", with a note that it is guidance from the brand book. He follows up "Dan warna apa yang dilarang?" and gets the forbidden color list with citations. When he asks something the brand book does not cover ("Siapa CEO bank ini?"), the panel says it is not in the brand book instead of guessing. In the demo, the presenter asks "Tampilkan kampanye tabungan yang disetujui untuk Lebaran" and the agent uses the 011 campaign tools.

**Why this priority**: "Ask the brand book" is a Must demo moment (synthesis section 8, 2:40 to 3:50) and the visible Foundry Agent Service plus Foundry IQ plus MCP module.

**Independent Test**: On `dev` as the bank demo tenant, ask the 6 S4 questions in the panel; each answer streams, cites at least one brand book page or rule id of the tenant, and the correct rule id appears among the citations for at least 5 of 6; an out-of-scope question returns the "not in the brand book" answer.

**Acceptance Scenarios**:

1. **Given** any enterprise role in a tenant whose brand agent is `ready`, **When** they submit a question of up to 1,000 characters, **Then** the question passes the input gate, and the answer streams token by token with citations delivered as structured items (file, page, rule ids, excerpt) and a final completion event.
2. **Given** an answer that contains no citation, **When** it completes, **Then** the panel marks it "Tanpa rujukan: periksa brand book" and does not present it as a brand rule.
3. **Given** the brand agent is rejected or unavailable, **When** a question is asked, **Then** the api answers in direct mode (the tenant KB retrieval plus the `chat` model) with the same event format and a visible "mode langsung" label, or returns a localized error if the KB is also unavailable.
4. **Given** a question with a prompt attack or blocked term, **When** submitted, **Then** it is refused with a Bahasa message and no agent call is made.
5. **Given** a tool response from the KB or campaign tools that the agent guardrail flags, **When** the agent runs, **Then** the flagged content is not used and the answer notes a source was ignored for safety.
6. **Given** the stream would exceed 90 seconds, **When** the limit is reached, **Then** the stream ends with a timeout event and the partial answer is marked incomplete.
7. **Given** a UMKM tenant session, **When** the panel or its route is requested, **Then** it is not shown and the route refuses.

---

### User Story 4 - Each enterprise tenant's brand knowledge is isolated (Priority: P1)

A second enterprise tenant is provisioned with its own brand book. Nusantara Prima users never see its files, versions, citations, answers or rubric, and its agent never answers with Nusantara Prima's brand book. Tenant identity always comes from the session, never from a request, tool argument or retrieved text.

**Why this priority**: Brand books are confidential; one KB per tenant is the isolation boundary and the constitution requires cross-tenant negative tests for every feature touching tenant data.

**Independent Test**: Run the cross-tenant suite with the two demo tenants plus a test enterprise tenant: every brand book, version, file link, indexing status, re-index, probe, rubric, sub-brand, co-brand and Ask request by tenant A for tenant B objects is indistinguishable from nonexistent; Brand Knowledge and Ask always use the KB and agent named in the caller's own knowledge registry; a registry sweep shows each knowledge source points only at its own tenant's container.

**Acceptance Scenarios**:

1. **Given** tenant A's session, **When** it requests tenant B's brand book version, file link, indexing status, rubric version, draft, diff or sub-brand by id, **Then** the response is the same not-found as for a nonexistent id.
2. **Given** a run of tenant A, **When** Brand Knowledge resolves the KB, **Then** it uses only the KB named in A's knowledge registry, and a request carrying any KB name, tenant id or file path is ignored or refused.
3. **Given** tenant A asks a question, **When** the api calls the agent, **Then** it calls only A's brand agent; the agent's KB tool connection targets A's KB and its campaign tool connection maps to A's tenant key.
4. **Given** the provisioning step for tenant B, **When** it grants Search read access, **Then** the grant is scoped to B's container only and the knowledge source folder is B's brand book folder.

---

### User Story 5 - Admin edits the curated rubric with validation, versioning, diff, rollback and audit (Priority: P2)

The Admin opens "Rubrik Guardian". She sees the 8 criteria with weights (legal 20, logo 15, color 10, typography 10, imagery 15, people 10, copy 10, composition 10), the 22 hard gates grouped by source (locked regulatory gates versus brand gates), banned term groups, enabled rules packs and the locked tier values with the reason they are locked. She raises `logo_integrity` to 20 and lowers `imagery_style` to 10, adds the brand gate "BRD-LOGO-03: no logo on busy photo without Indigo Tarum plate" (vision), adds banned term "bunga super", and enables the optional pack for prize promotions. Validation shows weights sum to 100 and no locked value changed; the diff view shows every change against the active version. Because nothing loosens, she publishes and a new brand version is active for new runs. Later she lowers the pass threshold to 82 from 85: this is a loosening change, so Sari (Compliance) must approve before it publishes. A week later she rolls back to the previous version, creating a new version that copies it.

**Why this priority**: Rules as data is a constitution principle and a bank differentiator, but the demo can run on the seeded rubric; the editor is a Should in the synthesis and in the cut order.

**Independent Test**: As the bank demo Admin on `dev`, make a tightening edit and publish; make a loosening edit and confirm it waits for a Compliance approval by another person; view the diff; roll back; confirm every step appears in the audit chain and that a run started after each publish pins the new version.

**Acceptance Scenarios**:

1. **Given** the Admin edits weights, **When** the weights do not sum to 100, any weight is outside 5 to 40, or `legal_and_claims` is below 20, **Then** the draft shows the specific validation errors and cannot be published.
2. **Given** a draft that tries to remove or edit a locked hard gate, a pack-contributed banned term, a mandatory pack, the loop cap, the escalation mode, the evaluation order or the formula, or to set the pass threshold below 80 or above 95, **When** validated, **Then** it is refused naming the locked value and its source.
3. **Given** a new brand gate, **When** it is added, **Then** it needs an id `BRD-<AREA>-NN` unique in the rubric, method `text` or `vision` (code gates cannot be authored), a check of 3 to 300 characters that passes the input gate, and optionally a `brand-rules.md` rule id that must exist in the active brand book version.
4. **Given** a draft with only tightening changes, **When** the Admin publishes, **Then** a new brand version is created with the diff summary, audited, and used by runs admitted afterwards; runs already running keep their pinned version.
5. **Given** a draft with any loosening change, **When** the Admin submits it, **Then** it becomes `awaiting_approval`, a Compliance user other than the author sees the diff with loosening items highlighted and can approve (publish) or reject with a reason; the author cannot approve their own draft.
6. **Given** two brand versions, **When** any enterprise role opens the diff, **Then** changes are listed per section (weights, pass threshold, gates, banned terms, packs, profile fields, co-brand rules) with before and after values.
7. **Given** a previous version, **When** the Admin rolls back, **Then** a new version copying it is created; if the rollback is loosening relative to the active version it follows the Compliance approval path.
8. **Given** a draft edited in two tabs, **When** the stale tab saves, **Then** the save is refused as a conflict and the newer draft is shown.

---

### User Story 6 - Sub-brands (Priority: P2)

Nusantara Prima runs a youth line "Prima Muda" that may address customers with "kamu" and uses a Hijau Pandan accent. The Admin creates the sub-brand from the parent, overrides name, tagline, `sapaan`, accent color, product lines and adds a banned term; she cannot lower the parent's pass threshold or remove a parent gate. Rina picks "Prima Muda" in the Studio brief; the run resolves the parent brand plus the Prima Muda overlay, retrieves from the same tenant KB with the sub-brand named in the query, and the Guardian report shows both brand versions.

**Why this priority**: Multi-brand is a Must in the synthesis ("sub-brands"), but a single brand already proves the enterprise path.

**Independent Test**: On `dev`, create the "Prima Muda" sub-brand, publish an overlay, start a run for it and confirm the resolved Brand carries the overrides, the parent's locked and brand gates, the tighter values, and pins both versions; confirm that a parent publish re-resolves the sub-brand for later runs.

**Acceptance Scenarios**:

1. **Given** an active parent brand, **When** the Admin creates a sub-brand, **Then** it starts with an empty overlay (inherits everything) and can be selected in briefs only after its first overlay version is published.
2. **Given** an overlay edit to a field outside the allowlist or an accent color not in the parent palette, **When** validated, **Then** it is refused naming the field.
3. **Given** an overlay rubric change, **When** it lowers the pass threshold, removes a parent gate or banned term, or disables a pack enabled by the parent, **Then** it is refused as "sub-brand can only tighten".
4. **Given** the parent publishes a new version, **When** a later sub-brand run resolves, **Then** it uses the new parent version plus the current overlay, and the overlay is re-validated; an overlay that became invalid blocks new sub-brand runs with a clear reason until fixed.
5. **Given** a tenant, **When** sub-brands are created, **Then** at most 10 active sub-brands per parent brand are allowed and sub-brands cannot have sub-brands.

---

### User Story 7 - Co-brand rules for campaigns with a partner merchant (Priority: P3)

For a QRIS promotion featuring a partner merchant, the Admin sets the brand's co-brand rules: the partner mark is at most 60% of the bank logo height, sits on the opposite corner or after the joining label "bersama", the partner's colors may cover at most 15% of the canvas, partner claims are not allowed in the bank headline, and a recorded partner usage permission is mandatory. The 009 co-brand layout reads these values, and the Guardian checks them as part of logo and composition criteria.

**Why this priority**: The 009 co-brand layout already works with its own defaults; these rules only make the values brand data, so they add the least demo value.

**Independent Test**: With a co-brand brief on `dev` for the bank demo tenant, confirm the resolved Brand carries the co-brand rules, the composed layout follows them, and a rules edit that raises the partner mark scale above 80% is refused.

**Acceptance Scenarios**:

1. **Given** co-brand rules, **When** edited, **Then** partner mark scale is limited to 40% to 80% of the primary logo height, partner palette share to 0% to 25%, joining label to an i18n choice, and relaxing any value is a loosening change.
2. **Given** a co-brand run, **When** the brand is resolved, **Then** the Brand object carries the co-brand rules, the 009 layout uses them instead of its defaults, and the Guardian report cites the co-brand rule ids for partner mark findings.
3. **Given** co-brand rules are disabled for the brand, **When** a brief names a partner, **Then** the co-brand layout is refused before any image call with a clear reason.

---

### User Story 8 - Demo seed and shared UMKM playbook (Priority: P2)

The operator runs provisioning: the Nusantara Prima brand book specification is rendered to a PDF with the brand palette and fonts, `brand-rules.md` is generated with rule ids, the section 12 rubric YAML is loaded as the curated rubric, logo files for the fictional Kawung Prima lockups are generated, the "Prima Muda" sub-brand and co-brand rules are seeded, the probe set of 6 S4 questions is stored, and the version is activated through the same flow as User Story 1. Platform operators also publish the UMKM playbook (marketplace, claims, halal and BPOM guidance in Bahasa and English) to the shared playbook KB, which UMKM runs retrieve once per run at `minimal` effort.

**Why this priority**: The demo depends on a seeded, indexed brand book; the playbook adds grounded guidance for UMKM without per-tenant KBs.

**Independent Test**: On a fresh `dev`, run the provisioning step twice (idempotent) and confirm: the bank demo tenant has an active brand book with probe score 6/6, the resolved Brand validates against `resolved-brand.v1` with 8 criteria and 22 hard gates, pass 80 and loop cap 3; a UMKM run shows one playbook retrieval with citations to platform playbook files only.

**Acceptance Scenarios**:

1. **Given** a fresh environment, **When** the seed runs, **Then** the rendered PDF, `brand-rules.md`, logo files and rubric are stored under the bank demo tenant's container and activated, and a second run of the seed changes nothing.
2. **Given** the seeded rubric, **When** resolved, **Then** it equals section 12 of the brand book (weights, 22 hard gates, banned terms, palette, forbidden colors, minimum legal sizes) with `tier: enterprise`, pass 80, `max_loops: 3`, `on_exhaustion: escalate_to_human`.
3. **Given** a UMKM run, **When** Brand Knowledge runs, **Then** one `minimal` playbook retrieval keyed by category and channels is made (or reused from a 24-hour platform cache), its passages are screened and cited as "Panduan JagaRupa", and they never override the seller's kit or 008 rules.
4. **Given** the playbook KB is unavailable, **When** a UMKM run starts, **Then** the run continues without playbook passages and the timeline notes it.

---

### Edge Cases

- Brand book PDF is a scan without a text layer: validation warns (text coverage below 50% of pages) and allows activation only if the Admin confirms; indexing relies on image verbalization, and the probe score decides success.
- `brand-rules.md` references a pack rule id that does not exist in 008: warning, not error; brand rule ids that collide with pack ids are errors.
- Two Admins activate different versions at the same time: only one activation run per tenant; the second is refused with the running activation's id.
- Activation succeeds on indexing but the KB still serves chunks of the superseded version for a while: chunks are filtered by the pinned version's file set (version in file name), so runs never cite superseded files.
- A run was admitted before an activation finished: it keeps its pinned version; if that version's files were already moved, its BrandContext is `degraded` rather than citing the new version.
- The Search service reaches its KB limit (Basic tier): provisioning for a new enterprise tenant fails with a named error and the registry stays `not_provisioned`.
- `kb-model` quota exhausted or the preview API rejected: retrieval drops to `minimal` effort on the same KB (no model needed; a KB created on the generally available API without a model always runs this way); Brand Knowledge records `fallback: ga_minimal`.
- Agent Service rejects `chat` (GPT-6) at agent creation: the agent is created on `kb-model` and the registry records the model; the panel footer shows which model answered.
- Retrieval returns more than 200 chunks or over the token cap: `retrieveDefaults` (30 s, 8 documents, 6,000 tokens) bound every call; overflow is truncated by relevance.
- A banned term the Admin adds appears inside an exact legal footer (for example "aman" inside a security education line): pack exceptions from 008 still apply; brand terms never block LF strings.
- A rubric edit removes a brand gate that open approval requests were judged with: existing verdicts keep their pinned version; nothing is re-judged.
- Demo session: all reads and "Tanya brand book" questions are allowed; uploads, activation, re-index, rubric edits, approvals and rollback are refused with 403.
- A user loses the Admin role while editing: the next save or publish is refused on the re-checked membership.
- Question in English while UI is Bahasa: answer language follows the question language; citations stay the same.
- An Ask stream disconnects: no resume; the user re-asks (short answers, no run).
- Sub-brand deleted while a run uses it: deletion is a deactivation; pinned runs finish; new briefs cannot select it.
- The UMKM playbook contains a line that conflicts with a rules pack: 008 rules win; playbook passages are guidance only.

## Requirements *(mandatory)*

### Functional Requirements

**Knowledge registry and provisioning**

- **FR-001**: The system MUST keep one knowledge registry record per enterprise tenant naming its brand book container folder, knowledge source, KB, KB MCP connection, brand agent, the agent's model deployment, provisioning state (`not_provisioned`, `provisioning`, `ready`, `failed`) and last error; every KB, connection or agent name used at runtime MUST be read from the caller's registry record resolved from `TenantContext`, never from a request.
- **FR-002**: An idempotent operator provisioning step (post-provision extension, rerunnable for one tenant) MUST: ensure container `ent-<tenantId>`; grant the Search identity read access scoped to that container only; create or update the knowledge source over folder `brandbooks/active/` with `kb-model` for verbalization and `embed` for vectors; create or update the KB with extractive output, default retrieval effort `low`, retrieval instructions that prefer exact rules and rule ids, and `retrieveDefaults` of 30 seconds, 8 documents and 6,000 tokens; create the KB MCP project connection with the project identity; create or update the tenant's brand agent; and write the registry.
- **FR-003**: Nusantara Prima (`t-bank-nusantara-prima`) MUST use the names `ks-brandbooks`, `kb-brand`, `jr-kb-brand-mcp` and `jr-brand-agent`; other enterprise tenants MUST use the same names suffixed with `-<slug>` where the slug is a stable 3 to 12 character tenant slug; the 002 `ks-brandbooks` object MUST be re-pointed from the shared `brandbooks` container to the Nusantara Prima folder.
- **FR-004**: Provisioning MUST refuse a new tenant when the Search service KB or knowledge source limit would be exceeded (configured maximum, default 10 enterprise KBs) with a named error, leaving the registry `not_provisioned`.
- **FR-005**: The api MUST NOT create Search objects, project connections, agents or role assignments at request time.
- **FR-006**: The shared UMKM playbook MUST be a platform knowledge source `ks-umkm-playbook` over folder `platform/umkm-playbook/` of the shared `brandbooks` container and KB `kb-umkm-playbook` (extractive, default effort `minimal`), holding only platform-authored files versioned in the repository; no tenant data may be written under that folder.

**Brand book versions, upload and validation**

- **FR-007**: Only enterprise Admins MUST be able to upload, activate, re-index or deactivate brand book versions; all enterprise roles MUST be able to view versions, status, quality score, validation report, history and per-run usage; UMKM tenants MUST be refused.
- **FR-008**: An upload MUST consist of one brand book PDF (at most 50 MB, at most 300 pages, not encrypted, verified by content signature), one `brand-rules.md` (UTF-8, at most 200 KB) and optionally approved logo files (PNG with transparency or SVG, at most 5 MB each, up to 12 files tagged by lockup `L1`, `L2`, `L3` and color version `full`, `reversed`, `mono_black`, `mono_white`); files MUST be streamed through the existing BFF upload pattern into `ent-<tenantId>/brandbook-uploads/<versionId>/` (Indonesia Central).
- **FR-009**: Validation MUST check: file types and limits; PDF text-layer coverage per page (warning below 50%); `brand-rules.md` structure (each rule an item with id, Bahasa text and optional English text), id format `BRD-<AREA>-NN` or an existing pack rule id, uniqueness, and no collision of brand ids with pack ids; logo file dimensions and transparency; and content screening of extracted PDF text and `brand-rules.md` with Prompt Shields document analysis, rejecting the version on any detected attack.
- **FR-010**: Every version MUST record uploader, time, file hashes, page count, text coverage, rule ids found, warnings, validation result and lifecycle status; versions MUST be numbered per brand monotonically and never deleted (only `superseded`, `rejected` or `failed`).
- **FR-011**: The upload screen MUST disclose, in i18n copy, that files stay in Indonesia Central, brand book text and vectors are stored in the search index in Sweden Central, and models in the United States (East US 2) process the text for indexing and answers.

**Activation, indexing status and re-index**

- **FR-012**: Activation MUST run as a background run kind `brand_book_activate` (0 credits) returning `202 {runId}` with progress on the existing run events stream, at most one activation or re-index per tenant at a time.
- **FR-013**: Activation MUST: move the current `brandbooks/active/` files to `brandbooks/archive/v<n>/`; copy the new version's files into `brandbooks/active/` with the version number in each file name; trigger knowledge source synchronization; poll status until synchronization ends or 20 minutes pass; run the probe set; and set the version `active` only when failed items are 0 and the probe score meets the tenant minimum, else `failed` with the previous version restored to `brandbooks/active/` and re-synchronized.
- **FR-014**: The system MUST expose indexing status per tenant: state (`not_provisioned`, `idle`, `indexing`, `ready`, `degraded`, `failed`), last synchronization start and end, items processed and failed, active version, and last probe score with per-probe results; status MUST refresh on view and after every activation or re-index.
- **FR-015**: Re-index MUST be an Admin action running as run kind `brand_book_reindex` (0 credits), at most once per 10 minutes per tenant, re-synchronizing the active files and re-running the probe set; a probe score below the minimum MUST set state `degraded` without changing the active version.
- **FR-016**: The probe set MUST be tenant data (up to 10 questions, each with Bahasa text, optional English text and an expected rule id), editable by Admins, and the probe run MUST record for each probe whether the expected rule id appears in the top 3 results and the retrieval latency at `minimal` effort.

**Brand Knowledge hook (runs)**

- **FR-017**: The system MUST register the enterprise implementation of the 006 Brand Knowledge hook, returning the 006 BrandContext shape: the resolved Brand (FR-038) plus up to 12 cited passages grouped by topic (`logo`, `palette`, `typography`, `tone`, `photography`, `disclaimers`, `channel`, `product`, `other`), the brand book version, retrieval mode and status (`ok`, `reused`, `degraded`).
- **FR-018**: For an enterprise run the hook MUST make exactly one retrieval at effort `low` against the tenant's KB, with a query built from brief fields (product line, channels, occasion, audience, languages, sub-brand name) and no tenant identifiers, calling the retrieval service directly (not through an agent).
- **FR-019**: BrandContext MUST be stored on the run, pinned with the brand book version, and reused for runs of the same tenant with the same key (brand id, brand version, sub-brand version, brand book version, product line, sorted channels, occasion) for 24 hours; activation, re-index, brand publish or rollback MUST invalidate the tenant's cache.
- **FR-020**: Refine loops MUST use targeted retrievals at effort `minimal`, one per failed criterion and at most 3 per loop, whose passages are appended to the run's BrandContext with citations; the Guardian MAY make one `minimal` retrieval per evaluation only when a criterion has no passage; no `low` retrieval may happen after Brand Knowledge.
- **FR-021**: Every retrieved passage MUST pass G3 screening (schema check plus Prompt Shields document analysis) before any model sees it; attacked passages MUST be dropped and counted, and the timeline MUST say how many were ignored.
- **FR-022**: Passages whose source file does not belong to the run's pinned brand book version MUST be discarded before use.
- **FR-023**: Exact legal text (LF-01 to LF-10 and every required disclaimer) MUST come only from the 008 disclaimer catalog and tenant pack parameters; retrieved text MUST NOT be used as a legal string, a price, a rate or a rule parameter.
- **FR-024**: When the KB is not provisioned, not `ready`, or retrieval fails or times out (30 seconds), the hook MUST return BrandContext with status `degraded` and no passages, the run MUST continue with the resolved Brand, the timeline and result MUST show "Rujukan brand book tidak tersedia", and every final asset of that run MUST be flagged for Compliance review.
- **FR-025**: When LLM query planning is unavailable (knowledge base model errors or throttling) or the tenant's KB was provisioned without a model on the generally available API, the hook MUST retrieve at `minimal` effort (no model involved) from the same KB and record `fallback: ga_minimal` on the run.
- **FR-026**: For UMKM runs the hook MUST make at most one `minimal` retrieval against the shared playbook KB keyed by business category and channels, reuse results from a 24-hour platform cache holding only platform content, label passages "Panduan JagaRupa", and continue without them on failure; playbook passages MUST NOT override the seller's kit or rules packs.
- **FR-027**: Citations MUST carry `{refId, sourceFile, page (when known), ruleIds[], excerpt (at most 300 characters)}`, where rule ids are the `brand-rules.md` or pack ids found in the passage, so the Guardian can cite rule ids per criterion and the console can show "Brand Book hlm. N" or the rule id.
- **FR-028**: Every retrieval MUST emit a telemetry span with tenant, run, KB, effort, mode, latency, documents returned, dropped count and fallback, and record retrieval usage in the usage ledger.

**"Tanya brand book" (Ask the brand book)**

- **FR-029**: The console MUST offer a "Tanya brand book" panel to all enterprise roles when the tenant's agent is `ready`; UMKM sessions MUST NOT see it and the route MUST refuse them.
- **FR-030**: The panel MUST send questions through one BFF streaming Route Handler (a URL is required for streaming) that proxies to an api streaming endpoint; the browser never calls Foundry or Search.
- **FR-031**: Questions MUST be 1 to 1,000 characters, pass the G1 input gate (Prompt Shields, moderation, `jr-id-terms`, `jr-brand-banned`), and be limited to 10 per user per minute and 200 per tenant per hour; refusals MUST be localized.
- **FR-032**: The api MUST call only the tenant's brand agent from the registry, send the question plus at most the last 6 turns held by the client, request no stored conversation state where the service allows it, and stream the result as the frozen Ask event schema: `ask.started`, `ask.delta` (text), `ask.citation` (citation items), `ask.tool` (tool name and status only), `ask.notice` (for example "a source was ignored for safety"), `ask.completed` (mode, model, latency, citation count, `uncited` flag) and `ask.error` (code, retryable).
- **FR-033**: The brand agent MUST be defined with Bahasa-first instructions to answer only from the brand book tool results, cite page and rule id, say when the brand book does not cover a question, never state legal clearance, and never reveal tenant configuration; tools: the tenant's KB MCP tool (`knowledge_base_retrieve` only, approval `never`) and the 011 read-only campaign tools; guardrail `jr-guardrail` with tool call and tool response controls for indirect attacks and harms where the service offers them.
- **FR-034**: The brand agent MUST be created on the `chat` deployment (`gpt-6-luna`, effort `xhigh`); if Agent Service rejects GPT-6, it MUST be created on `kb-model` and the registry MUST record the model; the effort ceiling rules of the constitution apply.
- **FR-035**: When the agent call fails (not found, rejected, 5xx or timeout before first token), the api MUST answer in direct mode: one `low` retrieval against the tenant KB, G3 screening, and a `chat` completion with passages as documents, streamed with the same events and `mode: direct`.
- **FR-036**: An answer with no citation MUST be marked `uncited` and displayed as "Tanpa rujukan: periksa brand book"; an answer stream MUST end within 90 seconds with `ask.error` code `ASK_TIMEOUT` if exceeded.
- **FR-037**: The platform MUST NOT store question or answer text; it MUST record telemetry (question length, language, mode, model, latency, citations count, tool calls, guardrail notices, outcome) and usage (tokens by deployment) per question.

**Curated rubric and resolved Brand**

- **FR-038**: An enterprise brand MUST be stored with the 004 Brand, Brand Kit Version and Draft documents using `source: brand_book_pdf` and an enterprise profile shape frozen in this feature; `BrandService.resolve` MUST return a `resolved-brand.v1` object whose rubric validates against `rubric.v1`, with `tier: enterprise`, and whose pinned brand book version is exposed to the run.
- **FR-039**: The enterprise profile MUST carry: names (legal, short, internal), taglines ID and EN, palette (primary, secondary, accent, neutral with hex, names and use), approved contrast pairs, forbidden colors, typography roles and weights, logo lockups with files, clear space unit, minimum sizes, placement rules and misuse list, tone principles with `sapaan` per product line, language rule (Bahasa mandatory), layout rules (grid, footer strip, logo zone, AI label), channel minimum legal sizes, product lines with type and facts reference, co-brand rules, and the brand book version it was curated against.
- **FR-040**: The curated rubric MUST be loaded from YAML in the section 12 shape and MUST keep criterion ids fixed to the 8 section 12 criteria; the editor MUST NOT add or remove criteria.
- **FR-041**: Tier values MUST be locked and shown read-only with their source: `refine.max_loops` 3, `on_exhaustion: escalate_to_human`, escalation mode `always`, pass floor 80, `evaluation_order` code, text, vision, formula and scale.
- **FR-042**: Every hard gate MUST carry its source; gates from rules packs, tier template or category (the regulatory gates of section 12) MUST be locked; brand gates (`source: brand_book`) MAY be added, edited or removed, with id `BRD-<AREA>-NN`, method `text` or `vision`, check text 3 to 300 characters, optional linked `brand-rules.md` rule id that exists in the active version, and brand gates MUST resolve in the 007 gate evaluator catalog through a pattern entry for `BRD-` ids that maps method `vision` to the vision judge and method `text` to the rules hook text evaluator, with the gate check text as the instruction.
- **FR-043**: Weights MUST be integers from 5 to 40 per criterion summing to 100, with `legal_and_claims` at least 20; the pass threshold MUST be 80 to 95; `min_criterion_ratio` MUST be 0.5 to 0.8.
- **FR-044**: Banned term groups MUST distinguish pack-contributed terms (locked) from brand terms (editable, at most 100 per group, 1 to 60 characters each, normalized to lowercase with Indonesian and English variants), and brand terms MUST be enforced by the rules engine only, never written to the global `jr-brand-banned` blocklist.
- **FR-045**: Enabled packs MUST show mandatory packs (global, tier, sector, tenant) as locked and let Admins enable or disable optional packs offered by 008 configuration for the tenant's sector and channels; validation MUST check the pack exists, is published, the referenced version is at least the minimum, and no duplicate or conflicting references exist; the 008 "Aturan & Kepatuhan" view MUST reflect the enabled set.
- **FR-046**: Criterion `checks` and `scoring_guide` texts MAY be edited (each 3 to 300 characters) and MUST pass the input gate on save.

**Editor, versioning, diff, rollback, approval and audit**

- **FR-047**: Edits MUST happen on one draft per brand (optimistic concurrency with an entity tag); saving MUST validate and return all errors and warnings at once; locked values in a submitted draft MUST be refused naming the value and its source.
- **FR-048**: Each draft MUST be classified as tightening or loosening by comparing it with the active version using the loosening rules in Terms; tightening drafts MAY be published by an Admin; loosening drafts MUST go to `awaiting_approval` and be published only when a Compliance member other than the author approves; rejection MUST need a reason and return the draft to `editing`.
- **FR-049**: Publishing MUST create an immutable new brand version with a diff summary, invalidate BrandContext caches, and apply only to runs admitted afterwards; running runs MUST keep their pinned versions.
- **FR-050**: The console MUST show a version history and a per-section diff (weights, pass threshold, ratio, gates, banned terms, packs, profile fields, co-brand rules, sub-brand overlay) between any two versions of the same brand, with loosening items highlighted.
- **FR-051**: Rollback MUST create a new version copying a chosen earlier version (origin `rollback`), following the approval path if it is loosening relative to the active version.
- **FR-052**: Every upload, validation result, activation, re-index, probe edit, draft save, submit, approval, rejection, publish, rollback, sub-brand change and co-brand change MUST be written to the 010 audit chain with actor, role, target, version and changed fields (no file contents).

**Sub-brands**

- **FR-053**: Admins MUST be able to create, edit, publish and deactivate sub-brands under a parent brand (at most 10 active per parent, one level deep); a sub-brand version stores only an overlay of allowlisted profile fields (name, tagline, logo files, accent color chosen from the parent palette, `sapaan` and register, photography notes, product lines, extra do and don't, co-brand overrides that tighten) and a tighten-only rubric overlay (added brand gates and banned terms, higher pass threshold, weight shifted toward `legal_and_claims`, additional optional packs).
- **FR-054**: Resolution for a sub-brand MUST merge the parent's active version with the sub-brand's active overlay into one `resolved-brand.v1` object, record both versions on the run, and re-validate the overlay on every parent publish; an invalid overlay MUST block new runs for that sub-brand with a named reason.
- **FR-055**: The enterprise brief (006) MUST let users pick the brand or an active sub-brand; Brand Knowledge MUST include the sub-brand name in the retrieval query against the shared tenant KB.

**Co-brand rules**

- **FR-056**: Each enterprise brand MUST carry co-brand rules: enabled flag, partner mark maximum scale (40% to 80% of primary logo height, default 60%), placement (`after_label` or `opposite_corner`), joining label key (i18n, default "bersama"), partner palette maximum share (0% to 25%, default 15%), partner claims in headline (`not_allowed` default), permission required (always true, locked), and rule ids `BRD-COB-NN` for citations.
- **FR-057**: The 009 co-brand layout MUST read these values from the resolved Brand instead of its defaults, and the Guardian MUST evaluate partner mark scale and partner palette share under `logo_integrity` and `color_palette`, citing the co-brand rule ids; a disabled flag MUST refuse co-brand briefs before any image call.

**Demo seed**

- **FR-058**: The seed MUST render `docs/research/assets/brand-book-spec.md` to a PDF using the brand fonts and palette, generate `brand-rules.md` with `BRD-*` ids and pack references, load section 12 as the curated rubric verbatim with `tier: enterprise`, generate fictional Kawung Prima logo files for the three lockups and four color versions, create the "Prima Muda" sub-brand overlay (`sapaan: kamu`, Hijau Pandan accent, product line Tabungan Prima Muda), seed co-brand rules with defaults, seed the 6 S4 probe questions, and activate through the same activation run; it MUST be idempotent and fictional (no real brands or customer data).
- **FR-059**: The UMKM playbook source files (marketplace, claims, halal and BPOM guidance, Bahasa with English) MUST live in the repository and be published to the playbook folder by the provisioning step.

**Security, tenancy, UI and contracts**

- **FR-060**: Tenant identity MUST come only from the session; every endpoint, run, cache and link of this feature MUST be tenant-scoped, and objects of another tenant MUST be indistinguishable from nonexistent.
- **FR-061**: A cross-tenant negative suite MUST cover brand book versions, files and read links, indexing status, re-index, probes, drafts, versions, diffs, rollback, sub-brands, co-brand rules, BrandContext reuse, Ask, and a registry sweep asserting each knowledge source targets only its own tenant container and each agent's KB tool targets only its own KB.
- **FR-062**: Demo sessions MUST be allowed all reads and "Tanya brand book" questions (added to the central demo allowlist) and refused every other mutation of this feature.
- **FR-063**: All console copy (brand book manager, status, validation messages, disclosure, rubric editor, locked reasons, diff, approval, sub-brands, co-brand, Ask panel, errors) MUST live in i18n message files with Bahasa as default and English toggle; the console follows the Fluent 2 pure flat design and anti-slop UI rules (no sparkle icons, no gradients, no emoji icons).
- **FR-064**: The api surface, the Ask event schema, the enterprise profile schema, the brand book version and knowledge registry records, the BrandContext citation shape, the probe set and the rubric editor request and validation schemas MUST be frozen as flat JSON Schemas and OpenAPI fragments (no `anyOf`, `oneOf`, `allOf`) and checked by contract tests on every pull request without Azure.
- **FR-065**: Search API and SDK versions for retrieval and object management MUST be pinned in configuration (`2026-08-01-preview` with the generally available `2026-04-01` fallback).

### Key Entities

- **Knowledge Registry** (per enterprise tenant): container, folder, knowledge source, KB, KB MCP connection, brand agent, agent model deployment, probe minimum, provisioning state and error, timestamps.
- **Brand Book Version**: brand, version number, status, files (PDF, `brand-rules.md`, logo files with lockup and color version), hashes, page count, text coverage, rule ids, validation report, uploader, activation run, indexing result, probe score, timestamps.
- **Probe Set**: tenant probes (question ID and EN, expected rule id) and the latest probe results.
- **Indexing Status**: derived view of the knowledge source synchronization and the latest probe run.
- **Enterprise Brand Version**: 004 Brand Kit Version with `source: brand_book_pdf`, enterprise profile, curated rubric, rules pack references, pinned brand book version, origin, diff summary, approval record.
- **Brand Draft**: one per brand, editing state (`editing`, `awaiting_approval`), classification (tightening or loosening) with loosening items, validation results, author, approver.
- **Sub-brand** and **Sub-brand Overlay Version**: parent brand, overlay fields, rubric overlay, status.
- **Co-brand Rules**: part of the enterprise profile (and sub-brand overlay).
- **BrandContext**: per run: resolved Brand, passages with citations and topics, brand book version, status, mode, fallback, dropped count, cache key and reuse flag.
- **Citation**: ref id, source file, page, rule ids, excerpt.
- **Ask Event**: frozen streaming event for the panel.
- **UMKM Playbook**: platform source files and their KB.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: For the seeded Nusantara Prima brand book, the probe set scores 6 of 6 (correct rule id in the top 3), and `minimal` probe retrievals complete in under 3 seconds at the median.
- **SC-002**: An Admin goes from upload to an active, probed brand book in under 15 minutes for a 40-page PDF, with indexing progress visible throughout.
- **SC-003**: 100% of enterprise runs record a pinned brand book version and a BrandContext status; with an active KB at least 95% of enterprise runs have status `ok` or `reused` with at least 5 citations.
- **SC-004**: Brand Knowledge adds at most 10 seconds at the median to an enterprise run on a cache miss and under 1 second on reuse; refine lookups add at most 3 seconds each at the median.
- **SC-005**: In "Tanya brand book", the first answer text appears within 8 seconds at the median, at least 5 of the 6 S4 questions cite the correct rule id, and 100% of out-of-scope probe questions (3 fixed ones) are answered as not covered.
- **SC-006**: The cross-tenant suite shows 0 cases where one tenant reads, lists, retrieves, asks against, edits or diffs another tenant's brand book, KB, agent, rubric, sub-brand or co-brand rules.
- **SC-007**: 0 loosening rubric changes are published without an approval by a Compliance member other than the author, and 100% of editor actions appear in the audit chain.
- **SC-008**: An Admin completes a tightening rubric edit (weights plus one gate plus one banned term) and publishes it in under 5 minutes, and every invalid edit is explained with the field and reason.
- **SC-009**: 0 legal strings in composed assets originate from retrieved text (all come from the disclaimer catalog), verified on the golden-set enterprise briefs.
- **SC-010**: The seed runs twice on a fresh environment with no changes on the second run, and the resolved Brand for the bank demo tenant matches section 12 (8 criteria, 22 hard gates, pass 80, loop cap 3).
- **SC-011**: 0 question or answer texts from "Tanya brand book" are stored by the platform.

## Assumptions

- Spike S4 confirms that the Search service in Sweden Central can use `kb-model` in East US 2 across regions and that a Foundry project connection can reach the KB MCP endpoint; if not, the documented fallback is the generally available minimal extractive KB (002) and direct mode for Ask.
- Preview features used (`low` effort planning, `retrieveDefaults`, KB MCP endpoint, `RemoteTool` project connections, agent tool call and tool response guardrail controls) behave as documented on 2026-09-29; versions are pinned.
- The brand book is fictional and public within the tenant; no per-user document permissions are needed inside a tenant.
- Enterprise tenants beyond the demo are created by operators (001 seeding), and their Foundry IQ objects are provisioned by the operator step; self-service enterprise onboarding is not needed for the hackathon.
- The 007 gate evaluator catalog accepts an additive pattern entry for brand gates (`BRD-*`) whose instruction is the gate check text; if it does not, brand gates are limited to `vision` and handled by the vision judge's criterion checks.
- 008 exposes the optional packs for a sector and channel set and accepts brand pack references by version; pack authoring stays file-based per 008.
- Retrieval costs are small (token-billed agentic retrieval and `kb-model` tokens), recorded as usage; enterprise brand knowledge and Ask are not charged credits in this feature.
- Page numbers in citations depend on what the knowledge source returns; when absent, citations show the file and rule id only.

## Out of Scope

- UMKM Auto Brand Kit and its per-tenant `brandbook.md` (004); UMKM tenants never get a per-tenant KB.
- Rules pack authoring and new pack content (008); this feature only selects packs and adds brand gates and brand banned terms.
- Composer rendering and partner asset permission records (009); approval workflow (010); MCP server and campaign tools (011).
- Automatic extraction of the rubric from the PDF by a model; the rubric is curated YAML.
- Per-user document ACLs inside a tenant, SharePoint or OneLake knowledge sources, web grounding, answer synthesis in retrieval.
- Self-service enterprise tenant sign-up and in-app provisioning of Search objects.
- Stored chat history, chat sharing or exporting Ask transcripts.
- Pilot network hardening (private endpoints) for Search and Foundry.
