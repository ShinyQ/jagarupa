# Tasks: Campaign Library and MCP Server

**Input**: Design documents from `/specs/011-campaign-library-mcp/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md; features 001 to 010 merged (tenancy, `TenantContext`, caller trust, error envelope, audit, usage ledger, i18n, demo policy; `dev` with `ca-jr-mcp`, `mcp-api-key`, `jr-mcp`, MCP lint in CI; library, `assets-idx`, find similar service; brief, reference picking, G3 middleware, save hook; final gate; `composed_asset` and `validate_channel_spec` service; approval states, `add_approved`, audit chain).

**Tests**: Mandatory per constitution XIII and II: contract tests (tool schema lint and published-schema equality, tools hash, token schema, OpenAPI snapshots, merged brief and event patches, no `approved` property), tenant resolution matrix, approved-flag refusal, and cross-tenant negative tests for every tool and every campaign library operation, all on every PR without Azure. Other tests minimal (sanitizer table, limiter). Live checks on `dev` only (manual and merge). No mock mode.

**Organization**: Tasks are grouped by user story so each story can be implemented and demonstrated independently.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: US1 to US7 from spec.md

## Path Conventions

Web app at repo root (`app/`, `components/`, `lib/`, `messages/`), api in `services/api/`, MCP server in `services/mcp/`, shared contracts in `contracts/`, infra in `infra/`, e2e in `e2e/`.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Frozen contracts, configuration, error codes and message keys.

- [x] T001 [P] Copy `specs/011-campaign-library-mcp/contracts/mcp/{find_similar_assets,list_campaigns,save_asset,validate_channel_spec}.json` to `contracts/mcp/` (validate_channel_spec byte-identical to 009) and generate `contracts/mcp/tools.sha256` from the normalized four-tool list with `services/mcp/scripts/export_tools.py --hash-only`
- [x] T002 [P] Copy `final-asset.v1.schema.json`, `tenant-context-token.v1.schema.json` and `examples/` to `contracts/campaign-library/`
- [x] T003 [P] Apply `campaign-brief.v1.patch.json` to `contracts/campaign/campaign-brief.v1.schema.json` and `run-event.campaign-library.patch.json` to `contracts/events/run-event.v1.schema.json` (type enum, if/then data block, step phases) with the example in `contracts/events/examples/campaign.style_refs_selected.json`
- [x] T004 [P] Merge `openapi.campaign-library.yaml` into `contracts/openapi/api.snapshot.json` and create `contracts/openapi/internal-tools.snapshot.json` from `internal-tools.openapi.yaml`
- [x] T005 [P] Extend the 002 MCP lint in `scripts/contracts/mcp_lint.py` to also reject `not`, nullable types, missing `additionalProperties: false` on inputs, and output string properties named `*Url`, `*Path` or `tenant*`, and to reject any property named `approved`
- [x] T006 [P] Add 011 error codes (`CAMPAIGN_LIBRARY_NOT_FOUND`, `STYLE_REF_NOT_ELIGIBLE`, `STYLE_REF_LIMIT`, `SEARCH_UNAVAILABLE`, `TOOL_CALLER_FORBIDDEN`, `TENANT_CONTEXT_INVALID`) to `services/api/app/core/errors.py` and `messages/{id,en}.json` (`errors.*`)
- [x] T007 [P] Create `services/api/config/campaign_library.yaml` (topK max 12, style memory defaults, reason codes, occasion and goal label keys) and `services/mcp/config/{limits,tools}.yaml` per data-model section 10
- [x] T008 [P] Add message namespaces `campaignLibrary.*` (grid, filters, detail, reasons, empty state, similar, reuse) and `studio.styleRefs.*` to `messages/{id,en}.json` with natively written Bahasa copy and English
- [x] T009 Update `services/mcp/pyproject.toml` and `uv.lock` (`mcp==2.2.*`, `starlette`, `uvicorn`, `httpx`, `azure-identity`, `azure-keyvault-keys`, `azure-keyvault-secrets`, `pyjwt[crypto]`, `pyyaml`, `azure-monitor-opentelemetry`) and `services/api/pyproject.toml` (`azure-keyvault-keys`) with `uv add`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Infra additions, tenant resolution, the internal tool channel, the MCP server skeleton, the api MCP client and the shared contract and tenancy test harness. No user story starts before this phase is done.

- [x] T010 Update `infra/modules/app/mcp.bicep` (max replicas 1 on `dev`, settings `MCP_TENANT_KEY_SECRETS`, `MCP_SIGNER_KEY_ID`, `INTERNAL_API_URL`, `API_AUDIENCE`, `AZURE_KEY_VAULT_ENDPOINT`) and the api settings (`API_TOOL_CALLER_OIDS`, `MCP_SIGNER_KEY_ID`) in `infra/modules/app/api.bicep`; update the app settings tables in `docs/deployment/04-*.md`
- [x] T011 Create `infra/modules/security/keyvault-mcp.bicep`: EC P-256 key `mcp-tenant-context-signer` (non-exportable), Key Vault Crypto User on the key for `id-jr-api` and `id-jr-mcp`, Key Vault Secrets User on `mcp-key-*` for `id-jr-mcp`; Key Vault Crypto User on the key for the Operator principal (`dev` only, used by the live check); remove the `id-jr-mcp` data role assignments M1 to M5 from the 002 role module and update the role matrix in `docs/deployment/04-*.md`
- [x] T012 [P] Implement post-provision step `infra/hooks/postprovision.d/33_campaign_index.py` merging `assets-idx.campaign-fields.json` into `infra/data/search/assets-idx.json` and updating the index additively (no recreate)
- [x] T013 [P] Implement post-provision step `infra/hooks/postprovision.d/34_mcp_tenant_keys.py` creating `mcp-key-t-umkm-busari` when absent (value never printed) and the operator script `infra/scripts/mcp-tenant-key.sh create|rotate|list <tenantId>` (dual window, audit via api operator route)
- [x] T014 Implement `services/api/app/mcp_client/token_issuer.py` (ES256 via `CryptographyClient.sign` with `id-jr-api`, claims per `tenant-context-token.v1`, cache per (tenant, run) until 60 s before expiry, only from a `TenantContext`) and `services/api/app/tenancy/tool_context.py` (`ToolContext` from internal headers, caller oid in `API_TOOL_CALLER_OIDS`, workflow token re-verify with `tid` equal to `X-JR-Tool-Tenant`, tenant active check, system actor `mcp:<class>`)
- [x] T015 Add the caller guard to the api auth middleware in `services/api/app/tenancy/caller_trust.py`: MCP identity allowed only on `/internal/v1/tools/*`, web identity refused there (`TOOL_CALLER_FORBIDDEN`)
- [x] T016 Create `services/api/app/api/internal/tools.py` (four thin POST routes validating bodies against the frozen input schemas, returning output schemas) wired to service stubs that raise `NotImplementedError` until each story lands
- [x] T017 Implement the MCP server skeleton in `services/mcp/app/main.py` and `settings.py`: Starlette app with `/healthz` and `/mcp` (`MCPServer("jagarupa", ...)`, `streamable_http_app(stateless_http=True, json_response=True)`, `TransportSecuritySettings(allowed_hosts=MCP_ALLOWED_HOSTS, allowed_origins=[])`), middleware order per research R5, and the four tools registered from `app/tools/*.py` with the frozen `inputSchema` and `outputSchema` loaded from `contracts/mcp/` at startup, arguments validated against the frozen input schema (undeclared arguments refused as `BAD_ARGS`) before the handler forwards to `app/api_client.py`
- [x] T018 [P] Implement `services/mcp/app/auth/keys.py` (constant-time hash compare, workflow key list from `MCP_API_KEYS`), `auth/tenant_keys.py` (Key Vault secret refresh every 5 minutes, sha256 map), `auth/token.py` (JWK fetch by `kid`, current and previous version, one refresh on unknown `kid`, 30 s skew, audience and class checks) and `auth/caller.py` (class resolution, ambiguous caller refusal, per-class tool allow-list)
- [x] T019 [P] Implement `services/mcp/app/api_client.py` (Entra token for `API_AUDIENCE` with `id-jr-mcp`, internal headers, `traceparent` propagation, 10 s timeout, mapping api errors to tool `errorCode`)
- [x] T020 [P] Implement `services/mcp/app/sanitize.py` (strip control, invisible and bidirectional characters and markup, collapse whitespace, truncate to schema `maxLength`) and `services/mcp/app/limits.py` (token buckets per tenant, class and bucket, replica bucket, 429 with `Retry-After`)
- [x] T021 [P] Implement `services/mcp/app/telemetry.py` (server span `mcp.server {tool}` with extracted context, attributes per FR-030, metrics `jr.mcp.*`, no argument or result text, redacted headers)
- [x] T022 Implement `services/api/app/mcp_client/client.py` (httpx JSON-RPC over stateless streamable HTTP, `initialize` once with protocol `2025-11-25`, `tools/call`, headers `x-api-key` and `X-JR-Tenant-Context`, client span `mcp.client {tool}`, retry once on connect error), `hash_check.py` (compare `tools/list` with `contracts/mcp/tools.sha256`, disable and alert on drift) and `fallback.py` (`McpBackedServices` in-process fallback with `jagarupa.mcp.fallback`)
- [x] T023 [P] Contract tests in `services/mcp/tests/contract/test_published_schemas.py`: start the app in process, `tools/list` equals `contracts/mcp/*.json` after normalization, lint passes, hash equals `tools.sha256`, annotations as specified
- [x] T024 [P] Contract tests in `services/api/tests/contract/test_campaign_library_contracts.py`: token and final asset schemas with examples, merged brief and event schemas with examples, OpenAPI snapshot diffs (public and internal), no `approved` property in any 011 schema
- [x] T025 [P] Tenant resolution matrix tests in `services/mcp/tests/auth/test_caller_resolution.py`: missing key, wrong key, rotated key window, wrong Host (421), workflow without token, expired, not yet valid, wrong audience, wrong class, foreign `kid`, tenant key with token (ambiguous), tenant key calling `save_asset`, undeclared or tenant-like argument, oversized body (413)
- [x] T026 [P] Internal channel tests in `services/api/tests/tenancy/test_tool_context.py`: web identity on internal routes refused, MCP identity on public routes refused, workflow token `tid` mismatch refused, suspended tenant refused
- [x] T027 [P] Sanitizer table test `services/mcp/tests/sanitize/test_sanitize.py` and limiter test `services/mcp/tests/limits/test_limits.py`
- [x] T028 Create the cross-tenant harness `services/api/tests/tenancy/cross_tenant_tools.py` (two fixture tenants, recording test doubles for Search, Cosmos and Blob clients that assert the tenant filter on every call; used by every story's cross-tenant test)

**Checkpoint**: MCP server authenticates, resolves tenants and forwards; api accepts only the MCP identity on internal routes; contract and tenancy tests green.

---

## Phase 3: User Story 1 - The workflow saves final assets and finds style references through MCP, visible in the trace (Priority: P1) MVP

**Goal**: `save_asset` and scope `approved` `find_similar_assets` work end to end from the campaign workflow with fallback and joined spans.

**Independent Test**: quickstart section 3.

### Tests for User Story 1

- [x] T029 [P] [US1] Approved-flag refusal and idempotency tests in `services/api/tests/campaign_library/test_save_asset.py`: extra `approved` or `status` argument refused `BAD_ARGS`; stored doc never approved; same idempotency key returns same id and version; `blocked`, `missing`, not final-gated and replay composed assets refused `NOT_ELIGIBLE`; `reviewStatus` derivation table from 007 and 008 outcomes
- [x] T030 [P] [US1] Cross-tenant tests for `save_asset` and `find_similar_assets` scope `approved` in `services/api/tests/tenancy/test_tools_cross_tenant.py` (tenant A token with tenant B composed asset and asset ids returns `NOT_FOUND` or `ASSET_NOT_FOUND`; every search call carries A's filter)
- [x] T031 [P] [US1] Fallback and span test in `services/api/tests/mcp_client/test_fallback.py` (connect error, 5xx, timeout, 429 and hash drift route to in-process services; span attribute `jagarupa.mcp.fallback=true`; run not failed)

### Implementation for User Story 1

- [x] T032 [US1] Implement `services/api/app/campaign_library/final_assets.py` (`FinalAssetService.save(ctx, composedAssetId, idempotencyKey)`: eligibility, derived fields, deterministic id, Cosmos write with etag, audit `final_asset.saved`, index push of kind `final` through the 003 index client with `indexed` flag)
- [x] T033 [US1] Implement `services/api/app/campaign_library/search.py` (extend the 003 query builder for scopes `approved`, `library`, `saved`, filters, text hybrid plus semantic, asset vector plus text fusion, exclusions, reason codes, score normalization) and `CampaignLibraryService.find_similar` in `service.py`
- [x] T034 [US1] Implement `services/api/app/campaign_library/style_memory.py` (`StyleMemory.pick(ctx, brief, brand, n)`: label-based query, brand filter from context, map `composed` to sibling `base`, exclude pins, recency tie-break)
- [x] T035 [US1] Wire internal routes `save_asset` and `find_similar_assets` in `services/api/app/api/internal/tools.py` to the services (workflow only for save; brand filter taken from the run in `ToolContext`)
- [x] T036 [US1] Implement MCP tool handlers `services/mcp/app/tools/save_asset.py` and `find_similar_assets.py` (argument semantic checks such as exactly one of `queryText` or `assetId`, sanitization of outputs, error mapping)
- [x] T037 [US1] Update the 006 save executor `services/api/app/campaign/executors/save.py` to call `save_asset` through `McpBackedServices` for every composed asset before the 010 approval hook creates the request, emitting step phase `save.mcp`
- [x] T038 [US1] Update the 006 reference executor `services/api/app/campaign/executors/references.py` to fill style slots per FR-042 (pins, then style memory via `find_similar_assets` through `McpBackedServices`, then 006 fallback), enforce `base` role only, record `campaign.styleRefs`, emit `campaign.style_refs_selected`, audit `campaign.style_refs_used`, and add the style references with their source to the 010 asset audit record builder (`services/api/app/audit/record_builder.py`, additive section) (FR-045)
- [x] T039 [US1] Implement the 010 decision listener `services/api/app/campaign_library/listener.py` updating `final_asset.approvalState` and the `final` index entry from 010 decision events only
- [x] T040 [US1] Extend the 003 reconciler in `services/api/app/library/reconciler.py` to repair `final` and `approved_campaign` entries (FR-047) and to re-push `indexed: false` final assets within 10 minutes
- [x] T041 [US1] Add alert rules A17 (tool list drift) and A18 (more than 5 fallbacks in 15 minutes) to `infra/modules/monitoring/alerts.bicep` and document them in `docs/deployment/08-*.md`

**Checkpoint**: a real run on `dev` saves via MCP and shows the joined spans; fallback proven by the in-process test.

---

## Phase 4: User Story 2 - Every tool is tenant-isolated and authenticated (Priority: P1)

**Goal**: complete the isolation proof for all four tools on PR and live.

**Independent Test**: quickstart sections 1 and 6.

- [x] T042 [P] [US2] Extend `services/api/tests/tenancy/test_tools_cross_tenant.py` to `list_campaigns`, `validate_channel_spec` (foreign image reference, path traversal, foreign composed asset id) and `find_similar_assets` scopes `library` and `saved`, for both caller classes
- [x] T043 [P] [US2] End-to-end in-process test `services/mcp/tests/tenancy/test_tools_via_mcp.py` running the MCP app against the api tool routes in process (ASGI transport) with the harness from T028, proving the tenant flows only from token or key for every tool
- [x] T044 [US2] Implement `services/api/scripts/mcp_live_check.py` (live matrix on `dev`: tenant key of `t-umkm-busari` and workflow token of tenant B (the second UMKM test tenant), plus tenant B's `dev`-only tenant key and a workflow token of `t-umkm-busari`, against every tool, refusal cases, p95 latency per tool and caller class reported against SC-005, no image generation, `--plant-injection` mode for US6) and add it to the CD workflow's post-deploy smoke step in `.github/workflows/deploy.yml` (merge and manual only)

**Checkpoint**: SC-001 and SC-002 verified on PR and on `dev`.

---

## Phase 5: User Story 3 - People browse the approved campaign library with filters (Priority: P1)

**Goal**: "Kampanye" grid, filters and detail in the seller app (mobile-first, also on desktop).

**Independent Test**: quickstart section 4 steps 1 and 2.

### Tests for User Story 3

- [x] T045 [P] [US3] Cross-tenant tests for `GET /api/v1/campaign-library/campaigns`, `GET .../campaigns/{campaignId}` and cover read links in `services/api/tests/tenancy/test_campaign_library_cross_tenant.py`

### Implementation for User Story 3

- [x] T046 [US3] Implement `CampaignLibraryService.list` and `get` in `services/api/app/campaign_library/service.py` and `labels.py` (read model per data-model section 4 from `campaign_result`, approved `composed_asset`, 010 decisions roles only, keyset cursor, sanitized labels, count capped at 1000)
- [x] T047 [US3] Implement public routes in `services/api/app/api/v1/campaign_library.py` (list, detail with allowed actions and audit link per 010 permissions, read links via the 001 helper)
- [x] T048 [US3] Implement the `list_campaigns` internal route and MCP handler `services/mcp/app/tools/list_campaigns.py` over the same service (no links in output)
- [x] T049 [P] [US3] Implement Server Actions `lib/actions/campaign-library/{campaigns,detail}.actions.ts` returning `ActionResult` via `internalFetch`
- [x] T050 [P] [US3] Build components `components/campaign-library/{campaign-card,campaign-grid,campaign-filters,campaign-detail,empty-state}.tsx` (Fluent 2 pure flat, `data-table-shell` and `pagination-bar` for the wide-screen list view, filter sheet on mobile, alt text from captions, badges with text not color alone)
- [x] T051 [US3] Add pages `app/(seller)/app/campaigns/{page.tsx,[campaignId]/page.tsx}` (reached from the library "Foto | Kampanye" tab switcher; responsive for desktop, no console route), plus nav entries in `lib/nav/`
- [x] T052 [US3] Extend 010 `services/api/app/library/approved.py` (`add_approved`) to fill `approvedRole`, `campaignId`, `runId`, `candidateId`, `composedAssetId`, `channelId`, `occasion`, `goal`, `brandId`, `presetId`, `approvedAt`, `finalScore`, `campaignLabel` on both entries

**Checkpoint**: the seller app lists, filters and opens approved campaigns of the session tenant only, on phone and desktop.

---

## Phase 6: User Story 4 - "Mirip ini", reuse as style reference and style memory (Priority: P2)

**Goal**: similar strip, "Pakai gayanya" and the Studio style section.

**Independent Test**: quickstart section 4 step 1 and 3.

### Tests for User Story 4

- [x] T053 [P] [US4] Cross-tenant and eligibility tests in `services/api/tests/tenancy/test_style_refs_cross_tenant.py`: `POST .../similar`, `GET .../style-memory/preview` and brief admission with pins of another tenant, other brand, deleted or composed-only assets (`STYLE_REF_NOT_ELIGIBLE`, `STYLE_REF_LIMIT`)
- [x] T054 [P] [US4] Base-only test in `services/api/tests/campaign_library/test_base_only_refs.py`: reference sets built from pins and memory contain only `base` role assets, never `composed` or `logo` (SC-008)

### Implementation for User Story 4

- [x] T055 [US4] Implement public routes `POST /api/v1/campaign-library/similar` and `GET .../style-memory/preview` in `services/api/app/api/v1/campaign_library.py` over `find_similar` and `StyleMemory`
- [x] T056 [US4] Implement brief pin validation and base mapping in `services/api/app/campaign/admission.py` (006 additive: `styleReferenceAssetIds`, `styleMemory`)
- [x] T057 [P] [US4] Implement Server Actions `lib/actions/campaign-library/{similar,style-memory}.actions.ts` and add `POST /api/v1/campaign-library/similar` to the read-equivalent list in `lib/demo/demo.config.ts`
- [x] T058 [P] [US4] Build `components/campaign-library/{similar-strip,reuse-style-button}.tsx` (reason labels from `campaignLibrary.reasons.*`, scope switch to library, reuse visible only with campaign create permission)
- [x] T059 [US4] Build `components/campaign/brief/style-references.tsx` in the 006 Studio brief (mobile-first, also on desktop; pinned thumbnails "Dipilih", memory preview "Dari kampanye sebelumnya", toggle, remove pin, no-approved state) and prefill from "Pakai gayanya" via a `styleRef` query parameter resolved server-side
- [x] T060 [US4] Show style references and their source in the 006 run timeline and result views (`components/campaign/timeline/*`) from `campaign.style_refs_selected`

**Checkpoint**: a new brief with one pin and memory on produces the expected reference set.

---

## Phase 7: User Story 5 - Foundry playbook agent and other MCP clients (Priority: P2)

**Goal**: `jr-mcp` bound to the `t-umkm-busari` tenant key with read-only tools, attached to `jr-playbook-agent` (008) behind approval `always`.

**Independent Test**: quickstart section 5.

- [x] T061 [US5] Implement `infra/hooks/postprovision.d/35_foundry_jr_mcp.py` (update `jr-mcp` connection to target `/mcp` with custom key `x-api-key` from `mcp-key-t-umkm-busari`; if `jr-playbook-agent` (008) exists, set its MCP tool `server_label=jagarupa_campaigns`, `allowed_tools` = three read tools, `require_approval=always`; otherwise print a warn line), idempotent; add a test in `services/api/tests/campaign_library/test_playbook_approval_gate.py` that the 008 in-app agent client answers every `jagarupa_campaigns` approval request with `approve=false` (US5 scenario 6)
- [x] T062 [US5] Implement connection-class screening in `services/api/app/campaign_library/screening.py` (Prompt Shields `text:shieldPrompt` over captions, labels and product names as documents, chunked, drop attacked items with `droppedForSafety`, fail closed by withholding text, usage ledger entries) and apply it in the internal routes for caller class `connection`
- [x] T063 [US5] Document the `jr-playbook-agent` (008) attachment, the approval gate and `jr-guardrail` tool controls in `docs/deployment/05-*.md` and `.agent/docs/agents-and-tools.md` (MCP section: tools, caller classes, keys, connection)

**Checkpoint**: Foundry (or an MCP client with the tenant key) lists 3 tools and reads only `t-umkm-busari`'s campaigns; the in-app "Tanya aturan" path never calls them.

---

## Phase 8: User Story 6 - Tool outputs are screened, bounded and rate-limited (Priority: P2)

**Goal**: G3 on the workflow path for MCP tools, Art Director tool option, limits proven.

**Independent Test**: quickstart section 7.

- [x] T064 [US6] Register the 006 G3 function middleware (`services/api/app/campaign/guardrails/tool_output.py`) for MCP tool outputs and for style memory captions injected into Art Director prompts; drop attacked items with timeline note and `safety.g3_dropped`; withhold text when screening fails
- [ ] T065 [US6] (deferred: needs tool support in the shared 006 `StructuredAgent`; flag `CAMPAIGN_ART_DIRECTOR_MCP_TOOLS` stays off; style memory captions already reach the Art Director through G3) Add the optional Art Director MCP tool in `services/api/app/campaign/agents/art_director.py` (`MCPStreamableHTTPTool` with `header_provider` injecting the workflow key and token, `allowed_tools` find and list only, `approval_mode="never_require"`, `load_prompts=False`, 10 s timeout, per-candidate budget 2), behind config flag `campaign.artDirectorMcpTools` (default on for `dev`)
- [x] T066 [P] [US6] Test `services/api/tests/campaign_library/test_g3_mcp.py`: planted instruction text in a tool result is dropped before the model call (middleware unit with recorded Prompt Shields response fixture), fail-closed path withholds text

**Checkpoint**: planted injections never reach a model on either path; bursts are refused per tenant.

---

## Phase 9: User Story 7 - validate_channel_spec over MCP (Priority: P3)

**Goal**: 009 service exposed unchanged.

**Independent Test**: quickstart section 5 step 2 plus a direct tool call compared with the in-app check.

- [x] T067 [US7] Wire the `validate_channel_spec` internal route to 009 `ChannelCheckService.validate` with the `ToolContext` tenant (image refs resolved through the tenant blob path helper only) and implement `services/mcp/app/tools/validate_channel_spec.py` (frozen schema, tool errors with `errorCode` text, transport size guard message pointing to `imageRef`)
- [x] T068 [P] [US7] Equality test `services/api/tests/campaign_library/test_validate_parity.py`: tool output equals the 009 service output for the same fixture input; unknown channel returns `BAD_ARGS` without internal details

---

## Phase 10: Polish and Cross-Cutting Concerns

- [x] T069 [P] Add `services/api/scripts/replay_save.py <runId>` (operator-only, re-runs the save step for a finished run through `McpBackedServices`, idempotent) used by quickstart section 3
- [x] T070 [P] Add the e2e assertion to `e2e/dev/happy-path.spec.ts`: after the scripted 010 approval, the campaign appears in "Kampanye" and Application Insights has `mcp.server save_asset` for the run (query via the existing e2e telemetry helper)
- [x] T071 [P] Update `.agent/docs/architecture.md`, `.agent/docs/folder-structure.md`, `docs/architecture/overall-flow.md` (MCP caller classes and internal tool hop) and `docs/deployment/00-conventions.md` (new Key Vault key and tenant key secrets, mcp max replicas on `dev`)
- [x] T072 [P] Accessibility and i18n pass on the new pages (keyboard, focus ring, 44 px targets, alt text, parity test `bun run test:i18n`) and the em dash check over code, messages, docs and specs
- [x] T073 [P] Add operator script `services/api/scripts/eval_style_memory.py` (A/B of 10 briefs for one brand with at least 3 approved campaigns, style memory on versus off, brand rubric scores from 007, pass rule for SC-009; manual only, prints the image run count before starting)
- [ ] T074 (needs Azure: after the RBAC grant #30) Run quickstart sections 1 to 7 on `dev` and record results in `.agent/memory/2026-09-30.md` and `.agent/memory/README.md`

---

## Dependencies and Execution Order

- Phase 1 (T001 to T009): no dependencies; all [P] except T009.
- Phase 2 (T010 to T028): after Phase 1; T014 before T016 and T022; T017 after T018 to T021; T023 after T017; T043 needs T028.
- US1 (Phase 3) after Phase 2; it is the MVP.
- US2 (Phase 4) after US1 handlers exist for save and find; T042 also needs T048 and T067 for full coverage (run its last cases after US3 and US7).
- US3 (Phase 5) after Phase 2; T052 before T046 is useful for real data but not required for tests.
- US4 after US1 (T033, T034) and US3 (components).
- US5 after US3 (list tool) and T062.
- US6 after US1; T065 after T064.
- US7 after Phase 2.
- Polish last.

### Parallel Opportunities

- All Phase 1 tasks except T009.
- In Phase 2: T012, T013, T018 to T021, T023 to T027 in parallel after T010 and T011 start.
- US3 UI tasks (T049, T050) in parallel with api tasks (T046 to T048).
- US5 and US7 in parallel with US4.

### Parallel Example: User Story 3

```text
T045 cross-tenant tests | T049 Server Actions | T050 components   (in parallel)
then T046 service > T047 routes > T048 tool > T051 pages
```

## Implementation Strategy

### MVP First (User Stories 1 to 3)

1. Phases 1 and 2.
2. US1: save and style memory through MCP with fallback and trace.
3. US2: isolation proof on PR and `dev`.
4. US3: "Kampanye" in the seller app (phone and desktop).
5. Stop and validate with quickstart sections 1, 3, 4 and 6.

### Incremental Delivery

US4 (style reuse), then US5 (Foundry connection), US6 (Art Director tools and screening proof), US7 (validate tool), then polish.

## Implementation notes (2026-09-30)

- Paths adapted to the real layout: caller guard in `services/api/app/core/caller_auth.py` (T015); Key Vault module `infra/modules/app/keyvault-mcp.bicep` (T011); post-provision steps `33-campaign-index.py`, `34-mcp-tenant-keys.py`, `35-foundry-jr-mcp.py` (hyphen naming of 003); MCP lint extended in `scripts/lint-mcp-schemas.mjs` (T005); alerts in `infra/modules/ops/alerts.bicep` (T041).
- 010 is not merged: T039 and T052 are delivered as the interfaces 010 calls (`CampaignLibraryService.on_decision`, `CampaignLibraryService.campaign_fields`); approved campaign records are 003 `library_asset` docs with `kind: approved_campaign` and the data-model section 3 fields. The FR-045 style references are written into the 006 audit record (`styleRefs`) until the 010 record builder exists.
- 009 is not merged: `validate_channel_spec` delegates to `app.campaign_library.channel_check.register(impl)` (503 `CHANNEL_CHECK_UNAVAILABLE` until 009 registers). Composed asset ids use `ca-` (009) while the 006 `campaign-result.v1` pattern for `composedAssetIds` is `^a-`; 009 must align that pattern.
- 008 is not merged: the in-app client denial is `app.campaign_library.playbook_gate.approval_decision` (T061).
- T043: forwarding tests live in `services/mcp/tests/tenancy/` against a fake api (separate uv projects); api-side isolation is covered by `services/api/tests/tenancy/test_tools_cross_tenant.py`.
- Public operation id `findSimilarCampaignLibraryAssets` (the fragment's `findSimilarLibraryAssets` collides with 003).
