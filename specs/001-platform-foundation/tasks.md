---

description: "Task list for 001 platform foundation"
---

# Tasks: Platform Foundation

**Input**: Design documents from `/specs/001-platform-foundation/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: Per the constitution (XIII), contract tests (OpenAPI snapshot, SSE event schema, MCP `anyOf` lint) and cross-tenant negative tests (II) are MANDATORY and included. Other tests are limited to the credits and fair-queue invariants that the spec's success criteria measure (SC-008, SC-009). No mock mode: runtime validation uses the real `dev` environment (quickstart); repository test doubles exist only under `services/api/tests/`.

**Organization**: Tasks are grouped by user story (spec.md US1 to US9) so each story can be implemented and verified independently after the foundational phase.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (US1 to US9)

## Path Conventions

Web app at repository root (`app/`, `components/`, `lib/`, `messages/`), api in `services/api/`, repo-level frozen contracts in `contracts/`, CI scripts in `scripts/` (plan.md, Project Structure).

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Dependencies, config files and frozen contracts in place.

- [ ] T001 Update `services/api/pyproject.toml`: rename project to `jagarupa-api`, remove `agent-framework-anthropic`, `agent-framework-bedrock`, `agent-framework-declarative`, `agent-framework-openai`, `python-multipart`; add `azure-storage-blob`, `PyJWT[crypto]`, `azure-monitor-opentelemetry`, `jsonschema`; add dev group `pytest`, `pytest-asyncio`, `httpx`; run `uv lock`
- [ ] T002 [P] Update `package.json`: rename to `jagarupa-web`, add `next-intl` and dev `eslint-plugin-i18next`; remove `@assistant-ui/*`, `mermaid`, `react-shiki`, `katex`, `rehype-katex`, `remark-math` once unused; set `gen:api` to `openapi-typescript contracts/openapi/api.snapshot.json -o lib/api-client/generated/schema.d.ts`; run `bun install`
- [ ] T003 [P] Copy frozen contracts from `specs/001-platform-foundation/contracts/` to `contracts/events/run-event.v1.schema.json` and `contracts/events/examples/*.json`; create empty `contracts/mcp/.gitkeep` and `contracts/README.md` (evolution rules from the spec contracts README)
- [ ] T004 [P] Create tier config `services/api/config/tiers.yaml` (weights, maxActiveRuns, maxQueuedRuns, freeGrantCredits, runKindPrices `self_test: 1`) per research R10
- [ ] T005 [P] Create engine catalog `services/api/config/image_engines.yaml` (gpt-image-2 default, gpt-image-2.5-flare, FLUX.2-pro, MAI-Image-2.6-Flash preview, gpt-image-2.5-sunburst enterprise) per data-model configuration data
- [ ] T006 [P] Create `messages/id.json` and `messages/en.json` with namespaces `common`, `auth`, `seller`, `console`, `runs`, `tenancy`, `errors` (every code in `contracts/error-codes.md` under `errors.*`)
- [ ] T007 [P] Create `scripts/check-no-em-dash.sh` (fails on U+2014 in tracked text files under `app`, `components`, `lib`, `messages`, `services/api/app`, `docs`, `specs`, `contracts`, `.agent/docs`)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Api core (config, errors, caller trust, tenant context, Cosmos repositories, telemetry), web core (session, internalFetch, i18n, surface layouts). No user story work starts before this checkpoint.

- [ ] T008 Rewrite `services/api/app/core/config.py`: JagaRupa settings (Cosmos endpoint and container names from data-model, `API_AUDIENCE`, `API_TRUSTED_CALLER_OIDS`, `SELLER_ALLOWLIST`, `DEMO_LOGIN_ENABLED`, `IMAGE_*`, `RUN_GLOBAL_CONCURRENCY`, `RUN_STREAM_MAX_SECONDS=200`, reasoning effort settings); remove multi-provider and `SKIP_DATABASE` settings; validators refuse `max`, Sol above `high`, and any `gpt-6-astra` deployment (FR-061, research R16); `JR_EXPORT_OPENAPI=1` relaxes required Azure settings only for snapshot export (FR-060)
- [ ] T009 [P] Implement error envelope and codes in `services/api/app/core/errors.py` (`JrError`, exception handlers, codes and HTTP statuses from `contracts/error-codes.md`)
- [ ] T010 [P] Implement caller token verification in `services/api/app/core/caller_auth.py` (Entra JWKS, issuer, audience `API_AUDIENCE`, `oid` in `API_TRUSTED_CALLER_OIDS`; then parse `X-JR-User-Id`, `X-JR-Tenant-Id`, `X-JR-Demo`) per research R1
- [ ] T011 [P] Implement telemetry setup in `services/api/app/core/telemetry.py` (`configure_azure_monitor` when connection string set, `span()` helper enforcing `jagarupa.*` attributes and no PII) per research R18
- [ ] T012 Rewrite `services/api/app/db/cosmos.py`: keyless `CosmosClient` with `DefaultAzureCredential`, container handles for `tenants`, `users`, `runs`, `events`, `usage_ledger`, `audit`, hierarchical partition key helpers; remove template containers
- [ ] T013 Implement tenancy models in `services/api/app/tenancy/models.py` (Tenant, TenantSettings, Membership, User, PendingIndex, Role, Tier, permission matrix from data-model)
- [ ] T014 Implement repository protocols and Cosmos implementations in `services/api/app/tenancy/repository.py` (TenantRepository, MembershipRepository, UserRepository; every tenant-owned call takes `TenantContext`; no cross-partition queries on user paths) per research R5
- [ ] T015 [P] Implement audit writer in `services/api/app/tenancy/audit.py` (`audit.record(ctx, action, target, before, after)` into `audit` HPK `/tenantId,/id`)
- [ ] T016 Implement `TenantContext` FastAPI dependency in `services/api/app/tenancy/context.py` (from verified caller headers only, loads active membership and tenant, refuses suspended tenants and inactive memberships, exposes roles and `require(permission)`; demo defense in depth per research R17) (FR-016 to FR-018)
- [ ] T017 Rewrite `services/api/main.py` and `services/api/app/api/v1/router.py`: lifespan (config validation, Cosmos init, restart recovery hook placeholder, telemetry), mount new routers only, keep `/health`; delete `services/api/app/api/deps.py` `X-User-Id` helper
- [ ] T018 [P] Create OpenAPI export script `services/api/scripts/export_openapi.py` writing sorted `contracts/openapi/api.snapshot.json`, and contract test `services/api/tests/contract/test_openapi_snapshot.py` diffing live vs committed (FR-055)
- [ ] T019 [P] Create test fixtures `services/api/tests/conftest.py`: in-process test doubles of the repository protocols, caller-token override, `client_for(tenant, user, roles, demo)` factory, two tenants A (umkm) and B (enterprise)
- [ ] T020 Rewrite session handling in `lib/actions/auth/auth.repository.ts` and `lib/types/session.ts`: cookie `jr_session` with `{v, userId, provider, email, name, activeTenantId, demo, iat, exp}`, 7 day TTL, 12 hour demo TTL, `writeSession`, `switchActiveTenant`, demo invalidation when flag off (research R2); update `app/api/v1/auth/logout/route.ts` to clear `jr_session` and redirect to `/login` (FR-012)
- [ ] T021 Rewrite `lib/api-client/internal-fetch.ts`: acquire web caller token with `DefaultAzureCredential` for `API_AUDIENCE` (cached), build fresh `Authorization`, `X-JR-User-Id`, `X-JR-Tenant-Id`, `X-JR-Demo`, `X-Request-Id` from the session, drop any inbound `X-JR-*`, keep `assertDemoCanWrite`; update `lib/bff/proxy.ts` to use these headers and support `Last-Event-ID` passthrough in stream mode
- [ ] T022 [P] Configure next-intl in `lib/i18n/request.ts`, `lib/i18n/locale.ts` (cookie `jr_locale`, tenant default, fallback `id`) and `lib/i18n/format.ts` (Rp formatter `Rp25.000`, dates) and wire `NextIntlClientProvider` plus `lang` attribute in `app/layout.tsx` (FR-033 to FR-036)
- [ ] T023 [P] Implement tenant context Server Action `lib/actions/tenancy/tenancy.actions.ts` `getTenantContext()` calling `GET /api/v1/me`, returning `ActionResult` with tenant, tier, roles, permissions, memberships
- [ ] T024 Implement `GET /api/v1/me` in `services/api/app/api/v1/me.py` (MeResponse per `contracts/openapi.yaml`)
- [ ] T025 Create surface layouts `app/(seller)/app/layout.tsx` and `app/(console)/console/layout.tsx`: call `getTenantContext()`, redirect to `/login`, `/no-access`, or the surface matching the tier (FR-027); root `app/page.tsx` redirects by tier
- [ ] T026 [P] Create seller shell components `components/seller/seller-header.tsx` and `components/seller/bottom-nav.tsx` (Beranda, Proses, Akun; 44px targets; localized labels) and `lib/nav/seller-menu.ts` (FR-028)
- [ ] T027 [P] Trim console shell: `components/layout/{app-shell,sidebar,topbar,command-palette,user-menu}.tsx` and `lib/nav/{static-menu,sections,resolve-menu,shell-meta,breadcrumbs}.ts` to Beranda, Proses, Pengaturan, Anggota (Admin only), localized, no `Sparkles` or AI-magic icons (FR-029, FR-030)
- [ ] T028 [P] Create shared components `components/layout/language-toggle.tsx` and `components/layout/tenant-switcher.tsx` (lists memberships from context; calls switch action from US1)
- [ ] T029 Create idempotent seeding script `services/api/scripts/seed_demo_tenants.py`: `t-umkm-busari` (umkm, "Bu Sari", 200 credits), `t-bank-nusantara-prima` (enterprise, 1000 credits), demo user `u-demo` memberships (owner; marketing + compliance), optional `--admin <email>` pending Admin for Nusantara Prima (FR-023, FR-008); replace `services/api/scripts/sync_cosmos.py` to reconcile the six containers

**Checkpoint**: api starts against `dev`, `/api/v1/me` works for a seeded identity, both surfaces render an empty localized shell.

---

## Phase 3: User Story 1 - Demo login and tenant switch (Priority: P1) 🎯 MVP

**Goal**: Judge signs in with demo login, lands on Bu Sari's seller home, switches to Nusantara Prima console and back.

**Independent Test**: quickstart section B.

- [ ] T030 [P] [US1] Cross-tenant test for switching in `services/api/tests/tenancy/test_switch.py`: switch to a tenant without membership refused; demo switch limited to the two demo tenants; body/header tenant injection ignored
- [ ] T031 [US1] Implement `POST /api/v1/me/active-tenant` in `services/api/app/api/v1/me.py` (validate active membership, demo restriction, audit `tenant.switched`, `jr.tenant.switch` span, return MeResponse) and `POST /api/v1/audit/demo-refusal` in `services/api/app/api/v1/audit.py` (demo sessions only, records `demo.refused`; included in the OpenAPI snapshot)
- [ ] T032 [US1] Implement demo identity resolution in `services/api/app/api/v1/identity.py` for `provider=demo` (upsert `u-demo`, return memberships and active tenant `t-umkm-busari`)
- [ ] T033 [US1] Update demo config `lib/demo/demo.config.ts` (identity `u-demo`, "Juri Demo", write allowlist: `POST /api/v1/runs`, `POST /api/v1/runs/{id}/cancel`, `POST /api/v1/me/active-tenant`, plus the internal `POST /api/v1/audit/demo-refusal` reporter) and `lib/demo/demo.ts`; refusals send a fire-and-forget `POST /api/v1/audit/demo-refusal` and a `jagarupa.demo_refused` span (FR-009, FR-063, research R17)
- [ ] T034 [US1] Update demo route `app/api/v1/auth/demo/route.ts` to resolve identity via the api and write `jr_session` with `activeTenantId=t-umkm-busari`, 403 when flag off (FR-007)
- [ ] T035 [US1] Implement `switchTenantAction` in `lib/actions/auth/auth.actions.ts` (calls api, reissues cookie, redirects to the surface of the new tier within 3 s) and connect `components/layout/tenant-switcher.tsx`
- [ ] T036 [US1] Rebuild sign-in page `app/(public)/login/page.tsx` and `app/(public)/login/login-client.tsx`: options Microsoft (bank), email one-time code, Google, demo (hidden when flag off), language toggle, processing-outside-Indonesia notice; remove email/password form (FR-004)
- [ ] T037 [P] [US1] Create minimal seller home `app/(seller)/app/page.tsx` (tenant name, credit balance, recent runs, empty/loading/error states) and console home `app/(console)/console/page.tsx` (same data, formal register) (FR-003)
- [ ] T038 [P] [US1] Create `app/(public)/no-access/page.tsx` (localized guidance, sign-out, language toggle) (FR-011)

**Checkpoint**: US1 demo flow works end to end against `dev`.

---

## Phase 4: User Story 2 - Tenant isolation (Priority: P1)

**Goal**: No request can read or change another tenant's data; tenant only from the verified session.

**Independent Test**: `uv run pytest -q tests/tenancy` plus quickstart section D.

- [ ] T039 [P] [US2] Cross-tenant negative suite `services/api/tests/tenancy/test_isolation.py`: for every `/api/v1` operation, tenant A session with tenant B ids in path, body, query and extra headers gets 404/403 or A-only data; missing or invalid caller token gets 401 before data access (FR-016, FR-017, SC-002)
- [ ] T040 [P] [US2] Membership revocation test `services/api/tests/tenancy/test_revocation.py`: removed or suspended membership refused on the next request (FR-018)
- [ ] T041 [P] [US2] Implement Blob path helper and per-blob SAS in `services/api/app/tenancy/blob_paths.py` (UMKM prefix, enterprise container, `..` rejection, 15 minute user delegation SAS after tenant check) (FR-020, research R6)
- [ ] T042 [P] [US2] Blob helper tests `services/api/tests/tenancy/test_blob_paths.py` (tenant A cannot resolve or sign tenant B paths; traversal rejected)
- [ ] T043 [US2] Add a repository guard test `services/api/tests/tenancy/test_repository_guard.py` asserting every tenant-owned repository method requires `TenantContext` and uses the tenant partition (FR-019, FR-021)
- [ ] T044 [US2] Add live marker config in `services/api/pytest.ini` (`live` marker, skipped unless `JR_LIVE_TESTS=1`) so the same tenancy suite runs against `dev` Cosmos on main

**Checkpoint**: isolation suite green in CI.

---

## Phase 5: User Story 3 - Run lifecycle with resumable SSE (Priority: P1)

**Goal**: `POST /runs` returns 202, events persisted with monotonic seq, SSE resumable through the BFF, closes at about 200 s.

**Independent Test**: quickstart section C.

- [ ] T045 [P] [US3] Contract test `services/api/tests/contract/test_event_schema.py`: validate `contracts/events/examples/*.json` and all events emitted by a self-test run (test doubles) against `contracts/events/run-event.v1.schema.json`; negative cases (unknown type, bad payload) fail (FR-042, FR-056)
- [ ] T046 [P] [US3] Cross-tenant run tests `services/api/tests/tenancy/test_runs_isolation.py`: tenant A cannot get status, stream events, cancel or list tenant B runs (404) (FR-044)
- [ ] T047 [P] [US3] Implement run models in `services/api/app/runs/models.py` (Run, RunState transitions, CreateRunRequest, RunAccepted) per data-model
- [ ] T048 [P] [US3] Implement run kind protocol and registry in `services/api/app/runs/kinds/base.py` (`validate_input`, `estimate_credits`, `gate_text`, `execute(ctx, emit, cancelled)`)
- [ ] T049 [P] [US3] Implement self-test kind in `services/api/app/runs/kinds/self_test.py` (ticks every `intervalSeconds` for `durationSeconds`, `run.progress` with `runs.selfTest.tick` message key, no model calls) (FR-047)
- [ ] T050 [US3] Implement event store in `services/api/app/runs/events.py` (per-run lock, `seq = last + 1`, create doc `<runId>:<seq>`, 16 KB payload cap, publish to in-memory subscribers, envelope builder v1) (FR-041, FR-042)
- [ ] T051 [P] [US3] Implement G1 input gate hook in `services/api/app/guardrails/input_gate.py` (`InputGate` protocol, `AllowAllGate` `g1-noop-1`, 5 s timeout wrapper, fail closed `G1_UNAVAILABLE`) (FR-053, FR-054)
- [ ] T052 [P] [US3] Implement credits ledger core in `services/api/app/credits/ledger.py` and `services/api/app/credits/repository.py` (balance doc with ETag `If-Match` retries, entries grant/reserve/settle/refund/adjust, `reserve`, `settle`, `refund`) and pricing lookup in `services/api/app/credits/pricing.py` (FR-048, FR-049, FR-052)
- [ ] T053 [P] [US3] Implement weighted fair queue in `services/api/app/queue/fair_queue.py` (virtual finish time, global and per-tenant concurrency and queue caps from tier config, `enqueue`, `acquire`, `release`, `cancel`, position callbacks) (FR-051, research R11)
- [ ] T054 [US3] Implement run registry and service in `services/api/app/runs/registry.py` and `services/api/app/runs/service.py` (admission order: context, permission, G1, reserve, enqueue; persist `queued`; `run.accepted`; background task: `status.waiting_quota`, `run.started`, execute, settle, exactly one terminal event; spans `jr.run.admit`, `jr.run.execute`, `jr.queue.wait`, `jr.credits.*` with `jagarupa.*` attributes; audit `g1.blocked`) (FR-038 to FR-040, FR-062, FR-063)
- [ ] T055 [US3] Implement SSE in `services/api/app/runs/sse.py` (ownership check first, `Last-Event-ID` parse, replay then live, ping 15 s, `retry: 1000`, close at `RUN_STREAM_MAX_SECONDS` or terminal, 410 on expired history) (FR-043, research R7)
- [ ] T056 [US3] Implement restart recovery in `services/api/app/runs/recovery.py` and call it from the lifespan in `services/api/main.py` (queued/running to failed `SYSTEM_RESTART`, terminal event, refund) (FR-046)
- [ ] T057 [US3] Implement endpoints in `services/api/app/api/v1/runs.py`: `POST /runs` (202), `GET /runs`, `GET /runs/{runId}`, `POST /runs/{runId}/cancel`, `GET /runs/{runId}/events` per `contracts/openapi.yaml` (FR-044, FR-045)
- [ ] T058 [US3] Create BFF SSE route `app/api/v1/runs/[id]/events/route.ts` via `proxyToBackend` stream mode (forward `Last-Event-ID`, `dynamic = "force-dynamic"`, no buffering headers, 210 s timeout)
- [ ] T059 [P] [US3] Implement Server Actions `lib/actions/runs/runs.actions.ts` (`startSelfTestRun`, `getRun`, `listRuns`, `cancelRun`) with types in `lib/actions/runs/runs.types.ts`
- [ ] T060 [P] [US3] Implement `lib/hooks/use-run-events.ts` (EventSource on `/api/v1/runs/{id}/events`, seq de-duplication, reconnect, stop on terminal) replacing `lib/hooks/useJobStream.ts`
- [ ] T061 [US3] Build run UI `components/runs/run-timeline.tsx`, `components/runs/run-status-badge.tsx`, `components/runs/self-test-launcher.tsx` and pages `app/(seller)/app/runs/[id]/page.tsx`, `app/(console)/console/runs/[id]/page.tsx`, `app/(seller)/app/runs/page.tsx`, `app/(console)/console/runs/page.tsx` (localized progress messages, seq counter, cancel)
- [ ] T062 [US3] Run the OpenAPI export and commit `contracts/openapi/api.snapshot.json`; regenerate `lib/api-client/generated/schema.d.ts` (`bun run gen:api`)

**Checkpoint**: a 10 minute self-test run completes across stream closures with 0 gaps (SC-003).

---

## Phase 6: User Story 4 - Seller sign-in and PWA (Priority: P2)

**Goal**: Sellers sign in with email one-time code or Google; allowlisted first sign-in creates a tenant; installable Bahasa-first PWA.

**Independent Test**: quickstart section E.

- [ ] T063 [P] [US4] Provisioning tests `services/api/tests/tenancy/test_provisioning.py`: allowlisted first sign-in creates exactly one UMKM tenant with owner membership and grant (including two concurrent calls); non-allowlisted creates none; existing membership creates none (FR-011a)
- [ ] T064 [US4] Implement allowlist matching in `services/api/app/tenancy/allowlist.py` (exact emails and `@domain`, case-insensitive, verified email only) (FR-011b)
- [ ] T065 [US4] Implement `POST /api/v1/identity/resolve` in `services/api/app/api/v1/identity.py` and service `services/api/app/tenancy/service.py` (upsert user, activate pending memberships, provision allowlisted UMKM tenant idempotently via `provisionedTenantId`, free-plan grant, audit, choose active tenant) (research R4)
- [ ] T066 [US4] Implement External ID OIDC in `lib/auth/external-id.ts`, `app/api/v1/auth/external-id/start/route.ts` (PKCE, `login_hint`/`domain_hint` for Google vs email OTP) and callback `app/api/auth/callback/external-id/route.ts` (verify id token, call identity resolve, write session, redirect by tier or `/no-access`) (FR-006, research R3)
- [ ] T067 [P] [US4] Add PWA manifest `app/manifest.ts`, icons `public/icons/icon-192.png`, `icon-512.png`, `maskable-512.png`, service worker `public/sw.js` (offline page cache, network-first navigation) and registration component `components/seller/sw-register.tsx` used in the seller layout (FR-028, research R14)
- [ ] T068 [P] [US4] Create offline page `app/offline/page.tsx` (localized Bahasa and English)
- [ ] T069 [P] [US4] Create seller account page `app/(seller)/app/account/page.tsx` (profile, language toggle, tenant switcher, sign-out)
- [ ] T070 [US4] Add first-load JS budget check `scripts/check-seller-bundle.mjs` reading `.next` build output for `/app` routes (fail above 200 KB compressed) (FR-032)

**Checkpoint**: allowlisted seller reaches own tenant home on a phone within 60 s (SC-012).

---

## Phase 7: User Story 5 - Bank staff sign-in, console and members (Priority: P2)

**Goal**: Staff sign in with work accounts; Admin manages members and roles.

**Independent Test**: quickstart section F steps 1 to 3.

- [ ] T071 [P] [US5] Members tests `services/api/tests/tenancy/test_members.py`: non-Admin refused; add pending by email; activation on matching first sign-in; last Admin protection; re-add updates roles; tenant A Admin cannot touch tenant B members (FR-015, FR-015a)
- [ ] T072 [US5] Implement members endpoints in `services/api/app/api/v1/members.py` (list, add, update roles, remove; pending index in `users`; denormalized membership index update; audit) per `contracts/openapi.yaml`
- [ ] T073 [US5] Adapt Entra ID flow `lib/auth/entra.ts`, `app/api/v1/auth/entra/start/route.ts`, `app/api/auth/callback/azure-ad/route.ts` (organizations authority, verified email claim, identity resolve, session write, redirect by tier or `/no-access`) (FR-005)
- [ ] T074 [P] [US5] Implement members Server Actions `lib/actions/tenancy/members.actions.ts`
- [ ] T075 [US5] Build members screen `app/(console)/console/members/page.tsx` with `components/tenancy/members-table.tsx` and `components/tenancy/member-dialog.tsx` (Admin only, roles multi-select, pending badge, localized errors `LAST_ADMIN`)

**Checkpoint**: Admin adds a Compliance member who becomes active on first sign-in (SC-013).

---

## Phase 8: User Story 6 - Tenant settings (Priority: P2)

**Goal**: Owner or Admin edits default engine, allowed engines and locale; tier read-only.

**Independent Test**: quickstart section F step 4.

- [ ] T076 [P] [US6] Settings tests `services/api/tests/tenancy/test_settings.py`: default outside allowed list, engine outside tier catalog, preview engine while disabled, tier change all refused; marketing refused; tenant A cannot change B; audit written (FR-024 to FR-026)
- [ ] T077 [US6] Implement `GET /api/v1/tenant`, `PATCH /api/v1/tenant/settings`, `GET /api/v1/image-engines` in `services/api/app/api/v1/tenant.py` and `services/api/app/api/v1/engines.py` with catalog filtering by tier, `IMAGE_MODELS_ENABLED`, `IMAGE_ALLOW_PREVIEW_MODELS`
- [ ] T078 [P] [US6] Implement settings Server Actions `lib/actions/tenancy/settings.actions.ts`
- [ ] T079 [US6] Build settings form `components/tenancy/settings-form.tsx` and pages `app/(console)/console/settings/page.tsx` and `app/(seller)/app/settings/page.tsx` (read-only for non-editors, localized engine labels)

**Checkpoint**: settings changes saved and audited.

---

## Phase 9: User Story 7 - Credits and fair queue (Priority: P3)

**Goal**: Insufficient credits refused clearly; refunds on block/cancel/restart; fair ordering across tenants with visible waiting.

**Independent Test**: quickstart section G.

- [ ] T080 [P] [US7] Ledger invariant tests `services/api/tests/credits/test_ledger.py`: 20 concurrent reservations never go negative; one reserve plus one settle or refund per run; reconciliation formula holds; refunds on G1 block, cancel before start, restart (SC-008)
- [ ] T081 [P] [US7] Fairness tests `services/api/tests/queue/test_fair_queue.py`: with tenants of weight 1 and 3, no tenant waits behind more than 2 runs of a single other tenant; per-tenant cap and `QUEUE_FULL`; waiting position events (SC-009)
- [ ] T082 [P] [US7] Cross-tenant credits test `services/api/tests/tenancy/test_credits_isolation.py` (tenant A cannot read B balance or entries)
- [ ] T083 [US7] Implement `GET /api/v1/credits` in `services/api/app/api/v1/credits.py` and `INSUFFICIENT_CREDITS` details `{available, required}` in admission (FR-050)
- [ ] T084 [US7] Implement credit Server Action `lib/actions/credits/credits.actions.ts` and `components/tenancy/credit-balance.tsx` (Rp-free credit count, localized "kredit tidak cukup" and "Menunggu giliran" copy in run UI)

**Checkpoint**: credit and queue behaviors match SC-008 and SC-009.

---

## Phase 10: User Story 8 - CI contract checks without Azure (Priority: P3)

**Goal**: Every PR runs lint, typecheck, build, contract checks, i18n parity and cross-tenant tests with no cloud credentials.

**Independent Test**: open a PR with an unsnapshotted API change and an MCP schema with `anyOf`; CI fails with readable output.

- [ ] T085 [P] [US8] Create `scripts/lint-mcp-schemas.mjs` (walk `contracts/mcp/**/*.json`, fail on `anyOf`, `oneOf`, `allOf` with file and JSON path) and negative fixture test `scripts/__fixtures__/mcp-anyof.json` exercised by `scripts/lint-mcp-schemas.test.mjs` (FR-057)
- [ ] T086 [P] [US8] Create `scripts/check-i18n.mjs` (key parity between `messages/id.json` and `messages/en.json`, every `contracts/error-codes.md` code present, no em dashes) (FR-058, SC-006)
- [ ] T087 [US8] Configure `eslint-plugin-i18next` `no-literal-string` (jsx-text-only) for `app/` and `components/` excluding `components/ui/` in `eslint.config.mjs`
- [ ] T088 [US8] Rewrite `.github/workflows/ci.yml`: jobs `frontend` (install, typecheck, lint, build, seller bundle check, i18n check, MCP lint, em-dash check) and `api` (uv sync, ruff, pytest contract + tenancy + runs + credits + queue with `JR_EXPORT_OPENAPI=1`); remove the PR `e2e` job and any Azure login; update `.github/workflows/cd.yml` note that deployment moves to 002 (FR-058, FR-059)

**Checkpoint**: CI green on the branch in under 15 minutes (SC-007).

---

## Phase 11: User Story 9 - Remove template features (Priority: P3)

**Goal**: No chat, agents, playground, example, analytics, models, users, logs, items or hello remain.

**Independent Test**: quickstart section H.

- [ ] T089 [P] [US9] Delete api chat and template domains: `services/api/app/domains/`, `services/api/agents/`, `services/api/app/api/v1/{agents,analytics,hello,items,logs,models,thread_files,threads,users}.py`, `services/api/app/repositories/`, `services/api/app/services/`, `services/api/scripts/seed_dummy_data.py`, `services/api/app/schemas/common.py` if unused
- [ ] T090 [P] [US9] Delete web template pages and routes: `app/(authenticated)/`, `app/api/v1/{admin,agents,chat,threads,capabilities,hello,items,jobs}/`, `app/api/v1/auth/{login,me}/`
- [ ] T091 [P] [US9] Delete web template modules: `components/{agents,assistant-ui,chat}/`, `components/feedback/job-progress-panel.tsx`, `lib/{agents,chat}/`, `lib/dashboard-context.tsx`, `lib/actions/{example,playground,analytics,logs,models,users,jobs}/`, `lib/hooks/useJobStream.ts`, `e2e/chat.spec.ts`; update `lib/actions/index.ts`
- [ ] T092 [US9] Remove leftover references (imports, nav entries, command palette items, `SKIP_DATABASE`, `COSMOS_*` template container env names) found by `rg -n "chat|playground|agents|threads|SKIP_DATABASE|chat_usage|user_directory"` across `app`, `components`, `lib`, `services/api`, `.env*.example`; re-run export and commit the snapshot (SC-010)

**Checkpoint**: removed paths return not found; snapshot has no removed operations.

---

## Phase 12: Polish and Cross-Cutting Concerns

- [ ] T093 [P] Adapt Playwright specs for the `dev` happy path (demo login, tenant switch, short self-test run) in `e2e/auth.setup.ts`, `e2e/nav.spec.ts`, `e2e/theme.spec.ts`, `playwright.config.ts` (runs on main/manual via 002 only)
- [ ] T094 [P] Update docs `.agent/docs/{architecture,authentication,folder-structure,development,backend,server-actions,overview}.md` for JagaRupa surfaces, tenancy, run lifecycle, contracts; remove chat content (FR-064)
- [ ] T095 [P] Update `AGENTS.md`, `CLAUDE.md`, `GEMINI.md` key paths, commands and env var tables (remove chat, add runs, tenancy, i18n, contracts)
- [ ] T096 [P] Update `docs/deployment/00-conventions.md` Cosmos container list (`users`, `usage_ledger`, partition keys) and app settings (`API_AUDIENCE`, `API_TRUSTED_CALLER_OIDS`, `SELLER_ALLOWLIST`, `RUN_GLOBAL_CONCURRENCY`, `RUN_STREAM_MAX_SECONDS`) so 002 provisions them
- [ ] T097 Anti-slop and a11y review of both surfaces in light and dark themes against FR-030 and doc 20 section 5 (no shadows, blur, gradients, sparkle icons, emoji icons; focus rings; `lang`; icon labels), fixing findings in `components/` and `app/`
- [ ] T098 Run quickstart sections A to H against `dev`; record results and session log in `.agent/memory/2026-09-30.md` and `.agent/memory/README.md`

---

## Dependencies and Execution Order

- Phase 1 then Phase 2 (blocking). US9 deletions (T089 to T091) may run right after Phase 1 in parallel with Phase 2 because Phase 2 rewrites the kept modules; T092 runs after all stories.
- US1 (Phase 3) depends on Phase 2. US2 (Phase 4) depends on Phase 2 and can run in parallel with US1.
- US3 (Phase 5) depends on Phase 2; its ledger, queue and gate cores (T051 to T053) are required by US7.
- US4, US5, US6 depend on Phase 2 and US1 (session and switch); they are independent of each other.
- US7 depends on US3. US8 depends on T018 and T045. T088 (CI rewrite) MUST land in the first PR after T018 and T045 exist and before any story PR merges, so every PR runs the contract and cross-tenant gates (constitution XIII); later scripts (T085 to T087) are added to the already running workflow.
- Polish after the stories it documents.

## Parallel Examples

- Phase 2: T009, T010, T011, T015, T018, T019, T022, T023, T026, T027, T028 in parallel after T008 and T012.
- US3: T045, T046, T047, T048, T049, T051, T052, T053 in parallel; then T050, T054, T055, T056, T057 in order; T059 and T060 in parallel with T057.
- US4 to US6 can be given to three agents at once after US1.

## Implementation Strategy

1. MVP: Phases 1, 2, 3 (demo login + switch) and 4 (isolation), then 5 (run lifecycle). Freeze contracts at the end of US3 (snapshot committed, schema v1) before later features fan out.
2. Increment 2: US4, US5, US6 in parallel.
3. Increment 3: US7, US8, US9, polish. Every PR stays green on lint, typecheck, contract and cross-tenant tests.
