# Research: Infrastructure and Delivery (dev)

Decisions that resolve the plan's technical unknowns. Sources: spec Clarifications (2026-09-30, including the descope session), constitution v2.0.0, `docs/deployment/00-conventions.md` (wins over other docs), deployment docs 01 to 11, research docs 13, 17, 18, 21, 22, and feature 001 (plan, research R1 to R18, data model).

## R1. Bicep layout and scope

- **Decision**: `infra/main.bicep` with `targetScope = 'resourceGroup'`, deploying into the existing `RG-RnD-JagaRupa`. Modules grouped by region and concern, each taking one location parameter:
  - `modules/app/` (Indonesia Central): `monitoring.bicep` (Log Analytics + App Insights), `identities.bicep`, `registry.bicep`, `keyvault.bicep`, `storage.bicep`, `cosmos.bicep`, `containerapps-env.bicep`, `containerapp.bicep` (shared wrapper used three times).
  - `modules/ai/` (East US 2 and East US): `foundry.bicep` (account + project), `models.bicep` (text and image deployments, `@batchSize(1)`), `guardrail.bicep` (raiBlocklists + raiPolicies, reused for East US when MAI is on), `vision.bicep`.
  - `modules/search/search.bicep` (Sweden Central).
  - `modules/rbac/` (one module per target resource so cross-region scopes compile cleanly; names `guid(scope, principalId, roleId)`).
  - `modules/entra/apps.bicep` (Microsoft Graph extension, see R3).
  - `modules/ops/`: `action-group.bicep`, `alerts.bicep`, `workbook.bicep`, `budget.bicep`, `diagnostics.bicep`.
  - `main.parameters.json` maps azd env values (`${AZURE_LOCATION}`, `${JR_DEPLOY_IMAGE_FLARE=true}`, ...).
- AVM modules where one exists (versions from doc 03: `operational-insights/workspace:0.16.1`, `insights/component:0.8.0`, `managed-identity/user-assigned-identity:0.6.0`, `container-registry/registry:0.13.1`, `storage/storage-account:0.33.1`, `document-db/database-account:0.21.1`, `key-vault/vault:0.14.2`, `app/managed-environment:0.16.0`, `app/container-app:0.23.0`, `cognitive-services/account:0.19.1` (Vision), `search/search-service:0.13.0`). Native resources for the Foundry account and project (`Microsoft.CognitiveServices@2025-06-01`, needs `allowProjectManagement`), model deployments, raiPolicies/raiBlocklists, budgets, workbooks and scheduled query rules. Exact AVM versions are pinned in code and bumped deliberately.
- **Rationale**: 00-conventions mandates RG scope; per-module location params make region fallbacks a parameter change (FR-003).
- **Alternatives**: subscription scope creating the RG (docs 01 to 03; rejected by 00 and Clarification Q4); one flat file (unreviewable at ~40 role assignments).

## R2. Cosmos containers

- **Decision**: database `jr`, serverless, `disableLocalAuthentication: true`. Containers: `tenants` `/tenantId`; `users` `/userId`; `runs`, `usage_ledger`, `audit`, `brands`, `assets`, `approvals` hierarchical `/tenantId,/id` (MultiHash, version 2); `events` `/runId`, `defaultTtl 604800`. Cosmos SQL role `00000000-0000-0000-0000-000000000002` assigned at `/dbs/jr` to `id-jr-api` and `id-jr-mcp` (mcp is later narrowed by the MCP feature), and to the Operator and pipeline identities.
- **Rationale**: union of 001 data model and 00-conventions; `brands/assets/approvals` key confirmed by the user on 2026-09-30 (Clarifications).
- **Alternatives**: per-feature container creation (Clarification Q5 alternative D).

## R3. Entra app registrations via the Microsoft Graph Bicep extension

- **Decision**: `bicepconfig.json` enables the `microsoftGraphV1` extension (pinned version). `modules/entra/apps.bicep` declares:
  - `jr-api-dev` application (`uniqueName: 'jr-api-dev'`, `identifierUris: ['api://jr-api-dev']`, one delegated scope `user_impersonation` for local development, `preAuthorizedApplications` Azure CLI `04b07795-8ddb-461a-bbee-02f9e1bf7b46`, `requestedAccessTokenVersion: 2`) and its service principal.
  - `jr-web-dev` application (multi-tenant `AzureADMultipleOrgs`, web redirect URIs `https://ca-jr-web.<cae defaultDomain>/api/auth/callback/azure-ad` and `http://localhost:3000/api/auth/callback/azure-ad`, `openid profile email` delegated permissions) with `federatedIdentityCredentials` entry `mi-id-jr-web` (issuer `https://login.microsoftonline.com/<tenant>/v2.0`, subject = `id-jr-web` principal id, audience `api://AzureADTokenExchange`). No password credentials.
- The web FQDN is computed from the environment `defaultDomain` to avoid a cycle (web app depends on app ids; registrations depend only on the environment).
- **Graph permissions**: the Operator who provisions needs Application Developer (or higher) in the tenant; preflight checks it by listing `az ad app list --filter "uniqueName eq 'jr-api-dev'"` and a dry `az ad app` permission probe, failing with a named message (FR-030).
- **CD does not manage registrations**: param `manageEntraApps` (default `true`; CD sets `false`). When `false`, the module is skipped and the app ids come from azd env values `JR_API_APP_ID` and `JR_WEB_APP_CLIENT_ID` (written by the Operator's run, copied to GitHub variables by the bootstrap script). This keeps `sp-jr-gh-dev` free of directory write permissions.
- **Web sign-in with a federated credential**: `lib/auth/entra.ts` (001) obtains a client assertion by requesting a token for `api://AzureADTokenExchange` with `id-jr-web` and uses it instead of a client secret. Settings: `ENTRA_CLIENT_ID`, `ENTRA_TENANT_ID=organizations`, `ENTRA_REDIRECT_URI`, `ENTRA_ASSERTION_IDENTITY_CLIENT_ID` (= `id-jr-web` client id). Local development keeps a developer-owned secret in `.env.local` only if the developer registers a localhost-only app; the shared registration has no secret.
- **Alternatives**: idempotent `az ad` script (less declarative); manual runbook (drift). Rejected by Clarification Q1.

## R4. External ID removed

- **Decision**: no CIAM tenant, registration, user flow, Google federation or `EXTERNAL_ID_*` setting, now or later. `jr-web-dev` (Entra ID) is the sign-in for every user, sellers included, plus demo login. `SELLER_ALLOWLIST` holds the allowlisted Entra emails; 001 auto-creates the UMKM owner tenant on first sign-in. No follow-up is written to the runbook.
- **Rationale**: descope Clarification (2026-09-30) supersedes Clarification Q2 (deferred).

## R5. Pipeline identity `sp-jr-gh-dev`

- **Decision**: `infra/bootstrap/create-pipeline-identity.sh` (idempotent, run once by the Operator with Owner on the RG and Application Developer):
  1. `az ad app create --display-name sp-jr-gh-dev` (or reuse), `az ad sp create`.
  2. Federated credential `gh-env-dev`: issuer `https://token.actions.githubusercontent.com`, subject `repo:ShinyQ/jagarupa:environment:dev`, audience `api://AzureADTokenExchange`.
  3. Role assignments on `RG-RnD-JagaRupa`: Contributor; Role Based Access Control Administrator with an ABAC condition limiting assignable roles to the ids used by R2/R6 and principal types to ServicePrincipal; AcrPush is covered by Contributor on a non-ABAC registry, but AcrPush is also assigned at RG scope for clarity. Cognitive Services Usages Reader at subscription scope (read-only quota checks).
  4. Writes GitHub environment `dev` (deployment branch `main` only) and variables via `gh` (`AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`, `JR_CI_PRINCIPAL_ID`, locations, flags, capacities, effort values, `JR_OWNER`, `JR_API_APP_ID`, `JR_WEB_APP_CLIENT_ID`, `JR_OPERATOR_OIDS`, `JR_SELLER_ALLOWLIST`, `JR_BUDGET_AMOUNT`).
- Bicep grants the pipeline principal (`ciPrincipalId`) the data roles post-provision needs (same as the Operator set, FR-025).
- **Rationale**: Clarification Q3; not an ARM resource, so teardown never deletes it.
- **Alternatives**: UAMI in the RG; `azd pipeline config` (subscription-wide Contributor + UAA).

## R6. Role matrix (resolved conflicts)

- **Decision**: FR-025 is authoritative. Resolved doc conflicts: Search identity gets Blob Data Reader on container `playbooks` (04, renamed from `brandbooks` by the descope) and both OpenAI User and Cognitive Services User on `ai-jr-eus2-*` (05 wins for the knowledge source vectorizer and verbalization); Foundry Project Manager is assigned on the account (04 D3) for the Operator and pipeline; blocklist item writes use Cognitive Services Contributor on `ai-jr-eus2-*` for Operator and pipeline (05 Step 7; ARM `raiBlocklistItems` is a control-plane write). Role definition ids from doc 04. All managed-identity assignments use `principalType: 'ServicePrincipal'` and are created before the container apps (AcrPull and Key Vault references resolve at app creation).

## R7. Container apps, ingress and the api trust channel

- **Decision**: `ca-jr-api` ingress `external: false`, target port 8000, `transport: http`, single revision mode, `minReplicas: 1`, `maxReplicas: 1`. `ca-jr-web` external, port 3000, min 1 (max 3). `ca-jr-mcp` external, port 8000, `allowInsecure: false`, min 1 (max 2). Web reaches the api at `INTERNAL_API_URL=https://ca-jr-api.internal.<defaultDomain>`. Probes: web `GET /api/v1/health`, api `GET /health`, mcp `GET /healthz` (liveness and readiness, 10 s period, startup probe for api with 30 x 5 s).
- `API_AUDIENCE=api://jr-api-dev`; `API_TRUSTED_CALLER_OIDS` = `id-jr-web` principal id plus `JR_OPERATOR_OIDS` (comma separated). Images: placeholder `mcr.microsoft.com/azuredocs/containerapps-helloworld:latest` on first provision, then the deployed image preserved via azd `SERVICE_<NAME>_RESOURCE_EXISTS` + `SERVICE_<NAME>_IMAGE_NAME` params.
- SSE: api closes at `RUN_STREAM_MAX_SECONDS=200` (001); ACA ingress cap 240 s is fixed, no premium ingress needed unless spike S5 fails (then a D4 workload profile is a parameter, not built now).

## R8. Secrets

- **Decision**: Key Vault holds `mcp-api-key` and `auth-session-secret`. The pre-provision hook ensures `JR_MCP_API_KEY` and `JR_AUTH_SESSION_SECRET` exist in the azd env: if absent locally it first tries to read the current value from Key Vault (if the vault exists and the caller has Secrets Officer), otherwise generates (`secrets.token_hex(32)`, `secrets.token_urlsafe(48)`). They are passed as `@secure()` params and written by `keyvault.bicep`, so reprovisioning is stable and CD needs no GitHub secret. Apps read them through Key Vault references (`keyVaultUrl` + identity) as ACA secrets `mcp-api-key`, `auth-session-secret`. MCP key rotation: `infra/scripts/rotate-mcp-key.sh` sets `MCP_API_KEYS=new,old` window, then drops `old` (mcp accepts a comma list).
- Hooks never echo values; the azd env file is gitignored (`.azure/`).

## R9. Pre-provision hook

- **Decision**: `infra/hooks/preprovision.sh` (thin, POSIX) calls `uv run --project infra/hooks python -m jrhooks.preprovision`. Checks in order, each with a fix hint: tools (`az` >= 2.60, `azd` >= 1.22.1, `bicep`, `uv`, `docker` or remote build), subscription id and RG existence, required env values, provider registration (10 providers, registers missing), allowed-locations policy assignments (`e56962a6-4747-49cd-b67b-bf8b01975c4c`, `e765b5de-1225-4ba3-bd56-1ac6695af988`) including all four regions, soft-deleted name conflicts (`az cognitiveservices account list-deleted`, `az keyvault list-deleted`), quota (`az cognitiveservices usage list -l eastus2|eastus`) against planned capacities per enabled deployment, effort and ceiling rules (Luna `xhigh`; Sol `<= high`; no `max`; no `gpt-6-astra`), default engine enabled, Entra permission probe when `manageEntraApps=true`, secret ensure (R8). Target runtime under 3 minutes (SC-008).
- Quota usage names are matched by model and SKU (`OpenAI.GlobalStandard.gpt-image-2` pattern); unknown names produce a warning, not a failure (UNVERIFIED names for FLUX and MAI).

## R10. Post-provision hook and extension point

- **Decision**: `infra/hooks/postprovision.sh` calls `python -m jrhooks.postprovision`, which runs ordered steps from `jrhooks/steps/` and then any `infra/hooks/postprovision.d/NN-*.py` modules exposing `run(ctx) -> StepResult` (FR-023). Core steps: `00_wait_rbac` (probe each data plane with backoff up to 10 minutes), `10_blocklists`, `20_search_index`, `30_knowledge` (KS then KB, preview API `2026-08-01-preview`, fallback GA `2026-04-01` without model), `40_connections` (ARM `2025-10-01-preview`), `90_seed`, `99_summary`. Each step is idempotent (PUT with full definition, or compare-then-write) and returns pass, warn or fail; the hook exits non-zero if any fail after running the rest.
- Definitions are data files: `infra/data/search/assets-idx.json`, `infra/data/search/ks-playbooks.json`, `infra/data/search/kb-umkm-playbook.json`, `infra/data/foundry/connections.json`, templated with provisioning outputs. `--recreate-index` required to delete and recreate the index. Foundry IQ holds only the single shared UMKM playbook (`ks-playbooks` over container `playbooks`, `kb-umkm-playbook` on `kb-model`, connection `jr-kb-playbook-mcp`); no per-tenant knowledge objects. Feature 008 registers `postprovision.d/` steps that upload playbook documents and create the prompt agent `jr-playbook-agent`.

## R11. Blocklist sync

- **Decision**: parse `infra/data/blocklists/*.txt` (UTF-8, trim, skip blanks and `#`, `re:` prefix sets `isRegex`); item id `i-` + first 12 hex of SHA-1 of the normalized pattern. For each account where the guardrail exists: list ARM `raiBlocklists/{name}/raiBlocklistItems` (`2024-10-01`), PUT missing, DELETE absent. Then Content Safety data plane on the same endpoint: `PATCH text/blocklists/{name}` and `:addOrUpdateBlocklistItems` / `:removeBlocklistItems` (`2024-09-01`) with an Entra token. Whether the two planes share objects is UNVERIFIED; syncing both is harmless. Effect within about 5 minutes.
- Initial term files: seeded from doc 13 and doc 05 examples; content is owned by the safety feature later (spike S6).

## R12. Model deployments and engine settings

- **Decision**: `models.bicep` takes `textDeployments` (fixed list from 00) and `imageEngines` (array of `{name, engineId, model, version, format, capacity, rpm, account, enabled, preview}`), filtered by flags. Outputs are computed with Bicep lambdas: `IMAGE_MODELS_ENABLED` (engine ids), `IMAGE_DEPLOYMENTS` (JSON map engine id -> deployment), `IMAGE_ENDPOINTS` (JSON map by provider: aoai `https://<eus2>.openai.azure.com/openai/v1/`, bfl the account `endpoint` output, mai `https://<eus>.services.ai.azure.com`), `IMAGE_RATE_LIMITS_RPM`, and the filtered `IMAGE_MODEL_FALLBACK_ORDER`. Engine ids: `gpt-image-2`, `gpt-image-2.5-flare`, `FLUX.2-pro`, `FLUX.1-Kontext-pro`, `gpt-image-1-mini`, `gpt-image-1.5`, `MAI-Image-2.6-Flash`. `image-mini` RPM 5. One engine allowlist (`IMAGE_MODELS_ALLOWED_UMKM`, filtered to enabled engines); no enterprise allowlist and no `image-sunburst` (descope).
- Effort params use `@allowed`: `chatReasoningEffort` in {`xhigh`} for dev (Luna always `xhigh`), `judgeReasoningEffort` and `fallbackReasoningEffort` in {`low`,`medium`,`high`}; the api validator (001 R16) is the second layer.
- Every deployment `raiPolicyName: 'jr-guardrail'`, `dependsOn` guardrail, `versionUpgradeOption: 'OnceNewDefaultVersionAvailable'`. If attaching fails for a format (FLUX, MAI), the per-engine `raiPolicyOverride` param falls back to `Microsoft.DefaultV2`, and post-provision reports it; FLUX outputs always go through Content Safety image analysis in the api (later feature).

## R13. Images and delivery

- **Decision**: azd builds and deploys (`azd deploy <svc>`), with `docker.path`, `docker.context`, `docker.platform: linux/amd64`, `docker.remoteBuild: false` in CD (runner has Docker) and an Operator override `JR_REMOTE_BUILD=true` for machines without Docker. Image tag set through `docker.tag: ${JR_IMAGE_TAG}` (CD sets the commit SHA; local defaults to `local-<timestamp>`). Registry push uses the signed-in identity (AcrPush at RG for the pipeline, Contributor for the Operator).
- Dockerfiles: `Dockerfile.web` at repo root (bun install and `next build` in a `oven/bun:1.3.9` stage, runtime `node:22-slim` with `.next/standalone`, `public`, `.next/static`, `USER node`, port 3000); `services/api/Dockerfile` (`python:3.12-slim`, `uv sync --frozen --no-dev`, non-root `app` user, `uvicorn main:app --host 0.0.0.0 --port 8000 --proxy-headers`); `services/mcp/Dockerfile` (same base, port 8000). `.dockerignore` files keep `.env*`, `.azure`, `node_modules`, `.next` out.
- **Alternatives**: ACR Tasks remote build always (depends on ACR Tasks availability on the subscription); GitHub Container Registry (extra auth, egress).

## R14. Minimal MCP server

- **Decision**: `services/mcp` uv project, `mcp` SDK 2.2 `FastMCP` stateless streamable HTTP mounted at `/mcp` in Starlette, an ASGI middleware requiring `x-api-key` in `MCP_API_KEYS` (constant-time compare) on every path except `/healthz`, `MCP_ALLOWED_HOSTS` passed to the transport security settings (avoids the 421 seen in spike S7). No tools registered; `tools/list` returns an empty list. OTel via `azure-monitor-opentelemetry`.

## R15. CI (no Azure)

- **Decision**: extend 001's `.github/workflows/ci.yml` (T088 in 001) with jobs:
  - `infra`: install Bicep CLI (pinned), `bicep build infra/main.bicep` and `bicep lint`, `bicep build-params`, `shellcheck infra/**/*.sh`, `hadolint` on the three Dockerfiles, `actionlint`, `uv run python infra/tools/check_conventions.py` (builds ARM JSON, checks names against 00 patterns, required tags, `ca-jr-api` ingress internal and replicas 1/1, no `gpt-6-astra`, no `listKeys(`, `ca-jr-mcp` `allowInsecure=false`), `uv run pytest infra/hooks/tests` (pure-function tests: blocklist parsing and ids, engine output computation, effort validation, quota matching).
  - `workflow-guard`: fails if any workflow except `cd.yml`'s replacement `deploy.yml` contains `azure/login` or `id-token: write`.
  - `ci-gate`: `if: always()`, needs all jobs, fails on any failure or unexpected skip; the single required check.
- Path filters only decide which heavy jobs run; `ci-gate` treats path-skipped jobs as success.

## R16. CD workflow `deploy.yml`

- **Decision**: triggers `push` to `main` and `workflow_dispatch` (inputs `services`, `provision`, `skip_e2e`). `permissions: id-token: write, contents: read`. `environment: dev`. `concurrency: {group: jr-dev-deploy, cancel-in-progress: false}` (shared with any future eval workflow). Steps: checkout; `dorny/paths-filter` (pinned) for web, api, mcp, infra; setup uv, bun, Node 22; `azure/login@v2` OIDC; `Azure/setup-azd` (pinned); `azd auth login --federated-credential-provider github`; `azd env new dev` or select, set values from `vars`, `AZURE_PRINCIPAL_TYPE=ServicePrincipal`, `manageEntraApps=false`; if infra changed or `provision`: `azd provision --preview` to `$GITHUB_STEP_SUMMARY`, then `azd provision --no-prompt` (hooks run); else `azd env refresh`; `azd deploy` per selected service with `JR_IMAGE_TAG=${GITHUB_SHA}`; wait for the new revision healthy; happy path (R17); summary with URLs, tags and result; upload artifacts.
- Actions pinned to major versions or SHAs; Dependabot for actions.

## R17. Playwright happy path against dev

- **Decision**: `e2e/dev/happy-path.spec.ts` with project `dev` in `playwright.config.ts` (001 T093 adapts existing specs; 002 adds the `dev` project, `E2E_BASE_URL`, and the quota guard). Flow: open `/login`, demo login, assert Bahasa seller home for Bu Sari, start a self-test run (`durationSeconds=10`), wait for `run.succeeded` in the timeline. Quota guard fixture `e2e/fixtures/quota-guard.ts` counts requests to image-run kinds (`POST /api/v1/runs` with a kind listed in `E2E_IMAGE_RUN_KINDS`) and aborts the test before a second one (`E2E_MAX_IMAGE_RUNS=1`); `retries: 0` for image specs. Report and traces uploaded as `playwright-dev-report`. Tests tag nothing in data beyond using the demo tenant (demo writes are limited by 001 policy).

## R18. Observability

- **Decision**: api (001 R18) and mcp use `azure-monitor-opentelemetry` (`configure_azure_monitor`), web uses `@azure/monitor-opentelemetry` in `instrumentation.ts` (server only; new dependency). Env: `APPLICATIONINSIGHTS_CONNECTION_STRING`, `OTEL_SERVICE_NAME` (`jr-web`, `jr-api`, `jr-mcp`), `OTEL_RESOURCE_ATTRIBUTES=deployment.environment=dev`, `ENABLE_SENSITIVE_DATA=true` (dev only), `OTEL_SEMCONV_STABILITY_OPT_IN=gen_ai_latest_experimental`. ACA environment logs to `log-jr-dev`. Diagnostic settings (allLogs + AllMetrics) on both AI accounts, Search, Cosmos, Storage blob service and Key Vault. Foundry project tracing: App Insights connection on `proj-jr-dev` created by post-provision step `40_connections`; warning if the cross-region link is rejected.
- Alerts (`alerts.bicep`): A1 scheduled query on App Insights dependencies with 429 to image deployments (> 3 in 5 min, sev 2); A4 metric `RAIRejectedRequests` on `ai-jr-eus2-*` (> 10 in 15 min, sev 3); A5 metric `Replicas` on `ca-jr-api` (min < 1 for 5 min, sev 1); A6 `RestartCount` (> 2 in 15 min, sev 2); A7 `Requests` with 5xx on `ca-jr-api` (> 5 in 5 min, sev 2); A15 scheduled query on mcp requests with result code 401 (> 50 in 15 min, sev 3).
- Workbook `wb-jr-dev` from `infra/monitoring/wb-jr.workbook.json`, deployed with a stable GUID name and display name `wb-jr-dev`.

## R19. Budget

- **Decision**: `Microsoft.Consumption/budgets@2024-08-01` named `budget-jr-dev` at RG scope, `timeGrain: Monthly`, amount param `budgetAmount` default 150 (USD), `startDate` param defaulting to `utcNow('yyyy-MM-01')`, notifications Actual 50/80/100 and Forecasted 100 to `JR_OWNER` email and `ag-jr-dev`. No daily grain exists, so doc 08 A14 is replaced by the forecast notification (spec FR-054).

## R20. Teardown

- **Decision**: `infra/scripts/teardown.sh` (confirmation unless `--yes`): 1) export to `./teardown-export/<timestamp>/` (azcopy with Entra auth for blob containers, Cosmos JSONL via a small Python exporter skipping `events`, Search index/KS/KB definitions, guardrail and workbook definitions, cost CSV via `az costmanagement query`); 2) delete resources tagged `azd-env-name=dev` in dependency order (container apps, environment, alerts/workbook/budget/action group, Search, AI accounts, Cosmos, Storage, Key Vault, registry, monitoring, identities) with retries; never delete the RG, untagged resources or pre-existing RG role assignments (FR-064); 3) purge soft-deleted `ai-jr-*` accounts and `kv-jr-*` vault; delete the Log Analytics workspace with `--force`; 4) verify and print pass/fail. `--include-identities` also removes the Entra apps (`jr-api-dev`, `jr-web-dev`) and optionally `sp-jr-gh-dev`.
- `azd down` is not used (it deletes the whole group).

## R21. Template removal

- **Decision**: delete `infra/bicep/`, `infra/scripts/deploy.sh`, `deploy-frontend.sh`, `deploy-backend.sh`, `.github/workflows/cd.yml`; update `next.config.ts` comment (standalone for containers), `.agent/docs/azure-deployment.md`, `AGENTS.md`, `CLAUDE.md`, `GEMINI.md` command sections to azd; remove `AZURE_WEBAPP_PUBLISH_PROFILE_*` mentions.

## R22. Spikes and fallbacks (no structural change)

| Spike | Effect on 002 if it fails | Lever |
|---|---|---|
| S1 model deploys | Engine flag off; emergency `chat`/`chat-fallback` to `gpt-5.6-*` | params |
| S4 cross-region Foundry IQ / tracing | KB GA fallback; plain index; tracing warning | post-provision fallback |
| S5 SSE past 240 s | D4 workload profile / premium ingress | param (not built) |
| S7 MCP on ACA | allowed hosts setting | mcp setting |
| S10 image quota | keep capacity 5, second engine | params |
