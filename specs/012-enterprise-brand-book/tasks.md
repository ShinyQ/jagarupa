# Tasks: Enterprise Brand Book, Foundry IQ and Rubric Editor

**Input**: Design documents from `/specs/012-enterprise-brand-book/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md; features 001 to 011 merged (tenancy, `TenantContext`, roles, run lifecycle and runs SSE, audit chain, usage ledger, i18n, demo policy, blob path helper with `ent-<tenantId>`, read links; `dev` with `srch-jr-dev-*`, `kb-model`, `embed`, `chat`, `ks-brandbooks`, `kb-brand`, `jr-kb-brand-mcp`, post-provision extension point; 004 brand documents, `rubric.v1`, `resolved-brand.v1`, `BrandService.resolve`; 006 Brand Knowledge hook, G3 middleware, enterprise brief; 007 gate evaluator catalog; 008 packs, lexicons and disclaimer catalog; 009 co-brand layout and partner assets; 010 audit and approval; 011 `jr-mcp` attachment step).

**Tests**: Mandatory per constitution XIII and II: contract tests (all 012 schemas, examples and patches, OpenAPI snapshot, flat lint, seed rubric equals section 12) and cross-tenant negative tests for every 012 object plus a registry sweep, all on every PR without Azure. Other tests minimal and chosen for risk: `brand-rules.md` grammar, lock map and loosening classification tables, citation parsing and version filter, Ask stream mapping. Live checks on `dev` only (manual dispatch and merge to `main`), no extra image runs. No mock mode.

**Organization**: Tasks are grouped by user story so each story can be implemented and demonstrated independently.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: US1 to US8 from spec.md

## Path Conventions

Web app at repo root (`app/`, `components/`, `lib/`, `messages/`), api in `services/api/`, shared contracts in `contracts/`, infra and provisioning in `infra/`, e2e in `e2e/`.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Frozen contracts, configuration, error codes, message keys and dependencies.

- [ ] T001 [P] Copy `ask-request.v1`, `ask-event.v1`, `knowledge-registry.v1`, `brand-book-version.v1` schemas and `examples/` from `specs/012-enterprise-brand-book/contracts/` to `contracts/brandbook/`
- [ ] T002 [P] Copy `enterprise-profile.v1`, `enterprise-brand-version.v1`, `enterprise-brand-draft.v1`, `sub-brand-overlay.v1` schemas to `contracts/brand/` and `brand-context.v1` to `contracts/campaign/`; apply `rubric.v1.patch.json` to `contracts/brand/rubric.v1.schema.json` and the description-only note to `contracts/brand/brand-kit-version.v1.schema.json`
- [ ] T003 [P] Apply `run-event.brandbook.patch.json` to `contracts/events/run-event.v1.schema.json` (types, run kinds, progress steps, agent step phases, flat data blocks) with examples in `contracts/events/examples/{brandbook.index_progress,brandbook.probe_result,brand_knowledge.context,brand_knowledge.lookup}.json`
- [ ] T004 [P] Merge `openapi.brandbook.yaml` into `contracts/openapi/api.snapshot.json`
- [ ] T005 [P] Add 012 error and validation codes from `contracts/error-codes.md` to `services/api/app/core/errors.py` and `messages/{id,en}.json` (`errors.*`)
- [ ] T006 [P] Create `services/api/config/brandbook/{limits,queries,topics,rule_id_patterns,subbrand_allowlist,cobrand}.yaml` per data-model section 14 and add `enterprise.rubricLocks` plus 0-credit prices for `brand_book_validate`, `brand_book_activate`, `brand_book_reindex` to `services/api/config/tiers.yaml`
- [ ] T007 [P] Add message namespaces `brandbook.*` (overview, status states, upload, residency disclosure, validation codes, activation steps, probes), `brands.*` (editor sections, lock reasons, ranges, diff, approval, history, sub-brands, co-brand labels `cobrand.label.*`) and `ask.*` (panel, notices, uncited, direct mode, errors) to `messages/{id,en}.json` with native Bahasa copy and English
- [ ] T008 Add dependencies with `uv add` in `services/api` (`azure-search-documents==12.1.0b2`, `azure-ai-projects>=2.7,<3`, `pypdf`, `defusedxml`) and for hooks (`azure-mgmt-authorization`); add `marked` as a dev dependency with `bun add -d marked`
- [ ] T009 [P] Add settings `AZURE_SEARCH_KB_API_VERSION=2026-08-01-preview`, `AZURE_SEARCH_KB_GA_API_VERSION=2026-04-01`, `KB_PLAYBOOK_NAME=kb-umkm-playbook`, `FOUNDRY_IQ_MAX_ENTERPRISE_KBS=10` to `services/api/app/core/settings.py` and `infra/modules/app/api.bicep`; update `docs/deployment/04-*.md` app settings table
- [ ] T010 [P] Add console navigation entries "Brand Book" and "Rubrik Guardian" (enterprise only, all roles view) in `lib/nav/` and add `POST /api/v1/brand-book/ask` to the demo allowlist in `lib/demo/demo.config.ts`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Registry, provisioning, retrieval and citation core, enterprise brand resolution, test harnesses. No user story starts before this phase is done.

- [ ] T011 Implement `services/api/app/brandbook/registry.py`: `KnowledgeRegistry.get(ctx)` reading `kr-<tenantId>` from `jr/tenants`, `require_ready`, `bump_cache_epoch`, `acquire_operation(runId)` and `release_operation` with etag, `update_probes`; pydantic models generated from `knowledge-registry.v1`
- [ ] T012 Implement provisioning step `infra/hooks/postprovision.d/60_enterprise_knowledge.py` (`--tenant`, idempotent): container `ent-<tenantId>`, Search identity Blob Data Reader scoped to that container, knowledge source from `infra/data/search/ks-brandbooks.template.json` (`folderPath brandbooks/active/`), KB from `kb-brand.template.json` with `kb-brand.instructions.md` and `retrieveDefaults`, GA fallback creating a no-model KB and `apiMode: ga_minimal`, KB limit check, `RemoteTool` connection via ARM `2025-10-01-preview`, registry upsert (merge, never overwriting probes or `cacheEpoch`); re-point the 002 `ks-brandbooks` to the Nusantara Prima folder and turn `infra/data/search/{ks-brandbooks,kb-brand}.json` into templates
- [ ] T013 Implement agent creation in `infra/hooks/postprovision.d/60_enterprise_knowledge.py` (`ensure_agent`): prompt agent from `infra/data/foundry/jr-brand-agent.instructions.md` with the KB MCP tool (`knowledge_base_retrieve`, approval `never`), model `chat` then `kb-model` on rejection, record `agentModel`; add tool call and tool response controls to `infra/data/foundry/guardrails/jr-guardrail.json` and apply them to agents; update `infra/hooks/postprovision.d/35_foundry_jr_mcp.py` (011) to attach the campaign tools to every agent named in a `ready` registry with that tenant's `jr-mcp` connection
- [ ] T014 [P] Write `infra/data/foundry/jr-brand-agent.instructions.md` (Bahasa first, answer only from tool results, `[ref:<ref_id>]` markers, "Tidak ada di brand book" rule, no legal clearance, no configuration disclosure, English when asked in English) and `infra/data/search/kb-brand.instructions.md` (prefer exact rules and rule ids, bilingual)
- [ ] T015 Implement `services/api/app/brandbook/retrieval.py`: aio `KnowledgeBaseRetrievalClient` per KB name, `retrieve(ctx, query, effort, pinned_version)` with 30 s timeout, one retry, `minimal` fallback on `kb-model` errors or `apiMode: ga_minimal`, telemetry span and `usage_ledger` kind `brand_knowledge`
- [ ] T016 [P] Implement `services/api/app/brandbook/citations.py`: parse extractive JSON and `references`, derive `sourceFile`, `page`, `section`, rule ids by regex intersected with the rule id catalog, excerpt, version filter by `.v<n>` file names, topic classification from `topics.yaml`
- [ ] T017 [P] Implement `services/api/app/brandbook/rules_md.py` per `contracts/brand-rules-md.md` (sections with topics, items, EN and Ref lines, id rules, collisions with 008 rule ids, warnings)
- [ ] T018 Extend `services/api/app/brand/service.py` (004): `resolve(ctx, *, brand_id=None, version=None)` loads `brand_kit_version` with `source: brand_book_pdf` validated by `enterprise-brand-version.v1`, returns `resolved-brand.v1` plus `brandBookVersion`; sub-brand merge hook (implemented in US6); 004 contract test dispatches on `source`
- [ ] T019 Implement `services/api/app/brandbook/editor/locks.py`: lock map from `tiers.yaml` `enterprise.rubricLocks`, gate `source`, 008 resolved rules and lexicons, mandatory pack layers; ranges object for `EditorOptions`
- [ ] T020 Apply `guardian-gate-catalog.patch.json` to `services/api/config/guardian_gates.yaml` and extend `services/api/app/guardian/catalog.py` (007) to resolve `^BRD-` pattern entries by method, exact ids winning
- [ ] T021 [P] Contract tests `services/api/tests/contract/test_brandbook_contracts.py`: every 012 schema is valid 2020-12 and flat, examples validate, merged event schema and examples validate, OpenAPI snapshot diff, registry example names match 00-conventions patterns, UMKM 004 examples still validate after the rubric patch
- [ ] T022 [P] Tests `services/api/tests/brandbook/test_rules_md.py` (seed file parses, duplicate id, pack collision, bad id, missing EN allowed, unknown Ref warning) and `test_citations.py` (recorded retrieval fixtures in `tests/fixtures/brandbook/retrieve_*.json`: rule ids, version filter, topics, missing page)
- [ ] T023 Create the cross-tenant harness `services/api/tests/tenancy/cross_tenant_brandbook.py`: tenants A (enterprise, registry `kb-brand`), B (enterprise, registry `kb-brand-uji`), U (UMKM); recording doubles for the retrieval client, Responses client, Blob and Cosmos that record KB names, agent names and containers per call; helper asserting not-found parity

**Checkpoint**: registry and provisioning ready on `dev` for the bank demo tenant; retrieval, citations and resolution usable by stories.

---

## Phase 3: User Story 1 - Admin uploads and activates the brand book, with indexing status and re-index (Priority: P1)

**Goal**: Declared upload, validation run, activation and re-index runs with indexing status and probes.

**Independent Test**: quickstart section C.

- [ ] T024 [P] [US1] Cross-tenant and role tests `services/api/tests/tenancy/test_brandbook_manager_tenancy.py`: tenant A cannot read, activate, re-index, get links or probes of B; UMKM refused `TIER_NOT_ALLOWED`; non-Admin mutations refused; demo mutations refused
- [ ] T025 [US1] Implement `services/api/app/brandbook/uploads.py` and routes in `services/api/app/api/v1/brand_books.py`: declare (limits, residency acknowledgment, version numbering, `brand_book_version` doc `uploaded`), streamed PUT to `brandbook-uploads/<versionId>/` with size and sha256 check, commit starting run kind `brand_book_validate`
- [ ] T026 [US1] Implement run kind `brand_book_validate` in `services/api/app/brandbook/validate.py`: signature, encryption, pages, text coverage with `pypdf`, rules parse (T017), logo checks (Pillow, `defusedxml` SVG), Prompt Shields document screening through the 006 wrapper, progress steps, status `ready_to_activate` or `rejected`, audit entries
- [ ] T027 [US1] Implement `services/api/app/brandbook/indexing.py`: run the knowledge source indexer, poll status every 10 s up to 20 minutes emitting `brandbook.index_progress`, orphan purge on the generated index by active file set, derived `IndexingStatus`
- [ ] T028 [US1] Implement `services/api/app/brandbook/probes.py` (run probes at `minimal`, top-3 rule id check, `brandbook.probe_result` events, registry `lastProbe`) and probe routes (GET, PUT with If-Match and audit)
- [ ] T029 [US1] Implement run kinds `brand_book_activate` and `brand_book_reindex` in `services/api/app/brandbook/activate.py`: operation lock, stage (archive previous, copy new with versioned names, logos to `brandbooks/logos/v<n>/`), sync, purge, probe, finish (version statuses, brand `activeBrandBookVersion`, cache epoch bump), restore on failure, 10-minute re-index limit, low text coverage confirmation, audit entries
- [ ] T030 [US1] Implement overview, version detail and file link routes in `services/api/app/api/v1/brand_books.py` (read links through the 001 helper after tenant check; no blob paths in responses)
- [ ] T031 [P] [US1] Server Actions `lib/actions/brandbook/{overview,uploads,activate,reindex,probes,links}.ts` via `internalFetch`, and the streamed PUT Route Handler `app/api/v1/brand-books/uploads/[versionId]/files/[fileKey]/route.ts` (`proxyToBackend` stream, transport only)
- [ ] T032 [P] [US1] Components `components/brandbook/{overview,status-card,upload-panel,validation-report,probe-table}.tsx` (Fluent 2 flat, `data-table-shell`, run timeline via `use-run-events`, residency disclosure, low coverage confirmation)
- [ ] T033 [US1] Pages `app/(console)/console/brand-book/{page.tsx,upload/page.tsx,versions/[versionId]/page.tsx,probes/page.tsx}` with read-only rendering for non-Admin roles and not-provisioned, indexing, degraded and failed states
- [ ] T034 [P] [US1] Validation fixtures and test `services/api/tests/brandbook/test_validate.py` (encrypted PDF, non-PDF bytes, over 300 pages fixture header, SVG with script, logo without alpha, attack text flagged by a recorded screening response)

**Checkpoint**: an Admin activates a brand book and sees status and probe score.

---

## Phase 4: User Story 2 - Enterprise runs use cited brand knowledge from the tenant's own KB (Priority: P1)

**Goal**: Enterprise Brand Knowledge hook with one `low` retrieval, cache, refine lookups, G3 screening, degraded path.

**Independent Test**: quickstart section D.

- [ ] T035 [P] [US2] Cross-tenant tests `services/api/tests/tenancy/test_brand_knowledge_tenancy.py`: A's run retrieves only from A's KB name, cache docs keyed by tenant, a brief carrying KB, tenant or path fields is rejected by the brief schema, chunks from B's files never appear
- [ ] T036 [US2] Implement `services/api/app/brandbook/cache.py` (`brand_context_cache` docs, key with `cacheEpoch`, expiry check, upsert, daily cleanup registered in the api maintenance loop)
- [ ] T037 [US2] Implement `EnterpriseBrandKnowledge.resolve` in `services/api/app/brandbook/knowledge_hook.py`: resolve brand, cache lookup, query from `queries.yaml`, one `low` retrieval, G3 screening via the 006 middleware, up to 12 passages, `bctx-<runId>` doc, `brand_knowledge.context` event, pins on the run doc, degraded path with `campaign_result.flags.brandKnowledgeDegraded` and timeline notice
- [ ] T038 [US2] Register the hook selection by brand `source` in `services/api/app/campaign/executors/brand_knowledge.py` (006) and add pins `{brandId, kitVersion, overlayVersion, brandBookVersion}` in `services/api/app/campaign/admission.py`
- [ ] T039 [US2] Implement `refine_lookup` (per failed criterion, `minimal`, at most 3 per loop, `brand_knowledge.lookup` event) and wire it in `services/api/app/campaign/executors/art_director.py` (006) and the Guardian gap-fill call in `services/api/app/guardian/` (007), both appending to `bctx-<runId>`
- [ ] T040 [US2] Ensure disclaimers stay catalog-only: assert in the 006 Copywriter and 009 Composer inputs that legal strings come from the 008 copy document; add test `services/api/tests/brandbook/test_no_retrieved_legal_text.py` over golden enterprise briefs with recorded passages containing LF-like text (SC-009)
- [ ] T041 [US2] Wire 010 review routing: `brandKnowledgeDegraded` marks final assets for Compliance review in `services/api/app/approval/` and shows "Rujukan brand book tidak tersedia" in run timeline and result (`components/campaign/` messages)
- [ ] T042 [P] [US2] Tests `services/api/tests/brandbook/test_knowledge_hook.py` with recording doubles: one `low` call, reuse within 24 h, epoch invalidation, refine caps, dropped passages counted, degraded on timeout, `ga_minimal` fallback recorded
- [ ] T043 [P] [US2] Script `services/api/scripts/brand_knowledge_check.py` (operator-only; runs the hook for a brief fixture without image calls, prints status, citations and reuse) and fixture `services/api/tests/fixtures/brandbook/brief.prima-muda.json`

**Checkpoint**: an enterprise run shows cited brand knowledge from its own KB.

---

## Phase 5: User Story 3 - "Tanya brand book": cited answers in the console (Priority: P1)

**Goal**: Streaming Ask endpoint through the tenant's agent with citations, direct-mode fallback and no stored text.

**Independent Test**: quickstart section E.

- [ ] T044 [P] [US3] Cross-tenant tests `services/api/tests/tenancy/test_ask_tenancy.py`: A calls only A's agent and KB (recorded names), UMKM refused, request fields naming agents or tenants rejected by schema
- [ ] T045 [US3] Implement `services/api/app/brandbook/ask/limits.py` (10 per user per minute, 200 per tenant per hour) and input handling in `ask/service.py` (G1 gate on question and history user turns, registry readiness, 6-turn cap)
- [ ] T046 [US3] Implement `services/api/app/brandbook/ask/service.py` agent path: Responses stream with the registry agent reference and `store=False` (fallback: store then delete), 90 s cap, OTel span, `usage_ledger` kind `brand_ask`, no text persisted or logged
- [ ] T047 [US3] Implement `services/api/app/brandbook/ask/stream_map.py`: Responses events to `ask-event.v1` (`[ref:N]` to `{{cite:N}}`, citations from `mcp_call` outputs via T016, tool status, guardrail annotations to notices, `uncited`), with tests on recorded stream fixtures in `services/api/tests/brandbook/test_ask_stream_map.py`
- [ ] T048 [US3] Implement `services/api/app/brandbook/ask/direct.py` (direct mode: `low` retrieval, G3, `chat` Responses with document delimiters, same events, `mode: direct`) and the operator-only force header for live checks
- [ ] T049 [US3] Implement route `services/api/app/api/v1/brand_ask.py` (`text/event-stream`, envelope errors before the stream) and the BFF Route Handler `app/api/v1/brand-book/ask/route.ts` (`proxyToBackend` stream, `timeoutMs` 95000, `dynamic = "force-dynamic"`)
- [ ] T050 [P] [US3] Implement `lib/hooks/use-ask-stream.ts` (POST with fetch streaming reader, event parsing validated against the schema types, 6-turn history in memory only) and components `components/brandbook/{ask-panel,citation-chip}.tsx` (streaming text, citation chips, uncited and direct mode labels, model footer, keyboard and screen reader support)
- [ ] T051 [US3] Mount the panel beside the Studio and on the Brand Book page for enterprise roles when `agentReady` (`app/(console)/console/studio/` and `brand-book/page.tsx`)

**Checkpoint**: the demo Ask moment works with citations.

---

## Phase 6: User Story 4 - Each enterprise tenant's brand knowledge is isolated (Priority: P1)

**Goal**: Full isolation proof on PR and `dev`.

**Independent Test**: quickstart section H and the PR suite.

- [ ] T052 [US4] Consolidated cross-tenant suite `services/api/tests/tenancy/test_brandbook_tenancy.py` covering versions, files, links, status, re-index, probes, drafts, versions, diffs, rollback, sub-brands, co-brand, BrandContext reuse and Ask (not-found parity, UMKM refusal, no foreign names in any recorded call) and a static check that `services/api/app` imports no `azure.mgmt` package and calls no Search object create, update or delete method (FR-005)
- [ ] T053 [US4] Registry sweep test in the same suite plus live function in `services/api/scripts/brandbook_live_check.py`: each knowledge source targets only its tenant container and `brandbooks/active/`, each agent's KB tool connection targets its own KB, each Search identity role assignment is scoped to one `ent-*` container
- [ ] T054 [US4] Live suite `services/api/tests/tenancy/test_brandbook_tenancy_live.py` (`@pytest.mark.live`) with the bank demo tenant, UMKM demo tenant and test tenant `t-bank-uji` provisioned by `60_enterprise_knowledge.py --tenant t-bank-uji` with a small fictional brand book fixture in `infra/data/brandbooks/uji/`

**Checkpoint**: 0 leaks on PR and `dev` (SC-006).

---

## Phase 7: User Story 8 - Demo seed and shared UMKM playbook (Priority: P2)

**Goal**: Seeded, activated Nusantara Prima brand book and the playbook KB used by UMKM runs. Seed data tasks T055 to T058 can start right after Phase 2 in parallel with US1.

**Independent Test**: quickstart section B and a UMKM run showing one playbook retrieval.

- [ ] T055 [P] [US8] Write `scripts/render-brandbook-pdf.ts` (bun, `marked`, Playwright Chromium print, OFL fonts from the 004/009 whitelist, palette CSS, footer "Hlm. N") and render `infra/data/brandbooks/nusantara-prima/nusantara-prima.brand-book.pdf` from `docs/research/assets/brand-book-spec.md`
- [ ] T056 [P] [US8] Author `infra/data/brandbooks/nusantara-prima/brand-rules.md` (BRD-LOGO, BRD-COL, BRD-TYPE, BRD-TONE, BRD-PHOTO, BRD-CH, BRD-COB ids plus LF and REG references, bilingual) covering the 6 probe answers, and `probes.json`
- [ ] T057 [P] [US8] Author `infra/data/brandbooks/nusantara-prima/{rubric.yaml,profile.json,subbrand-prima-muda.json}`: section 12 verbatim plus `tier`, `template`, gate and group `source`; profile from sections 1 to 11 with default co-brand rules; Prima Muda overlay (`sapaan: kamu`, `hijau_pandan` accent, Tabungan Prima Muda)
- [ ] T058 [P] [US8] Implement `services/api/scripts/render_kawung_logo.py` (Pillow, fictional Kawung Prima symbol and wordmark, L1, L2, L3 x full, reversed, mono black, mono white) writing `infra/data/brandbooks/nusantara-prima/logos/`
- [ ] T059 [US8] Implement `services/api/scripts/seed_enterprise_brandbook.py` and `infra/hooks/postprovision.d/62_seed_enterprise_brandbook.py`: create brand and version 1 (origin `seed`), upload and activate through the same services (T025 to T029), probes, sub-brand overlay; idempotent by file hashes
- [ ] T060 [P] [US8] Test `services/api/tests/contract/test_seed_rubric.py`: seed rubric equals the section 12 YAML block parsed from `docs/research/assets/brand-book-spec.md` (weights, 22 gates, banned terms, palette, forbidden, min legal px), plus `tier`, pass 80, `max_loops` 3; seed profile and overlay validate; resolved brand validates `resolved-brand.v1`
- [ ] T061 [P] [US8] Author `infra/data/playbook/umkm/*.md` (marketplace, claims, halal and BPOM guidance; Bahasa with English; platform content only) and implement `infra/hooks/postprovision.d/61_umkm_playbook.py` (upload to `brandbooks/platform/umkm-playbook/`, `ks-umkm-playbook`, `kb-umkm-playbook` with default `minimal`)
- [ ] T062 [US8] Implement `UmkmPlaybookKnowledge` in `services/api/app/brandbook/knowledge_hook.py` (one `minimal` retrieval by category and channels, in-process 24 h LRU of platform content, "Panduan JagaRupa" labels, continue on failure) and register it for `source: auto_brand_kit` brands in the 006 executor

**Checkpoint**: fresh `dev` shows the active seeded brand book with probe 6/6.

---

## Phase 8: User Story 5 - Admin edits the curated rubric with validation, versioning, diff, rollback and audit (Priority: P2)

**Goal**: Drafts, validation against locks, classification, Compliance co-approval, publish, diff, rollback, audit.

**Independent Test**: quickstart section F.

- [ ] T063 [P] [US5] Table tests `services/api/tests/brandbook/test_editor_rules.py`: each range and lock refusal code, each loosening type classified as loosening, weight shifts not touching `legal_and_claims` neutral, brand gate id and method rules, self-approval refused
- [ ] T064 [US5] Implement `services/api/app/brandbook/editor/validate.py` (schema, ranges, locks, criteria fixed, gate rules, rule refs against the active brand book, term rules, pack checks against 008 optional packs, input gate on texts) and `classify.py` (research R13)
- [ ] T065 [US5] Implement `services/api/app/brandbook/editor/drafts.py` and `publish.py`: create from active, save with If-Match, submit (publish or `awaiting_approval`), approve by a Compliance member other than the submitter, reject with reason, publish new immutable version with `diffSummary` and `approval`, cache epoch bump, audit entries
- [ ] T066 [US5] Implement `services/api/app/brandbook/editor/diff.py` (per-section diff between versions or draft) and rollback (draft copy of an earlier version then submit)
- [ ] T067 [US5] Implement routes in `services/api/app/api/v1/brands_editor.py` (list, editor options, versions, version, diff, draft CRUD, submit, approve, reject, rollback)
- [ ] T068 [US5] Make the 008 "Aturan & Kepatuhan" view read the brand's enabled packs (`services/api/app/rules/` active packs query uses the resolved brand references)
- [ ] T069 [P] [US5] Server Actions `lib/actions/brands/{list,options,draft,submit,approve,reject,rollback,diff,versions}.ts`
- [ ] T070 [P] [US5] Components `components/brands/{rubric-editor,weights-table,gates-table,banned-terms,packs-list,locked-badge,diff-table,approval-bar,history-table}.tsx` (locked values with reason and source, inline validation, loosening highlights)
- [ ] T071 [US5] Pages `app/(console)/console/brands/{page.tsx,[brandId]/page.tsx,[brandId]/edit/page.tsx,[brandId]/diff/page.tsx,[brandId]/history/page.tsx}` with role-based actions (Admin edit and submit, Compliance approve or reject, others read)

**Checkpoint**: tightening edits publish; loosening edits wait for Compliance.

---

## Phase 9: User Story 6 - Sub-brands (Priority: P2)

**Goal**: Sub-brand overlays with tighten-only rubrics resolved with the parent.

**Independent Test**: quickstart section G steps 1 and 2.

- [ ] T072 [P] [US6] Tests `services/api/tests/brandbook/test_subbrands.py`: allowlist refusals, accent not in parent, tighten-only refusals, merge result, parent publish re-validation, invalid overlay blocks admission, limit of 10, no nesting
- [ ] T073 [US6] Implement `services/api/app/brandbook/editor/subbrands.py` (create, deactivate, overlay drafts through the same draft and publish flow) and the merge in `services/api/app/brand/service.py` (resolved `rubric.id` suffix, both versions pinned, `subbrand.overlay_invalid` warning)
- [ ] T074 [US6] Add sub-brand selection to the enterprise brief (`enterprise.brandId`) in the 006 Studio form `components/campaign/brief/` with admission check `SUBBRAND_OVERLAY_INVALID`, and include the sub-brand name in the Brand Knowledge query
- [ ] T075 [P] [US6] Components `components/brands/subbrand-list.tsx` and overlay editor mode in `rubric-editor.tsx`, with messages

**Checkpoint**: a "Prima Muda" run resolves the overlay.

---

## Phase 10: User Story 7 - Co-brand rules (Priority: P3)

**Goal**: Co-brand rules edited as brand data and consumed by 009 and 007.

**Independent Test**: quickstart section G step 3 and a co-brand compose on `dev` (reuses the session's single image run only if not already spent; otherwise compose from a prepared candidate per 009).

- [ ] T076 [US7] Implement `services/api/app/brandbook/editor/cobrand.py` (ranges, loosening rules) and the co-brand form `components/brands/cobrand-form.tsx`
- [ ] T077 [US7] Update 009 `services/api/app/composer/cobrand.py` to read `profile.cobrand` values (scale, placement, label key, palette share, claims) with its own defaults when absent, and refuse briefs with a partner when disabled (`COBRAND_DISABLED`) at admission
- [ ] T078 [US7] Implement the three co-brand checks `BRD-COB-01` to `BRD-COB-03` from `guardian-gate-catalog.patch.json` in the 007 code and rules evaluators, citing the rule ids in findings
- [ ] T079 [P] [US7] Tests `services/api/tests/brandbook/test_cobrand.py` (ranges, loosening, composer reads values, checks fire on fixture layout records)

---

## Phase 11: Polish and Cross-Cutting Concerns

- [ ] T080 [P] Extend `e2e/dev/happy-path.spec.ts`: for the enterprise path assert `brand_knowledge.context` status `ok` or `reused` on the single run, and ask one probe question in the panel (no image calls)
- [ ] T081 [P] Implement the remaining live checks in `services/api/scripts/brandbook_live_check.py` (6 probes, 3 out-of-scope questions from `tests/fixtures/brandbook/out_of_scope.json`, forced direct mode, no-transcript scan of Cosmos and App Insights custom dimensions, medians of Brand Knowledge, refine lookup and Ask first-token latency from App Insights for SC-002, SC-004 and SC-005) and wire it into the manual `live-checks` workflow
- [ ] T082 [P] Update docs: `docs/deployment/00-conventions.md` (per-tenant Foundry IQ names, `ent-<tenantId>/brandbooks/active/`, `ks-umkm-playbook`, `kb-umkm-playbook`), `docs/deployment/05-*.md` (provisioning step and roles), `docs/architecture/overall-flow.md` (ingestion and Ask diagrams), `.agent/docs/{architecture,agents-and-tools,backend,folder-structure}.md`, and the 001 privacy notice copy (brand book line)
- [ ] T083 [P] Accessibility and i18n pass on the new pages and panel (keyboard, focus ring, live region for streaming text, parity test `bun run test:i18n`) and the em dash check over code, messages, docs and specs
- [ ] T084 Run quickstart sections A to H on `dev` and record results in `.agent/memory/2026-09-30.md` and `.agent/memory/README.md`

---

## Dependencies and Execution Order

- Phase 1 (T001 to T010): no dependencies; all [P] except T008.
- Phase 2 (T011 to T023): after Phase 1; T012 before T013; T015 needs T011 and T016; T018 before T019; T023 before any story's cross-tenant tests.
- US1 (Phase 3) after Phase 2: T025 before T026; T027 and T028 before T029; T031 to T033 after T025 and T030.
- US2 (Phase 4) after Phase 2 and T029 (an active brand book on `dev`); T036 before T037; T037 before T038 and T039.
- US3 (Phase 5) after Phase 2 and T013; T045 before T046; T047 needs T016.
- US4 (Phase 6) after US1 to US3 (covers their objects); T054 after T012 for `t-bank-uji`.
- US8 (Phase 7): T055 to T058, T060 and T061 can start after Phase 2 in parallel with US1; T059 after T029; T062 after T061.
- US5 (Phase 8) after Phase 2 and T059 (seeded version to edit).
- US6 (Phase 9) after US5 (shared draft and publish flow).
- US7 (Phase 10) after US5.
- Polish last.

### Parallel Opportunities

- All Phase 1 tasks except T008.
- In Phase 2: T014, T016, T017, T021, T022 in parallel; T020 in parallel with T015 to T019.
- US8 seed data (T055 to T058) in parallel with US1 implementation.
- US3 UI (T050) in parallel with api tasks T045 to T048.
- US5 UI (T069, T070) in parallel with T064 to T067.

### Parallel Example: User Story 1

```text
T024 tenancy tests | T031 Server Actions + upload route | T032 components   (in parallel)
then T025 uploads > T026 validate > T027 indexing + T028 probes > T029 activate > T030 routes > T033 pages
```

## Implementation Strategy

### MVP First (User Stories 1 to 4 plus seed)

1. Phases 1 and 2 (registry and provisioning on `dev`).
2. US1 plus US8 seed data in parallel: activate the Nusantara Prima brand book, probe 6/6.
3. US2: cited brand knowledge in enterprise runs.
4. US3: "Tanya brand book" demo moment.
5. US4: isolation proof.
6. Stop and validate with quickstart sections A to E and H.

### Incremental Delivery

US5 (rubric editor), US6 (sub-brands), US7 (co-brand rules), then polish. If time runs short, follow the synthesis cut order: the rubric editor UI (T069 to T071) is cut before US7, keeping the api and seeded rubric.
