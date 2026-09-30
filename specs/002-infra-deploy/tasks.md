---

description: "Task list for 002 infra-deploy"
---

# Tasks: Infrastructure and Delivery (dev)

**Input**: Design documents from `/specs/002-infra-deploy/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: Per constitution XIII and II: contract tests for the contracts this feature adds (environment schema, resource inventory, image engine catalog, post-provision step result, MCP tool schemas of the new mcp server) run in PR CI without Azure; the cross-tenant suite of 001 runs live against dev in CD. Other tests are limited to pure functions of the hooks and the mcp key middleware. No mock mode: every live check targets the real `dev` environment.

**Organization**: Tasks are grouped by user story so each story can be implemented and validated independently.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: US1 to US7 from spec.md

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Skeleton for azd, Bicep, hooks and tools.

- [x] T001 Create `azure.yaml` (name `jr`, `infra.path: infra`, services `web` at `.` with `Dockerfile.web`, `api` at `services/api`, `mcp` at `services/mcp`, `host: containerapp`, `docker.platform: linux/amd64`, `docker.tag: ${JR_IMAGE_TAG}`, `docker.remoteBuild: ${JR_REMOTE_BUILD}`, POSIX `preprovision`/`postprovision` hooks, `interactive: false`)
- [x] T002 [P] Create `infra/bicepconfig.json` (linter rules as errors for `no-hardcoded-location`, `secure-secrets-in-params`, `outputs-should-not-contain-secrets`, `use-recent-api-versions` as warning; `extensions.microsoftGraphV1` pinned)
- [x] T003 [P] Create uv package `infra/hooks/pyproject.toml` (`jrhooks`, deps `azure-identity`, `httpx`, `pyyaml`, `jsonschema`; dev `pytest`, `ruff`) and `infra/hooks/jrhooks/__init__.py`
- [x] T004 [P] Copy contracts into the repo: `infra/contracts/{environment.schema.json,resource-inventory.yaml,image-engines.json,postprovision-step.schema.json}` from `specs/002-infra-deploy/contracts/` (runtime copies read by hooks and tools)
- [x] T005 [P] Create `infra/README.md` quickstart (prerequisites, `azd env new dev`, provision, deploy, bootstrap pipeline identity, teardown, sign-in note (Entra ID plus demo login only; no External ID or Google), doc 11 out-of-scope pointer)
- [x] T006 [P] Add `.dockerignore` at repo root and `services/api/.dockerignore` (exclude `.env*`, `.azure`, `node_modules`, `.next`, `.venv`, `tests`, `e2e`, `specs`, `docs`)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Main template, parameters, shared context and the convention check every story depends on.

- [x] T007 Create `infra/main.bicep` (`targetScope = 'resourceGroup'`; params `environmentName`, `locationApp`, `locationAi`, `locationVision`, `locationSearch`, `namePrefix='jr'`, owner, flags, capacities, effort params with `@allowed` per research R12, `manageEntraApps`, `apiAppId`, `webAppClientId`, `ciPrincipalId`, `principalId`, `principalType`, `operatorOids`, `@secure() mcpApiKey`, `@secure() authSessionSecret`, `budgetAmount`, `budgetStartDate`, `serviceWebImage`/`serviceApiImage`/`serviceMcpImage` and `*ResourceExists`; computes `resourceToken`, common tags) wiring module calls added by later tasks
- [x] T008 Create `infra/main.parameters.json` mapping every param to azd env values with defaults from [data-model.md](data-model.md) section 1
- [x] T009 [P] Implement `infra/hooks/jrhooks/context.py` (load azd env via `azd env get-values`, validate against `infra/contracts/environment.schema.json`, redact values whose key contains `KEY` or `SECRET` in all logging)
- [x] T010 [P] Implement `infra/hooks/jrhooks/azure.py` (DefaultAzureCredential, ARM and data-plane REST helpers with retry and backoff, `az` subprocess wrapper that never echoes secrets)
- [x] T011 [P] Implement `infra/hooks/jrhooks/engines.py` (load `image-engines.json`, filter by flags, compute `IMAGE_MODELS_ENABLED`, `IMAGE_DEPLOYMENTS`, `IMAGE_ENDPOINTS`, `IMAGE_RATE_LIMITS_RPM`, filtered fallback order and the single engine allowlist `IMAGE_MODELS_ALLOWED_UMKM` (no enterprise allowlist); mirror of the Bicep lambdas for tests)
- [x] T012 Implement `infra/tools/check_conventions.py` (runs `bicep build`, checks names against `resource-inventory.yaml` patterns, required tags, `ca-jr-api` internal ingress and replicas 1/1, `ca-jr-mcp` `allowInsecure=false`, forbidden strings, Cosmos keys and TTL, deployment list; `--live` mode compares against Azure state)
- [x] T013 [P] Contract test `infra/hooks/tests/test_contracts.py`: environment schema accepts the defaults and rejects `JUDGE_REASONING_EFFORT=xhigh`, `CHAT_REASONING_EFFORT=high`, `JR_IMAGE_MODEL_DEFAULT=gpt-image-2.5-sunburst` and a wrong subscription; `image-engines.json` engine ids equal 001's `services/api/config/image_engines.yaml` ids (skip with a clear message until 001 lands); post-provision step schema validates sample results; all schemas contain no `anyOf`, `oneOf`, `allOf`
- [x] T014 [P] Unit tests `infra/hooks/tests/test_engines.py` for engine output computation (default flags, all off except `gpt-image-2`, MAI on, fallback order filtering)

**Checkpoint**: `bicep build infra/main.bicep` and `pytest infra/hooks/tests` pass.

---

## Phase 3: User Story 1 - Provision the dev foundation (Priority: P1) 🎯 MVP

**Goal**: App and data layer in Indonesia Central plus preflight, idempotent.

**Independent Test**: quickstart section B (foundation resources, Cosmos and blob containers, preflight negatives, no-op re-run).

- [x] T015 [P] [US1] `infra/modules/app/monitoring.bicep` (AVM Log Analytics `log-jr-{env}` PerGB2018 30 days; workspace-based `appi-jr-{env}`; outputs ids and connection string)
- [x] T016 [P] [US1] `infra/modules/app/identities.bicep` (AVM UAMIs `id-jr-web`, `id-jr-api`, `id-jr-mcp`; outputs client and principal ids)
- [x] T017 [P] [US1] `infra/modules/app/registry.bicep` (AVM ACR `crjr{env}{token}` Basic, admin disabled)
- [x] T018 [P] [US1] `infra/modules/app/keyvault.bicep` (AVM vault `kv-jr-{env}-{token5}`, RBAC, soft delete 90, purge protection param false; secrets `mcp-api-key` and `auth-session-secret` from secure params)
- [x] T019 [P] [US1] `infra/modules/app/storage.bicep` (AVM StorageV2 ZRS, `allowSharedKeyAccess=false`, OAuth default, 7 containers incl. `playbooks` (no `brandbooks`, no per-tenant containers), blob CORS from the computed web origin only)
- [x] T020 [P] [US1] `infra/modules/app/cosmos.bicep` (AVM serverless account, local auth and key metadata writes disabled, db `jr`, 9 containers with keys and TTL per data-model section 3, `events` indexing excludes `/data/*`, SQL role assignments for listed principals)
- [x] T021 [P] [US1] `infra/modules/app/containerapps-env.bicep` (AVM `cae-jr-{env}` Consumption profile, logs to `log-jr-{env}`; output `defaultDomain`)
- [x] T022 [US1] `infra/modules/app/containerapp.bicep` wrapper (AVM container app with UAMI, registry identity, ingress params, probes, scale, Key Vault secret references, env list, placeholder image unless `resourceExists`; tag `azd-service-name`)
- [x] T023 [US1] Wire `ca-jr-web`, `ca-jr-api`, `ca-jr-mcp` in `infra/main.bicep` per [contracts/app-settings.md](contracts/app-settings.md) and research R7 (api internal, single revision, 1/1; mcp external, no insecure; web external 1 to 3), app settings from module outputs (AI and Search settings filled once US2 modules exist)
- [x] T024 [P] [US1] `infra/modules/rbac/{registry,keyvault,storage,cosmos}.bicep` (A9 to A12, M1 to M3, M5 to M7, W1, W2, D-set for Operator and pipeline; deterministic names; created before apps via `dependsOn`)
- [x] T025 [US1] Outputs in `infra/main.bicep` per contracts/app-settings.md "azd outputs" (no secrets)
- [x] T026 [P] [US1] `infra/hooks/jrhooks/quota.py` (list usages for `eastus2` and `eastus`, match by model and SKU, compare with planned capacity per enabled deployment; warn on unknown names)
- [x] T027 [US1] `infra/hooks/jrhooks/preprovision.py` + `infra/hooks/preprovision.sh`: checks in research R9 order (tools, subscription and RG, env schema, providers with auto-register, allowed-locations policy, soft-deleted names with purge hints, quota, effort and ceiling rules, default engine enabled, Entra permission probe when `JR_MANAGE_ENTRA_APPS=true`, secret ensure: read from Key Vault if present else generate), pass/fail table, non-zero exit on fail, under 3 minutes
- [x] T028 [P] [US1] Unit tests `infra/hooks/tests/test_preflight.py` for pure rules (effort ceiling, `gpt-6-astra` detection, quota comparison, default engine check, location policy parsing)
- [x] T029 [US1] Live validation: run quickstart B foundation steps on dev, record results and timings in `specs/002-infra-deploy/validation.md` (no-op re-run shows zero changes)

**Checkpoint**: foundation exists; re-provision is a no-op; preflight negatives fail fast.

---

## Phase 4: User Story 2 - AI layer (Priority: P1)

**Goal**: Foundry, models with flags, guardrail and blocklists, Vision, Search, post-provision data-plane objects.

**Independent Test**: quickstart section B (deployments, guardrail attachment, index and knowledge objects, api settings).

- [x] T030 [P] [US2] `infra/modules/ai/foundry.bicep` (native `Microsoft.CognitiveServices/accounts@2025-06-01` AIServices S0 `ai-jr-eus2-{token}`, custom subdomain, `disableLocalAuth`, system identity, `allowProjectManagement`; project `proj-jr-{env}` with system identity; outputs endpoints)
- [x] T031 [P] [US2] `infra/modules/ai/guardrail.bicep` (raiBlocklists `jr-id-terms`, `jr-brand-banned`; raiPolicy `jr-guardrail` base `Microsoft.DefaultV2`, Blocking, full filter set per spec FR-017; reusable for the Vision account)
- [x] T032 [US2] `infra/modules/ai/models.bicep` (text deployments per resource-inventory, `textModelSku`; image engines from `imageEngines` param filtered by flags with `@batchSize(1)`; `raiPolicyName` with per-engine override; `versionUpgradeOption`; lambdas computing `IMAGE_*` outputs identical to `jrhooks/engines.py`)
- [x] T033 [P] [US2] `infra/modules/ai/vision.bicep` (AVM account `ai-jr-eus-{token}` AIServices S0, no project, local auth disabled; guardrail module and `image-mai` deployment only when `JR_DEPLOY_IMAGE_MAI=true`)
- [x] T034 [P] [US2] `infra/modules/search/search.bicep` (AVM `srch-jr-{env}-{token}` basic, 1/1, semantic free, `disableLocalAuth`, RBAC only, system identity)
- [x] T035 [US2] `infra/modules/rbac/{foundry,vision,search}.bicep` (A1 to A8, M4, S1 to S3, P1, P2 and Operator/pipeline D-set roles per contracts/role-matrix.md, cross-region scopes)
- [x] T036 [US2] Complete api and mcp app settings in `infra/main.bicep` (endpoints, deployments, effort, `IMAGE_*`, safety, Search, telemetry) from AI module outputs
- [x] T037 [P] [US2] Blocklist source files `infra/data/blocklists/jr-id-terms.txt` and `jr-brand-banned.txt` (terms from docs 13 and 05, `re:` patterns, header comments)
- [x] T038 [P] [US2] `infra/hooks/jrhooks/blocklists.py` (parse files, deterministic `i-` + sha1[:12] ids, diff and sync ARM `raiBlocklistItems` 2024-10-01 and Content Safety text blocklists 2024-09-01 on every account holding the guardrail)
- [x] T039 [P] [US2] Unit tests `infra/hooks/tests/test_blocklists.py` (parsing, comments, regex prefix, stable ids, diff add/remove)
- [x] T040 [P] [US2] Definitions `infra/data/search/assets-idx.json`, `ks-playbooks.json` (container `playbooks`), `kb-umkm-playbook.json` (`kb-model`), `infra/data/foundry/connections.json` (templated placeholders for endpoints and names)
- [x] T041 [US2] `infra/hooks/jrhooks/postprovision.py` runner + `infra/hooks/postprovision.sh` (ordered core steps, then `infra/hooks/postprovision.d/NN-*.py` extension modules; validate each result against the step schema; summary table; non-zero exit if any fail) and `infra/hooks/postprovision.d/README.md` describing the extension contract (first consumer: 008's playbook upload and `jr-playbook-agent` step)
- [x] T042 [US2] Steps `jrhooks/steps/00_wait_rbac.py` (probe Cosmos, Blob, Search, Foundry data planes with backoff up to 10 minutes) and `10_blocklists.py`
- [x] T043 [US2] Steps `jrhooks/steps/20_search_index.py` (PUT `assets-idx` 2026-04-01; `--recreate-index` guard) and `30_knowledge.py` (KS then KB on 2026-08-01-preview, poll status, fallback GA 2026-04-01 no-model KB with `fallbackApplied`)
- [x] T044 [US2] Step `jrhooks/steps/40_connections.py` (ARM 2025-10-01-preview project connections `jr-mcp` with the key read from Key Vault, `jr-kb-playbook-mcp` (knowledge base `kb-umkm-playbook` as MCP tool) with project identity, App Insights tracing connection; named warnings if preview APIs or cross-region link are rejected)
- [ ] T045 [US2] Live validation on dev: deployments and guardrail attachment per engine, blocklist term round trip (add, re-run no duplicates, remove), index and knowledge objects, api settings match contracts/app-settings.md; record in `specs/002-infra-deploy/validation.md`

**Checkpoint**: AI layer ready for later features.

---

## Phase 5: User Story 3 - Deploy the three apps and sign in (Priority: P1)

**Goal**: Images, Entra registrations, seeding, demo login on dev.

**Independent Test**: quickstart section C.

- [x] T046 [P] [US3] `Dockerfile.web` (bun 1.3.9 build stage, `node:22-slim` runtime with standalone output, non-root, port 3000, `HEALTHCHECK`-free; runtime settings only) and update the `next.config.ts` comment to containers
- [x] T047 [P] [US3] `services/api/Dockerfile` (`python:3.12-slim`, `uv sync --frozen --no-dev`, non-root, `uvicorn main:app --port 8000 --proxy-headers`)
- [x] T048 [P] [US3] Minimal mcp server `services/mcp/{pyproject.toml,app/main.py,app/auth.py,app/settings.py,app/telemetry.py}` (mcp 2.2 stateless HTTP at `/mcp`, empty tool list, `x-api-key` middleware over `MCP_API_KEYS` with constant-time compare, `MCP_ALLOWED_HOSTS`, `/healthz` unauthenticated, OTel) and `services/mcp/Dockerfile`, `services/mcp/.dockerignore`
- [x] T049 [P] [US3] Contract and unit tests `services/mcp/tests/test_auth.py` and `test_tools_contract.py` (401 without or with wrong key, served with either key during rotation, `/healthz` open, `tools/list` empty and every tool schema free of `anyOf`/`oneOf`/`allOf` via 001's `scripts/lint-mcp-schemas.mjs` target `services/mcp/**/schemas`)
- [x] T050 [US3] `infra/modules/entra/apps.bicep` (Graph extension: `jr-api-dev` with `api://jr-api-dev`, scope, Azure CLI pre-authorized, service principal; `jr-web-dev` multi-tenant with redirect URIs from `defaultDomain` and localhost, federated credential `mi-id-jr-web` trusting `id-jr-web`; no passwords) called when `manageEntraApps`, else ids from params; outputs `JR_API_APP_ID`, `JR_WEB_APP_CLIENT_ID`, `API_AUDIENCE`
- [x] T051 [US3] Web and api identity settings in `infra/main.bicep`: `API_AUDIENCE`, `API_TRUSTED_CALLER_OIDS` (web principal id plus `operatorOids`), `ENTRA_*` including `ENTRA_ASSERTION_IDENTITY_CLIENT_ID`, `INTERNAL_API_URL`, `APP_URL`, `AUTH_SESSION_SECRET` Key Vault reference, `DEMO_LOGIN_ENABLED`, `SELLER_ALLOWLIST`, no `EXTERNAL_ID_*`
- [x] T052 [US3] Cross-feature check in 001 code: `lib/auth/entra.ts` supports a managed-identity client assertion when `ENTRA_ASSERTION_IDENTITY_CLIENT_ID` is set (no `ENTRA_CLIENT_SECRET` needed) and the login page offers only Microsoft sign-in and demo login (no External ID or Google option); add the minimal change if 001 did not (strings via i18n files, no em dashes)
- [x] T053 [US3] Step `jrhooks/steps/90_seed.py` calling 001's `services/api/scripts/seed_demo_tenants.py` (demo tenant `t-umkm-busari` and its demo owner membership only) with the signed-in identity (create-if-absent semantics; report counts created vs existing)
- [x] T054 [US3] Step `jrhooks/steps/99_summary.py` (URLs, deployed image tags, step results)
- [ ] T055 [US3] Live validation on dev (quickstart C 1 to 6): demo login and self-test run, api unreachable from the internet, mcp 401 without key, allowlisted Microsoft sign-in auto-creates a UMKM owner tenant, no literal secrets in app settings; record in `validation.md`

**Checkpoint**: dev is demoable with demo login and Microsoft sign-in.

---

## Phase 6: User Story 4 - Pull request CI without Azure (Priority: P2)

**Goal**: infra, mcp and gate jobs added to 001's CI.

**Independent Test**: PR with a broken Bicep file and a PR with an `anyOf` in an MCP schema fail; clean PR passes.

- [x] T056 [US4] Extend `.github/workflows/ci.yml` (keep 001's `frontend` and `api` jobs unchanged; if absent, create them with 001's names): add `mcp` job (uv, ruff, pytest `services/mcp/tests`) and `infra` job (pinned Bicep CLI build, lint and build-params; shellcheck; hadolint on the three Dockerfiles; actionlint; `check_conventions.py`; pytest `infra/hooks/tests`; pinned secret scan (gitleaks) over the diff for SC-004), path filters that only skip heavy steps
- [x] T057 [US4] Add `workflow-guard` job (fails when `azure/login` or `id-token: write` appears outside `.github/workflows/deploy.yml`) and `ci-gate` job (`if: always()`, needs all, treats path-skipped as success); document `ci-gate` as the single required check in `docs/deployment/06-cicd-github-actions.md`
- [x] T058 [P] [US4] `.github/dependabot.yml` for GitHub Actions (weekly) and pin all actions in `ci.yml` to major versions or SHAs; `permissions: contents: read`

---

## Phase 7: User Story 5 - CD with a quota-safe happy path (Priority: P2)

**Goal**: OIDC deploy on merge and dispatch, Playwright happy path against dev.

**Independent Test**: quickstart section D.

- [x] T059 [US5] `infra/bootstrap/create-pipeline-identity.sh` (idempotent: app registration and SP `sp-jr-gh-dev`; federated credential `gh-env-dev` subject `repo:ShinyQ/jagarupa:environment:dev`; Contributor, ABAC-conditioned RBAC Administrator and AcrPush on `RG-RnD-JagaRupa`; Cognitive Services Usages Reader on the subscription; GitHub environment `dev` limited to `main` and its variables via `gh`; prints no secret)
- [x] T060 [US5] `.github/workflows/deploy.yml` per [contracts/workflows.md](contracts/workflows.md) and research R16 (triggers, inputs, permissions, `environment: dev`, concurrency `jr-dev-deploy` no cancel, paths filter, OIDC login, azd env from `vars` with `JR_MANAGE_ENTRA_APPS=false`, preview to summary then provision when infra changed or requested, else `azd env refresh`, `azd deploy` per changed or selected service with `JR_IMAGE_TAG=${{ github.sha }}`, wait for healthy revision)
- [x] T061 [P] [US5] Playwright `dev` project in `playwright.config.ts` (`baseURL` from `E2E_BASE_URL`, no local web server for this project, trace on failure) and `e2e/fixtures/quota-guard.ts` (counts image-run admissions for kinds in `E2E_IMAGE_RUN_KINDS`, aborts before exceeding `E2E_MAX_IMAGE_RUNS=1`, marks 429 as a quota finding annotation)
- [x] T062 [US5] `e2e/dev/happy-path.spec.ts` (demo login, Bahasa seller home for Bu Sari, 10 s self-test run reaches `run.succeeded` in the timeline; image step gated behind `E2E_IMAGE_RUN_KINDS` being non-empty, `retries: 0`)
- [x] T063 [US5] CD post-deploy steps in `deploy.yml`: run the happy path (skippable only on dispatch), then 001's live cross-tenant suite `uv run pytest -m live tests/tenancy` (FR-048, constitution II), upload `playwright-dev-report`, write the job summary fields from contracts/workflows.md including the in-flight run note
- [ ] T064 [US5] Live validation: bootstrap, merge-triggered deploy of a single service, manual dispatch with `provision=true`, two quick merges serialize; record in `validation.md`

---

## Phase 8: User Story 6 - Observability and cost guardrails (Priority: P3)

**Goal**: telemetry, diagnostics, action group, starter alerts, workbook, budget.

**Independent Test**: quickstart section E.

- [x] T065 [P] [US6] Web OTel: add `@azure/monitor-opentelemetry` with `bun add`, `instrumentation.ts` (server runtime only, enabled when `APPLICATIONINSIGHTS_CONNECTION_STRING` is set, service name `jr-web`); confirm api (001 R18) and mcp exporters use `OTEL_SERVICE_NAME` and resource attributes
- [x] T066 [P] [US6] `infra/modules/ops/diagnostics.bicep` (allLogs + AllMetrics from both AI accounts, Search, Cosmos, Storage blob service, Key Vault to `log-jr-{env}`)
- [x] T067 [P] [US6] `infra/modules/ops/action-group.bicep` (`ag-jr-{env}`, owner email, optional Teams webhook) and `infra/modules/ops/alerts.bicep` (A1, A4, A5, A6, A7, A15 per research R18)
- [x] T068 [P] [US6] `infra/monitoring/wb-jr.workbook.json` (tiles: run volume, run latency, image 429s, safety blocks, spend link) and `infra/modules/ops/workbook.bicep` (stable GUID name, display `wb-jr-{env}`)
- [x] T069 [P] [US6] `infra/modules/ops/budget.bicep` (`budget-jr-{env}` RG scope, monthly `budgetAmount`, Actual 50/80/100 and Forecast 100 to owner and action group)
- [ ] T070 [US6] Wire ops modules and telemetry settings (`OTEL_*`, `ENABLE_SENSITIVE_DATA=true` dev only) in `infra/main.bicep`; live validation quickstart E; record in `validation.md`

---

## Phase 9: User Story 7 - Clean slate and teardown (Priority: P3)

**Goal**: remove App Service delivery; safe teardown that keeps the RG.

**Independent Test**: quickstart sections F and G.

- [x] T071 [P] [US7] Delete `infra/bicep/`, `infra/scripts/deploy.sh`, `infra/scripts/deploy-frontend.sh`, `infra/scripts/deploy-backend.sh`, `.github/workflows/cd.yml`
- [x] T072 [P] [US7] Update `.agent/docs/azure-deployment.md`, `AGENTS.md`, `CLAUDE.md`, `GEMINI.md` command and deploy sections to azd (no App Service, no publish profiles)
- [x] T073 [US7] `infra/scripts/teardown.sh` + `infra/scripts/export_cosmos.py` per research R20 (confirmation unless `--yes`; export; delete only `azd-env-name=dev` tagged resources in dependency order; purge soft-deleted AI accounts and vault; force-delete workspace; verify list; keep RG, tags, RBAC, identities unless `--include-identities`)
- [x] T074 [P] [US7] `infra/scripts/rotate-mcp-key.sh` (dual-key window: set `new,old`, restart revisions, update Foundry connection, then `new` only)
- [ ] T075 [US7] Live validation: teardown on dev, verification passes, RG and identities intact, re-provision with same names succeeds (quickstart F); record in `validation.md`

---

## Phase 10: Polish & Cross-Cutting Concerns

- [x] T076 [P] Update `docs/deployment/00-conventions.md` (Cosmos containers and keys incl. `users`, `usage_ledger`, `brands/assets/approvals` HPK; Key Vault secrets; 001 settings `API_AUDIENCE`, `API_TRUSTED_CALLER_OIDS`, `SELLER_ALLOWLIST`, `RUN_GLOBAL_CONCURRENCY`, `RUN_STREAM_MAX_SECONDS`; app registrations `jr-api-dev`, `jr-web-dev`; env values `JR_MANAGE_ENTRA_APPS`, `JR_OPERATOR_OIDS`, `JR_SELLER_ALLOWLIST`, `JR_BUDGET_AMOUNT`; blob container `playbooks` and Foundry IQ names `ks-playbooks`, `kb-umkm-playbook`, `jr-kb-playbook-mcp`; remove `brandbooks`, `ks-brandbooks`, `kb-brand`, `jr-kb-brand-mcp`, `jr-brand-agent`, `image-sunburst`, `IMAGE_MODELS_ALLOWED_ENTERPRISE`, External ID settings and the enterprise demo tenant)
- [x] T077 [P] Align `docs/deployment/03-infrastructure-as-code.md`, `04-identity-rbac-config-secrets.md`, `05-deployment-runbook.md` (sign-in is Entra ID plus demo login only; no External ID follow-up), `06-cicd-github-actions.md`, `08-observability-and-operations.md`, `09-cost-and-teardown.md` with what is built (RG scope, api internal, role resolutions, `deploy.yml`, A14 replaced by budget forecast, teardown keeps RG); note doc 11 as out of scope
- [x] T078 Run the em dash check and 001 CI locally over `infra/`, workflows, docs and `specs/002-infra-deploy/`; fix every hit
- [ ] T079 Run quickstart A to G end to end on dev and mark SC-001 to SC-011 in `specs/002-infra-deploy/validation.md`
- [x] T080 Update `.agent/memory/YYYY-MM-DD.md` and `.agent/memory/README.md` session log

---

## Phase 11: Converge (after implementation on 2026-09-30)

Remaining work found by `speckit.converge`; see [validation.md](validation.md). All are blocked on the Owner RBAC grant (issue #30, `needs-owner-rbac`) unless noted.

- [ ] T081 Owner grants RBAC (RBAC Administrator on the RG, then `JR_DEPLOY_ROLE_ASSIGNMENTS=true`, or `infra/scripts/grant-rbac.sh` then `JR_RBAC_READY=true`) and the sp-jr-gh-dev roles; Operator re-provisions, then `azd deploy --all`
- [ ] T082 After T081: finish T045 (Content Safety blocklists, `ks-playbooks`, `kb-umkm-playbook`, spike S4 cross-region KB model), T055 (demo login, mcp 401, Microsoft sign-in), T070 (telemetry), T064 (set `JR_CD_ENABLED=true`, merge-triggered deploy), T079 and 001 issues #19 (managed identity path), #20, #22
- [x] T083 [P] Docs sweep (no RBAC needed): `docs/deployment/07` still names `jr-brand-agent` and `image-sunburst`; docs 01 to 11 still mention `swedencentral` for Search and `JUDGE_ESCALATION_MODE` in places (00-conventions is authoritative)
- [ ] T084 T075 teardown rehearsal once dev is no longer needed for the 001 and 003 live validation

## Dependencies & Execution Order

### Phase Dependencies

- Setup (Phase 1) then Foundational (Phase 2) block all stories.
- US1 (foundation) blocks US2 (AI settings are wired into the apps created in US1) and US3.
- US2 blocks the parts of US3 that need AI settings (T036 before T055) and the `40_connections` step needs the mcp app from US3 (T048) to exist for a meaningful target; the step creates the connection against the computed URL regardless.
- US4 depends only on Phase 2 and on the files it lints; it can start right after Phase 2.
- US5 depends on US3 (deployable apps) and US4 (gate).
- US6 depends on US1 (workspace, App Insights) and can run in parallel with US4/US5.
- US7 T071 and T072 can run anytime after Phase 1; T073 to T075 after US3.

### User Story Dependencies

- US1 (P1): after Phase 2.
- US2 (P1): after US1 modules T021 to T023.
- US3 (P1): after US1; T051 after T050; T055 after US2.
- US4 (P2): after Phase 2.
- US5 (P2): after US3 and US4.
- US6 (P3): after US1.
- US7 (P3): after US3 for teardown validation.

### Within Each User Story

- Bicep modules before wiring in `main.bicep`; role assignments before container apps; pure-function tests alongside their module; live validation last.

### Parallel Opportunities

- Phase 1: T002 to T006.
- Phase 2: T009, T010, T011, T013, T014.
- US1: T015 to T021, T024, T026, T028.
- US2: T030, T031, T033, T034, T037 to T040.
- US3: T046 to T049.
- US6: T065 to T069.
- US7: T071, T072, T074.

## Parallel Example: User Story 1

```text
Task: "infra/modules/app/monitoring.bicep" (T015)
Task: "infra/modules/app/identities.bicep" (T016)
Task: "infra/modules/app/storage.bicep" (T019)
Task: "infra/modules/app/cosmos.bicep" (T020)
Task: "infra/hooks/jrhooks/quota.py" (T026)
```

## Implementation Strategy

### MVP First

1. Phase 1 and 2.
2. US1, then US2 and US3 (all P1): dev provisioned, AI layer ready, demo login works on real Azure.
3. Stop and validate with quickstart B and C; unblock 001 live validation and later features.

### Incremental Delivery

1. MVP (US1 to US3).
2. US4 (CI) as soon as Phase 2 lands, so every later PR is gated.
3. US5 (CD and happy path).
4. US6 (observability, budget) before the first rehearsal.
5. US7 (cleanup, teardown) before the end of the event.

### Parallel Team Strategy

- Agent A: US1 and US3 app modules and Dockerfiles. Agent B: US2 AI modules and post-provision steps. Agent C: US4 and US5 workflows. Agent D: US6 ops modules. Merge through `ci-gate`.

## Notes

- [P] tasks touch different files with no dependencies.
- Never add a mock mode or emulator; live checks target dev.
- Never print secret values in hooks, scripts or workflow logs.
- No em dashes anywhere.
- Descope 2026-09-30: no task removed (80 active); T005, T011, T013, T019, T040, T041, T044, T052 to T055, T062, T076, T077 rewritten to UMKM-only.
