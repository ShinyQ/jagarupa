# Feature Specification: Infrastructure and Delivery (dev environment)

**Feature Branch**: `002-infra-deploy`

**Created**: 2026-09-30

**Status**: Draft

**Input**: User description: "Infrastructure and delivery for JagaRupa's single `dev` environment. azd project + resource-group-scope Bicep with Azure Verified Modules deploying into the existing RG-RnD-JagaRupa (subscription IUR-AI-ML-9K) across 4 regions with one location parameter per module: Indonesia Central (Log Analytics, App Insights, ACR, Container Apps env, ca-jr-web external, ca-jr-api internal ingress min=max 1, ca-jr-mcp external with x-api-key, Storage with all containers, Cosmos serverless with all containers and partition keys incl. those from 001, Key Vault, user-assigned identities), East US 2 (Foundry resource + project, all model deployments with flags per 00-conventions, jr-guardrail and blocklists jr-id-terms/jr-brand-banned, Content Safety), East US (Vision resource for multimodal embeddings + Read OCR, optional image-mai), Sweden Central (AI Search Basic with semantic ranker, index and Foundry IQ objects created by post-provision scripts). Keyless RBAC role assignments cross-region, app settings and env vars per conventions (effort settings, image engine settings), Entra app registrations needed by 001 (api app reg, web OIDC), preprovision quota checks, postprovision seeding (demo tenant, allowlist), Dockerfiles for web/api/mcp. GitHub Actions: CI (lint, typecheck, contract tests, bicep build/lint, no Azure) on every PR; CD via OIDC (sp-jr-gh-dev federated credential) on merge to main deploying images to ACA then running a quota-safe Playwright happy path (1 image run) against dev, also manual dispatch. Observability plumbing (OTel exporter, action group, workbook placeholder, budget with 50/80/100% alerts), cost guardrails and teardown. Remove the inherited App Service Bicep, scripts and cd.yml. Out of scope: pilot network hardening (doc 11) beyond noting it."

## Context

Feature 001 (Platform Foundation) defines the application skeleton (two surfaces, tenancy, run lifecycle, credits, contracts) and states that it is validated against the real `dev` environment "provisioned by feature 002". It depends on this feature for: the api app registration and its audience plus `API_TRUSTED_CALLER_OIDS`, the web Entra ID sign-in registration (the only interactive sign-in, used by every seller; Entra External ID and Google sign-in are removed per Clarifications), the `users` and `usage_ledger` containers, the session signing key, the api running as exactly one replica, and the main-branch end-to-end workflow. This feature provides all of them, plus the AI layer later features rely on.

Sources of truth: `docs/deployment/00-conventions.md` (names, regions, SKUs, models, flags, app settings; wins over every other doc), `docs/research/technical/21-region-placement.md` (placement), `22-model-selection.md` section 5 (deployments and app settings), `13-guardrails-and-safety.md` (guardrail), `18-risks-and-spikes.md` (spikes), deployment docs 01 to 11, and the constitution v2.0.0.

Terms used below:

- **Operator**: a JagaRupa team member with deployer rights on `RG-RnD-JagaRupa` who runs provisioning from a workstation.
- **Pipeline identity**: the non-human identity used by GitHub Actions to deploy (`sp-jr-gh-dev`), authenticated with a federated credential (no stored password).
- **App identities**: the per-app user-assigned identities `id-jr-web`, `id-jr-api`, `id-jr-mcp`.
- **Data-plane objects**: objects created inside services after the resources exist (Search index, Foundry IQ knowledge source and knowledge base, Foundry project connections, blocklist items, seed data).
- **Engine flags**: the `JR_DEPLOY_IMAGE_*` switches that decide which image engines are deployed.

## Clarifications

### Session 2026-09-30

- Q: How are the workforce-tenant app registrations required by 001 (api audience `api://jr-api-dev`, web Entra sign-in with a federated credential for `id-jr-web`) created and kept up to date? → A: Declaratively with the Bicep Microsoft Graph extension, next to the identities they trust.
- Q: Does the Entra External ID (CIAM) tenant for seller email OTP and Google sign-in exist, and who creates it? → A: Deferred (superseded by the descope session below: External ID and Google sign-in are removed, not deferred).
- Q: What form and scope does the CD pipeline identity `sp-jr-gh-dev` take? → A: A dedicated app registration service principal, created once by a repo bootstrap script, with Contributor plus Role Based Access Control Administrator (conditioned to the listed role ids) scoped to `RG-RnD-JagaRupa`, and a federated credential whose subject is limited to this repository's GitHub environment `dev`.
- Q: What does teardown delete? → A: Only JagaRupa resources (tagged `azd-env-name=dev`) plus purge of their soft-deleted AI accounts and vault; the existing `RG-RnD-JagaRupa`, its tags and its RBAC are kept.
- Q: Which partition key do the later-feature containers `brands`, `assets`, `approvals` use? → A: Hierarchical `/tenantId`, `/id`, same as 001's tenant-owned containers (assumed, pending user review).

### Session 2026-09-30 (descope)

- Q: Is banking / enterprise still in scope for the dev environment? → A: No, hard removed. No `t-bank-nusantara-prima` tenant, no bank roles or first Admin seeding, no enterprise per-tenant blob containers (`ent-<tenantId>`), no `brandbooks` container, no tier anywhere in settings (judge escalation is fixed borderline-only policy with no mode setting, one engine allowlist `IMAGE_MODELS_ALLOWED_UMKM`, no `IMAGE_MODELS_ALLOWED_ENTERPRISE`).
- Q: Is Entra External ID (seller email OTP and Google sign-in) still a follow-up? → A: No, removed (not deferred). Microsoft Entra ID (workforce) plus demo login is the only sign-in for everyone; the `jr-web-dev` registration serves all users, sellers included. No CIAM tenant, registration, user flow or `EXTERNAL_ID_*` settings are ever provisioned, and no follow-up is recorded.
- Q: Is the `gpt-image-2.5-sunburst` engine still deployable? → A: No. The `image-sunburst` deployment and `JR_DEPLOY_IMAGE_SUNBURST` flag are removed.
- Q: What Foundry IQ objects does this feature create? → A: Only the single shared UMKM playbook: knowledge source `ks-playbooks` over Blob container `playbooks`, knowledge base `kb-umkm-playbook` (`kb-model` = `gpt-5.6-luna`) and Foundry project connection `jr-kb-playbook-mcp`. `ks-brandbooks`, `kb-brand`, `jr-kb-brand-mcp` and `jr-brand-agent` are removed; the prompt agent `jr-playbook-agent` and playbook content are created by feature 008 through the post-provision extension point.
- Q: What does seeding create? → A: Only the demo tenant `t-umkm-busari` (with its demo owner membership and credit grant) plus the sign-in allowlist setting. Allowlisted Entra users get their UMKM owner tenant auto-created by 001 at first sign-in.

### Session 2026-09-30 (implementation)

- Q: The Operator has only Contributor (no `Microsoft.Authorization/*/write`); how are role assignments made? → A: All ARM role assignments are behind `JR_DEPLOY_ROLE_ASSIGNMENTS` (default `false`); Cosmos SQL data-plane role assignments are always created. An Owner either grants Role Based Access Control Administrator on the RG (then `JR_DEPLOY_ROLE_ASSIGNMENTS=true`) or runs `infra/scripts/grant-rbac.sh` (then `JR_RBAC_READY=true`). Keys are never a fallback. App deploy and live verification wait for the grant.
- Q: AI Search Basic failed in `swedencentral` (`ResourcesForSkuUnavailable`); where does Search go? → A: `southeastasia` (user approved; semantic ranker, agentic retrieval and AI enrichment supported). `locationSearch` default changed; FR-003 and FR-021 read `southeastasia`.
- Q: Which `gpt-image-2.5-flare` version is deployable? → A: `2026-09-08` in `eastus2` (the catalog lists no 2026-09-09).
- Q: Which engine ids do the `IMAGE_*` settings use? → A: 001's catalog ids, which equal the model names (`FLUX.2-pro`, `FLUX.1-Kontext-pro`, `MAI-Image-2.6-Flash`, ...).
- Q: AVM modules or native resources? → A: Native resource types in small per-region modules (same layout as R1); AVM registry modules are not used, so builds need no registry restore besides the Graph extension.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Provision the dev foundation from a clean checkout (Priority: P1)

An Operator clones the repository, sets a handful of environment values (owner, engine flags, sign-in allowlist) and runs one provisioning command. Before anything billable is created, a preflight checks sign-in, subscription, resource group, allowed-locations policy, resource providers, model quota and configuration guardrails, and stops with a precise message if something is wrong. Provisioning then creates the app and data layer in Indonesia Central inside the existing `RG-RnD-JagaRupa`: monitoring workspace and telemetry resource, container registry, container apps environment with three container apps (placeholder images until first deploy), storage account with every blob container, serverless Cosmos DB with every container and partition key, Key Vault, and the three app identities. Running the same command again changes nothing.

**Why this priority**: every other story and feature 001 need these resources; without them nothing can be validated (no mock mode).

**Independent Test**: on a subscription where `RG-RnD-JagaRupa` exists and is empty of JagaRupa resources, run the provisioning command; then list the resource group and verify each resource, container and partition key against the conventions; re-run and verify zero changes.

**Acceptance Scenarios**:

1. **Given** the Operator is signed in with deployer rights and the resource group exists, **When** they run provisioning, **Then** all app and data resources named in `00-conventions.md` exist in `indonesiacentral` with the documented SKUs and tags (`azd-env-name`, `app=jr`, `owner`, `costCenter=hackathon`), and the resource group itself is not recreated or modified beyond deployments.
2. **Given** provisioning finished, **When** the Operator lists Cosmos DB database `jr`, **Then** it contains `tenants` (`/tenantId`), `users` (`/userId`), `runs`, `usage_ledger` and `audit` (hierarchical `/tenantId`, `/id`), `events` (`/runId`, default time-to-live 7 days), and the later-feature containers `brands`, `assets`, `approvals` (hierarchical `/tenantId`, `/id`).
3. **Given** provisioning finished, **When** the Operator lists blob containers, **Then** `originals`, `library`, `assets`, `brandkits`, `playbooks`, `raw-generations` and `cutouts` exist, shared-key access is disabled, and cross-origin reads are allowed only from the web app origin.
4. **Given** the `gpt-image-2` quota in East US 2 is below the requested image capacity, **When** the Operator runs provisioning, **Then** the preflight fails before any resource is created and names the model, region, available and requested capacity, and the quota request link.
5. **Given** a subscription allowed-locations policy that excludes one of the four regions, **When** the preflight runs, **Then** it fails and names the blocked region.
6. **Given** a successful provisioning, **When** the Operator runs it again with no changes, **Then** it completes with no resources created, replaced or deleted and no duplicate role assignments.
7. **Given** a Key Vault or AI account with the same name is soft-deleted from an earlier teardown, **When** the preflight runs, **Then** it reports the conflict and the exact purge command instead of failing midway.

---

### User Story 2 - AI layer: models, safety, vision and search ready for later features (Priority: P1)

The same provisioning run creates the AI layer across three more regions: in East US 2 the Foundry resource and project `proj-jr-dev` with every default model deployment (`chat`, `vision-judge`, `chat-fallback`, `kb-model`, `embed`, `image-gpt2`) and each image engine whose flag is on, all attached to the `jr-guardrail` policy with the `jr-id-terms` and `jr-brand-banned` blocklists; in East US the Vision resource for multimodal embeddings and Read OCR, plus `image-mai` only when its flag is on; in Sweden Central the AI Search Basic service with semantic ranker. After resources exist, post-provision steps load blocklist items from versioned text files, create the `assets-idx` index, the `ks-playbooks` knowledge source and the `kb-umkm-playbook` knowledge base (the single shared UMKM playbook), and the Foundry project connections. The api receives every model, effort and image engine setting from provisioning outputs so no value is typed by hand.

**Why this priority**: later features (generation, Guardian, library, playbook agent) cannot start without the models, guardrail and search objects, and quota lead time makes this the longest-lead item (spikes S1, S4, S10).

**Independent Test**: after provisioning, list model deployments, the guardrail and blocklists, the Search index and knowledge objects, and call each text model once with the api identity; verify the api's effective settings match the conventions.

**Acceptance Scenarios**:

1. **Given** default flags (`FLARE=true`, `FLUX=true`, `MAI` per environment value, others `false`), **When** provisioning completes, **Then** exactly the default deployments plus the flagged engines exist with the model versions, SKU type and capacities in `00-conventions.md`, each engine deployment created one at a time, and every deployment in East US 2 references `jr-guardrail`.
2. **Given** `JR_DEPLOY_IMAGE_MAI=true`, **When** provisioning completes, **Then** `image-mai` exists on the East US Vision resource and the guardrail and both blocklists are replicated there; **Given** it is `false`, **Then** no image deployment exists in East US.
3. **Given** the configured effort values, **When** the preflight runs with `CHAT_REASONING_EFFORT` other than `xhigh`, or `JUDGE_REASONING_EFFORT` or `FALLBACK_REASONING_EFFORT` above `high`, or any deployment naming `gpt-6-astra`, **Then** provisioning is refused with a message citing the model ceiling rule.
4. **Given** the default image engine is not among the enabled engines, **When** the preflight runs, **Then** it fails and says which flag to turn on.
5. **Given** provisioning completes, **When** the api settings are inspected, **Then** `IMAGE_MODELS_ENABLED`, `IMAGE_DEPLOYMENTS`, `IMAGE_ENDPOINTS` and `IMAGE_RATE_LIMITS_RPM` list only deployed engines, `IMAGE_MODEL_DEFAULT=gpt-image-2`, `IMAGE_ALLOW_PREVIEW_MODELS=false`, and the effort settings are `xhigh`, `high`, `high`.
6. **Given** the blocklist source files contain a new term, **When** post-provision runs, **Then** the term is present in both blocklists within one run, re-running creates no duplicates, and a term removed from the file is removed from the list.
7. **Given** post-provision completes, **When** the Operator queries Search, **Then** `assets-idx` exists with a `tenantId` filterable field, the text and image vector fields and a semantic configuration; `ks-playbooks` points at the `playbooks` container and `kb-umkm-playbook` uses `kb-model`.
8. **Given** a preview-only step (knowledge base, project connections) is rejected by the service, **When** post-provision runs, **Then** it applies the documented fallback (generally available knowledge base API without a model) or reports a named, non-fatal warning, and all other steps still complete.

---

### User Story 3 - Deploy the three apps and sign in on dev (Priority: P1)

The Operator (and later the pipeline) builds container images for web, api and mcp from Dockerfiles in the repo and deploys them to the container apps. The web app is reachable at its public URL; the api is reachable only from inside the environment; the mcp app is reachable publicly but answers only requests carrying the correct API key. Sign-in registrations required by 001 exist: the api registration exposing the audience `api://jr-api-dev` and the Entra ID web sign-in registration, which serves every user (sellers included). Post-provision seeds the demo tenant `t-umkm-busari`, the demo identity membership and the sign-in allowlist. A judge can open the web URL, use demo login, land on the Bu Sari seller home and run a short self-test run.

**Why this priority**: this is the first end-to-end proof that 001 works on real Azure, and the minimum demoable environment.

**Independent Test**: deploy all three apps, then from a browser use demo login and a short self-test run; from outside Azure confirm the api URL does not resolve or refuses, and the mcp URL returns 401 without the key.

**Acceptance Scenarios**:

1. **Given** provisioning is done, **When** the Operator deploys all apps, **Then** each container app runs the new image tagged with the commit identifier, health probes pass, and the api runs exactly one replica (minimum and maximum 1).
2. **Given** the apps are deployed, **When** anyone on the internet calls the api hostname, **Then** the request is not served; **When** the web app calls the api from inside the environment with its managed identity token for `api://jr-api-dev`, **Then** the api accepts it because the web identity's object id is in `API_TRUSTED_CALLER_OIDS`.
3. **Given** the mcp app is deployed, **When** a request arrives without the `x-api-key` header or with a wrong value, **Then** it is refused with 401; with the key from Key Vault it is served, and the mcp app never serves plain HTTP.
4. **Given** seeding ran, **When** a judge chooses demo login on the dev URL, **Then** they land in `t-umkm-busari` with the seeded credit balance; re-running seeding changes nothing and never resets balances already spent.
5. **Given** an email is in the sign-in allowlist, **When** that person signs in with Microsoft for the first time, **Then** 001 auto-creates their UMKM owner tenant with the free-plan credit grant; a non-allowlisted account sees "no access yet".
6. **Given** provisioning is done, **When** the sign-in page is opened on `dev`, **Then** only Microsoft sign-in and demo login are offered, no `EXTERNAL_ID_*` setting exists, and the `SELLER_ALLOWLIST` setting holds the allowlisted Entra emails.
7. **Given** secrets are needed (MCP key and session signing key), **When** the apps start, **Then** each secret is read from Key Vault through the app identity; no secret value appears in app settings, source, workflow files or logs.

---

### User Story 4 - Pull request CI without Azure (Priority: P2)

Every pull request runs lint, typecheck, build, contract tests (OpenAPI snapshot diff, SSE event schema, MCP schema lint), the cross-tenant tests, infrastructure template build and lint, naming-convention checks and the em dash check, all without any Azure credentials. One aggregate check is the single required status for merging.

**Why this priority**: protects frozen contracts and infra templates for parallel coding agents; cheap and fast.

**Independent Test**: open a PR that breaks a Bicep file and another that adds `anyOf` to an MCP schema; both fail with a clear message; a clean PR passes; the workflow file contains no Azure sign-in step.

**Acceptance Scenarios**:

1. **Given** a PR changes only infrastructure templates, **When** CI runs, **Then** the infra job builds and lints every template and parameter file and fails on any error or on a resource name that breaks the conventions.
2. **Given** any PR, **When** CI runs, **Then** no job signs in to Azure or reads Azure secrets, and the aggregate gate reports failure if any required job fails or is skipped unexpectedly.
3. **Given** 001's CI jobs already exist, **When** this feature lands, **Then** 001's jobs are kept unchanged and the infra and Dockerfile checks are added alongside them.

---

### User Story 5 - Continuous delivery with a quota-safe happy path (Priority: P2)

When a PR merges to `main`, the pipeline signs in to Azure with the pipeline identity's federated credential, previews and applies infrastructure changes only when infrastructure files changed (or when requested), builds and deploys the changed apps, then runs the Playwright happy path against the dev URL. The happy path uses demo login and runs at most one image-generating run (once an image run kind exists; until then, a self-test run). The same workflow can be started manually with a choice of services and an option to force provisioning. Deployments never overlap.

**Why this priority**: removes manual steps once US1 to US3 work; required by the constitution for e2e on main.

**Independent Test**: merge a trivial web change; observe the pipeline deploy only web, run the happy path, and publish its report; trigger it manually with "provision" and see the preview in the run summary.

**Acceptance Scenarios**:

1. **Given** a merge to `main` touching only `services/api`, **When** CD runs, **Then** only the api image is built and deployed, provisioning is skipped, and the happy path runs afterwards.
2. **Given** a merge touching `infra/`, **When** CD runs, **Then** an infrastructure preview is written to the run summary before the change is applied.
3. **Given** two merges land within a minute, **When** CD runs, **Then** the second run waits for the first to finish (no cancellation mid-deploy, no parallel deploys to dev).
4. **Given** the happy path runs, **When** it completes, **Then** it has triggered at most one image generation in total, retried nothing that consumes image quota, and uploaded its report and trace as artifacts; a 429 from the image engine is reported as a quota finding, not silently retried.
5. **Given** the pipeline identity, **When** its permissions are reviewed, **Then** it can only act on `RG-RnD-JagaRupa` (plus the read-only quota checks), it uses no password or client secret, and its federated credential accepts only this repository's `dev` environment.
6. **Given** the happy path fails, **When** the Operator reads the run, **Then** the failing step, the dev URL, the deployed image tags and a link to the Playwright report are in the run summary.

---

### User Story 6 - Observability and cost guardrails (Priority: P3)

The three apps export OpenTelemetry traces, logs and metrics to Application Insights; AI, data and Key Vault resources send diagnostic logs to the Log Analytics workspace; the Foundry project traces into the same telemetry resource. An action group routes alerts by email to the owner. A starter set of alerts (api replica down, restarts, 5xx, image throttling, safety blocks, MCP 401 spikes) and a placeholder workbook `wb-jr-dev` exist. A monthly budget `budget-jr-dev` on the resource group notifies at 50, 80 and 100 percent of actual spend and at 100 percent of forecast.

**Why this priority**: needed before the demo rehearsal and to avoid surprise spend, but not needed to start coding later features.

**Independent Test**: after deploy, run one self-test run and find its trace in Application Insights within 5 minutes; fire a test notification from the action group; confirm the budget and its thresholds in Cost Management.

**Acceptance Scenarios**:

1. **Given** the apps are deployed, **When** a self-test run executes, **Then** its spans with `jagarupa.*` attributes and the service names `jr-web`, `jr-api`, `jr-mcp` are queryable within 5 minutes.
2. **Given** the budget exists, **When** actual spend crosses 50, 80 or 100 percent of the monthly amount, **Then** the owner email and the action group are notified.
3. **Given** the api replica count drops below 1 for 5 minutes, **When** the alert evaluates, **Then** a severity 1 alert reaches the action group.
4. **Given** the workbook placeholder, **When** it is opened, **Then** it shows at least run volume, run latency, image throttling and safety blocks from live data, and its definition is versioned in the repo.

---

### User Story 7 - Clean slate: remove template delivery and tear down safely (Priority: P3)

The inherited App Service infrastructure (subscription-scope Bicep, App Service modules, zip-deploy scripts) and the publish-profile CD workflow are removed so there is exactly one way to deploy. A documented, scripted teardown exports what must be kept, deletes the JagaRupa resources (keeping the existing resource group, its tags and RBAC), purges soft-deleted AI accounts and Key Vault so names and quota are released, and verifies nothing billable remains; the environment can then be recreated from scratch.

**Why this priority**: avoids confusion and duplicate spend; teardown is needed at the end of the hackathon, not at the start.

**Independent Test**: search the repo for App Service artifacts (none); run teardown on dev, verify the checklist, then provision again successfully with the same names.

**Acceptance Scenarios**:

1. **Given** this feature is merged, **When** the repo is searched, **Then** no App Service Bicep, zip-deploy script, publish-profile secret reference or `cd.yml` remains, and docs point to the new commands.
2. **Given** the Operator runs teardown, **When** it completes, **Then** no resource tagged `azd-env-name=dev` remains, no soft-deleted `ai-jr-*` account or `kv-jr-*` vault remains, and the verification step prints a pass/fail list; `RG-RnD-JagaRupa` still exists with its tags and pre-existing role assignments.
3. **Given** teardown completed, **When** the Operator provisions again, **Then** it succeeds with the same resource names and no manual purge.

---

### Edge Cases

- **Quota short for a flagged engine** (for example `image-flare` not available in East US 2): the preflight fails for that engine and tells the Operator to set its flag to `false`; the default engine is never silently dropped.
- **Model or engine not yet offered in the region** (UNVERIFIED items: `gpt-image-2.5-*`, FLUX format value, MAI in East US): deployment of that engine fails with the provider error surfaced; the documented response is to turn its flag off and re-run, which must succeed.
- **Role assignment propagation delay** (5 to 10 minutes) right after provisioning: post-provision retries data-plane calls with backoff for up to 10 minutes before failing with the role and scope it was waiting for.
- **Concurrent model deployments** returning "another operation is in progress": model deployments are serialized.
- **Search Basic unavailable in Sweden Central** ("high demand" or policy): provisioning fails with a clear message; there is no in-policy fallback region, so the Operator must request an exception (Southeast Asia or Central US) and set the Search location parameter; no code changes are needed.
- **Cross-region Foundry IQ or trace export rejected** (spike S4): post-provision reports it as a named warning and the documented fallback is applied without blocking the rest of the environment.
- **Cosmos serverless unavailable in Indonesia Central at creation**: provisioning fails and names the fallback (provisioned autoscale), which is a parameter change, not a code change.
- **Event tenant refuses app registration creation**: preflight fails with the missing permission; the Operator asks the tenant admin to grant Application Developer (or create the registrations from the same Bicep definition).
- **Pipeline runs on a fork or PR**: CD never runs; CI runs without secrets.
- **Deploy while a run is in flight**: any api revision change drops in-flight runs (single replica, in-memory registry); 001 recovery marks them failed with refund. The pipeline states this in its summary; manual dispatch offers a "skip api" option.
- **Re-seeding after real usage**: seed steps are idempotent upserts that never overwrite balances, memberships or settings changed by users.
- **MCP key rotation**: supports a dual-key window (new and old accepted) so clients can switch without downtime.
- **Budget alert fired**: notification only; no resources are stopped automatically (see Assumptions).
- **Operator machine on Apple silicon**: images are always built for `linux/amd64` (remote build or explicit platform).

## Requirements *(mandatory)*

### Functional Requirements

**Project layout and parameters**

- **FR-001**: The repository MUST contain one azd project definition (`azure.yaml`) with services `web` (repo root Next.js app), `api` (`services/api`) and `mcp` (`services/mcp`), each hosted on a container app, and pre-provision and post-provision hooks for POSIX shells.
- **FR-002**: Infrastructure MUST be declared as resource-group-scope Bicep under `infra/` using Azure Verified Modules where a module exists, deploying into the existing `RG-RnD-JagaRupa` on subscription `IUR-AI-ML-9K`; it MUST NOT create, rename or delete the resource group.
- **FR-003**: Each regional module MUST take its own location parameter: `locationApp=indonesiacentral`, `locationAi=eastus2`, `locationVision=eastus`, `locationSearch=southeastasia`, fed from `AZURE_LOCATION`, `AZURE_AI_LOCATION`, `AZURE_VISION_LOCATION`, `AZURE_SEARCH_LOCATION`. Moving a service to a fallback region MUST be a parameter change only.
- **FR-004**: All names MUST follow `00-conventions.md` (prefix `jr`, `{env}=dev`, `resourceToken = uniqueString(subscription().id, environmentName)`, Key Vault using the first 5 characters). Every resource MUST carry tags `azd-env-name`, `app=jr`, `owner`, `costCenter=hackathon`, and container apps also `azd-service-name`.
- **FR-005**: Provisioning MUST be idempotent: a second run with unchanged inputs creates, replaces or deletes nothing; role assignment names MUST be deterministic from (scope, principal, role).

**App and data layer (Indonesia Central)**

- **FR-006**: Provision Log Analytics `log-jr-dev` (30-day retention) and workspace-based Application Insights `appi-jr-dev`.
- **FR-007**: Provision container registry `crjrdev{token}` (Basic, admin user disabled); app identities pull images with the registry pull role, granted before the apps are created.
- **FR-008**: Provision container apps environment `cae-jr-dev` (Consumption workload profile) wired to `log-jr-dev`.
- **FR-009**: Provision `ca-jr-web` (0.5 vCPU, 1 GiB, min 1 replica, external HTTPS ingress), `ca-jr-api` (1 vCPU, 2 GiB, min 1 and max 1 replica, internal ingress only, single revision mode) and `ca-jr-mcp` (0.5 vCPU, 1 GiB, min 1, external HTTPS ingress, insecure HTTP disabled). Each uses its own user-assigned identity. Re-provisioning MUST keep the currently deployed image.
- **FR-010**: Provision storage account `stjrdev{token}` (StorageV2, ZRS, shared-key access disabled, OAuth default) with containers `originals`, `library`, `assets`, `brandkits`, `playbooks`, `raw-generations`, `cutouts`, and a blob CORS rule allowing only the web app origin. No per-tenant containers exist; tenant isolation is by path and data-plane checks in the application.
- **FR-011**: Provision Cosmos DB account `cosmos-jr-dev` (NoSQL, serverless, local auth disabled, key-based metadata writes disabled, not zone redundant) with database `jr` and containers: `tenants` (`/tenantId`), `users` (`/userId`), `runs`, `usage_ledger`, `audit` (hierarchical `/tenantId`, `/id`), `events` (`/runId`, default TTL 604800 s), and the later-feature containers `brands`, `assets`, `approvals` with hierarchical `/tenantId`, `/id` (assumed per Clarifications; same shape as 001's tenant-owned containers; partition keys are immutable after creation, so a change later means a new container and a data copy).
- **FR-012**: Provision Key Vault `kv-jr-dev-{token5}` in RBAC mode, 90-day soft delete, purge protection off for `dev`. It holds only `mcp-api-key` and `auth-session-secret` (001 session signing key).
- **FR-013**: Provision user-assigned identities `id-jr-web`, `id-jr-api`, `id-jr-mcp` and expose their client ids and object ids as provisioning outputs.

**AI layer (East US 2, East US, Southeast Asia)**

- **FR-014**: Provision Foundry resource `ai-jr-eus2-{token}` (AIServices S0, custom subdomain, local auth disabled, system identity, project management enabled) with project `proj-jr-dev` (system identity) in `eastus2`.
- **FR-015**: Deploy text and embedding models on `ai-jr-eus2-*` exactly as in `00-conventions.md`: `chat` (`gpt-6-luna` 2026-09-22, 200K TPM via `JR_CHAT_CAPACITY`), `vision-judge` (`gpt-6-sol` 2026-09-22, 150K via `JR_JUDGE_CAPACITY`), `chat-fallback` (`gpt-6-sol`, 100K), `kb-model` (`gpt-5.6-luna` 2026-07-09, 50K), `embed` (`text-embedding-3-large` 1). SKU type is `GlobalStandard` via a `textModelSku` parameter that also allows `DataZoneStandard`. No `gpt-6-astra` deployment may exist.
- **FR-016**: Deploy image engines from a single engine list parameter, one deployment at a time: `image-gpt2` (`gpt-image-2` 2026-04-21, capacity `JR_IMAGE_GPT2_CAPACITY` default 5, always on) and, per flag, `image-flare`, `image-flux`, `image-kontext`, `image-mini`, `image-gpt15` on `ai-jr-eus2-*`, and `image-mai` (`MAI-Image-2.6-Flash` 2026-07-31) on `ai-jr-eus-*`. Flag defaults for `dev`: `FLARE=true`, `FLUX=true`, `MAI=false`, `KONTEXT=false`, `MINI=false`, `GPT15=false`; `JR_IMAGE_MODEL_DEFAULT=gpt-image-2`.
- **FR-017**: Create guardrail policy `jr-guardrail` (base `Microsoft.DefaultV2`, blocking) with: hate, sexual and self-harm blocked at Low on input and output; violence at Medium on input and output; jailbreak and indirect attack blocked on input; protected material text blocked on output; blocklists `jr-id-terms` and `jr-brand-banned` on input and output. Attach it to every deployment on `ai-jr-eus2-*` and, when `image-mai` is enabled, replicate policy and blocklists to `ai-jr-eus-*`. If the service rejects attaching it to a deployment type, that deployment stays on `Microsoft.DefaultV2` and post-provision reports it by name.
- **FR-018**: Blocklist items MUST come from versioned files `infra/data/blocklists/jr-id-terms.txt` and `jr-brand-banned.txt` (one term per line, `re:` prefix for patterns, `#` comments) and be synchronized (add, update, remove) to both the guardrail blocklists and the Content Safety text blocklists by post-provision with deterministic item ids.
- **FR-019**: Content Safety (text, image analysis, Prompt Shields) MUST be served by the `ai-jr-eus2-*` endpoint with keyless access; no separate Content Safety resource is created.
- **FR-020**: Provision Vision resource `ai-jr-eus-{token}` (AIServices S0, no project, local auth disabled) in `eastus` for multimodal embeddings and Read OCR.
- **FR-021**: Provision AI Search `srch-jr-dev-{token}` (Basic, 1 replica, 1 partition, semantic ranker free plan, keyless RBAC auth only, system identity) in `southeastasia` (was `swedencentral`, see Clarifications).
- **FR-022**: Post-provision MUST create or update idempotently: index `assets-idx` (fields per deployment doc 03 including filterable `tenantId`, 3072-dimension text vector with a keyless `embed` vectorizer, 1024-dimension image vector, semantic configuration `sem`); knowledge source `ks-playbooks` (blob container `playbooks`, `kb-model`, `embed`, minimal extraction); knowledge base `kb-umkm-playbook` (the single shared UMKM playbook: marketplace, BPOM, halal, UU PK guidance; model `kb-model`, extractive output, retrieval effort `low`), with the generally available no-model knowledge base as fallback; Foundry project connection `jr-mcp` (remote tool, API key header from Key Vault, target the mcp app `/mcp`) and `jr-kb-playbook-mcp` (knowledge base as MCP tool, project identity). No per-tenant knowledge source or knowledge base is created. An index recreate MUST require an explicit flag.
- **FR-023**: The Foundry prompt agent `jr-playbook-agent`, the playbook documents in `playbooks` and the index content are NOT created by this feature (the agent and playbook content are owned by feature 008, which adds them as a `postprovision.d` step; index content by later features); the post-provision hook MUST expose an extension point so later features add their own idempotent data-plane steps without editing core provisioning.

**Identity and keyless access**

- **FR-024**: All service-to-service access MUST be keyless via managed identity and role assignments; no account keys, connection strings with keys or admin credentials in settings. The only exception is the MCP `x-api-key`, stored in Key Vault.
- **FR-025**: Role assignments MUST be created (cross-region where needed) as in deployment doc 04 with these resolved choices: `id-jr-api`: OpenAI User and Cognitive Services User on both AI accounts, Foundry User on the project, Search Index Data Contributor and Reader, Cosmos Built-in Data Contributor on database `jr`, Blob Data Contributor and Blob Delegator on the storage account, Key Vault Secrets User on its secrets, registry pull. `id-jr-mcp`: Blob Data Contributor on `assets`, Blob Data Reader on `library` and `cutouts`, Blob Delegator, Search Index Data Contributor, Cosmos Built-in Data Contributor on database `jr`, Key Vault Secrets User on `mcp-api-key`, registry pull. `id-jr-web`: registry pull, Key Vault Secrets User on `auth-session-secret`. Search identity: Blob Data Reader on `playbooks`, OpenAI User and Cognitive Services User on `ai-jr-eus2-*`. Project identity: Search Index Data Reader, Foundry User on the account. Operator (when a principal id is given) and the pipeline identity: roles needed by post-provision and local development (Search Service and Index Data Contributor, Foundry Project Manager on `ai-jr-eus2-*`, Cognitive Services Contributor on `ai-jr-eus2-*` for blocklist item writes, OpenAI and Cognitive Services User on both AI accounts, Cosmos data contributor, Blob Data Contributor, Key Vault Secrets Officer). The full matrix is in the plan's role-matrix contract.
- **FR-026**: The api container MUST run with `AZURE_CLIENT_ID` of its user-assigned identity; the same holds for web and mcp.
- **FR-027**: An api app registration MUST exist exposing application id URI `api://jr-api-dev` with Azure CLI pre-authorized (for local development per 001 R1). `API_AUDIENCE` MUST equal that URI and `API_TRUSTED_CALLER_OIDS` MUST contain the object id of `id-jr-web` plus the Operator object ids listed in an environment value.
- **FR-028**: A workforce Entra ID web sign-in registration MUST exist, serving every user (sellers included; it is the only interactive sign-in besides demo login) (multi-tenant organizations authority, redirect URI `https://<web fqdn>/api/auth/callback/azure-ad` plus `http://localhost:3000/...` for development) whose credential is a federated identity credential trusting `id-jr-web`; no client secret.
- **FR-029**: Entra External ID (email one-time passcode) and Google sign-in are removed from the product (descope 2026-09-30): no CIAM tenant, registration, user flow, identity provider or `EXTERNAL_ID_*` setting is provisioned, and no follow-up is recorded. The sign-in allowlist (`SELLER_ALLOWLIST`) applies to Entra ID accounts; 001 auto-creates the UMKM owner tenant on an allowlisted user's first sign-in.
- **FR-030**: The api and workforce web registrations (FR-027, FR-028), their service principals, exposed scope, pre-authorized Azure CLI client and federated credential MUST be declared with the Bicep Microsoft Graph extension in the same deployment as the identities, idempotent, with unique names derived from `jr` and the environment. If the tenant refuses app registration creation, provisioning MUST fail in preflight with a message naming the missing directory permission.

**Configuration and secrets**

- **FR-031**: App settings MUST be set by provisioning from outputs, never by hand: for `ca-jr-api` the full list in deployment doc 04 section 4 and `22-model-selection.md` section 5.2 (endpoints, `AOAI_DEPLOYMENT_*`, `CHAT_REASONING_EFFORT=xhigh`, `JUDGE_REASONING_EFFORT=high`, `FALLBACK_REASONING_EFFORT=high`, `GUARDIAN_FIRST_PASS_DEPLOYMENT=chat`, `JUDGE_BORDERLINE_MARGIN=8`, all `IMAGE_*` settings, `GUARDRAIL_POLICY`, `CONTENT_SAFETY_BLOCKLISTS`, Search, Cosmos, Storage, MCP, telemetry, `RUN_REGISTRY=memory`) plus 001's `API_AUDIENCE`, `API_TRUSTED_CALLER_OIDS`, `SELLER_ALLOWLIST`, `RUN_GLOBAL_CONCURRENCY`, `RUN_STREAM_MAX_SECONDS=200`, `DEMO_LOGIN_ENABLED`; for `ca-jr-web` `INTERNAL_API_URL` (api internal URL), `API_AUDIENCE`, `APP_URL`, `AUTH_SESSION_SECRET` (Key Vault reference), `DEMO_LOGIN_ENABLED=true`, Entra ID settings (no External ID settings exist), telemetry; for `ca-jr-mcp` the list in doc 04 including `MCP_REQUIRE_API_KEY=true` and `MCP_ALLOWED_HOSTS`.
- **FR-032**: `IMAGE_MODELS_ENABLED`, `IMAGE_DEPLOYMENTS`, `IMAGE_ENDPOINTS` and `IMAGE_RATE_LIMITS_RPM` MUST be computed from the engine flags so they list only deployed engines; `IMAGE_MODEL_FALLBACK_ORDER` MUST be filtered the same way.
- **FR-033**: Secrets MUST be generated when absent (MCP key 64 hex chars, session secret at least 32 random bytes), written to Key Vault by provisioning, and consumed by apps only through Key Vault references with their managed identity. Secret values MUST NOT be printed in hook or workflow logs.
- **FR-034**: Provisioning outputs MUST include every value `00-conventions.md` and doc 03 list for azd outputs so developers can fill local `.env` files with one command (`azd env get-values`), with no secret values among them.
- **FR-035**: The web container MUST receive runtime settings at start (not baked into the image at build time), so one image works for any environment.

**Preflight and post-provision**

- **FR-036**: The pre-provision hook MUST check, before any billable change: required tools and versions; signed-in subscription equals `IUR-AI-ML-9K` and the resource group exists; required values set (`JR_OWNER`); resource providers registered (App, CognitiveServices, Search, DocumentDB, OperationalInsights, Insights, ContainerRegistry, KeyVault, Storage, ManagedIdentity), registering missing ones; allowed-locations policy includes the four regions; model quota per region and deployment (fail if `gpt-image-2` quota is below the requested capacity, if any enabled engine has zero quota, or if the default engine is disabled; warn if text models are below planned capacity); effort and model ceiling rules (FR-015, US2 scenario 3); soft-deleted name conflicts with purge hints.
- **FR-037**: The post-provision hook MUST, in order and idempotently: wait for role propagation (retry up to 10 minutes), sync blocklists, create Search and Foundry IQ objects and project connections (FR-022), run registered extension steps (FR-023), seed Cosmos (FR-038), and print a short readiness summary (pass, warn, fail per step). A failing step MUST name the step, resource and missing role; later independent steps still run and the hook exits non-zero.
- **FR-038**: Seeding MUST upsert only the demo tenant `t-umkm-busari` (200 credits) with 001's documents and the demo identity's `owner` membership in it, and write the sign-in allowlist into the `SELLER_ALLOWLIST` setting. No other tenant, role or pending membership is seeded. It MUST reuse 001's seed script and never overwrite balances, memberships or settings changed after first seeding.

**Container images**

- **FR-039**: Provide Dockerfiles for web (Next.js standalone output, non-root user, port 3000), api (Python with uv lockfile, non-root, port 8000) and mcp (Python, non-root, port 8000), built for `linux/amd64`, tagged with the git commit SHA, and exposing a health endpoint used by liveness and readiness probes (web `/api/v1/health`, api `/health`, mcp `/healthz`).
- **FR-040**: Because the MCP tools belong to a later feature, this feature MUST ship a minimal `services/mcp` server that enforces the API key and allowed hosts and exposes the health endpoint and an MCP endpoint with an empty tool list, so the container app and the `jr-mcp` connection can be created and tested.

**CI on pull requests**

- **FR-041**: CI MUST run on every pull request and on pushes to `main`, with no Azure sign-in and no Azure secrets, and include: 001's jobs (web lint, typecheck, build, i18n, MCP schema lint, em dash check; api ruff, contract, tenancy, runs, credits and queue tests) unchanged, plus an `infra` job (Bicep build and lint of all templates, shell lint of hook scripts, convention check of names and required tags, Dockerfile lint) and a `ci-gate` job that is the single required check.
- **FR-042**: CI MUST verify that no workflow other than CD contains an Azure sign-in step.

**CD on main and manual dispatch**

- **FR-043**: CD MUST trigger on push to `main` and on manual dispatch with inputs `services` (all, web, api, mcp; default: changed ones), `provision` (boolean) and `skip_e2e` (boolean, manual only).
- **FR-044**: CD MUST authenticate with the pipeline identity `sp-jr-gh-dev` through a federated credential whose subject is limited to this repository's GitHub environment `dev`, with no stored secret. `sp-jr-gh-dev` is an app registration service principal created once by `infra/bootstrap/create-pipeline-identity.sh` (idempotent), holding Contributor, AcrPush and Role Based Access Control Administrator (conditioned to the role ids used by FR-025) on `RG-RnD-JagaRupa` only, plus Cognitive Services Usages Reader at subscription scope for the preflight quota check. Its object id is passed to provisioning (`JR_CI_PRINCIPAL_ID`) for the data roles post-provision needs. Being a directory object, it is untouched by teardown.
- **FR-045**: CD MUST run provisioning (with a preview written to the run summary) only when files under `infra/`, `azure.yaml` or hook scripts changed, or when `provision` is true; otherwise it refreshes environment values from the last deployment.
- **FR-046**: CD MUST build and deploy only the changed services (or those selected), tagging images with the commit SHA and recording the deployed tags in the run summary.
- **FR-047**: CD runs MUST be serialized per environment (queue, never cancel in progress) and share the concurrency group with any other workflow that consumes image quota on dev.
- **FR-048**: After deploy, CD MUST run the Playwright happy path against the dev web URL: demo login, seller home visible in Bahasa, start one run and see it reach a terminal success state through the streamed timeline. The run is a self-test run until an image run kind exists; afterwards the happy path MAY include at most one image-generating run, with image retries disabled. After the happy path, CD MUST run 001's live cross-tenant test suite (`pytest -m live tests/tenancy`) against dev with the pipeline identity (constitution II).
- **FR-049**: The happy path MUST refuse to start more than one image-generating run per workflow execution (hard counter), treat an image 429 as a reported quota finding, and upload the Playwright report and traces as artifacts. Tests MUST only use the demo tenant and mark created data as test data.
- **FR-050**: The CI and CD workflows MUST pin third-party actions to a version and request only the permissions they need (`id-token: write` only in CD).
- **FR-051**: A GitHub environment `dev` MUST be defined with deployment restricted to `main`, holding the non-secret variables (client id, tenant id, subscription id, locations, flags, capacities, effort values, owner) and no Azure secret. `JR_MCP_API_KEY` is not stored in GitHub; it is generated or read from Key Vault by provisioning.

**Observability and cost**

- **FR-052**: web, api and mcp MUST export OpenTelemetry traces, metrics and logs to `appi-jr-dev` using the connection string setting, with `OTEL_SERVICE_NAME` `jr-web`, `jr-api`, `jr-mcp`, `OTEL_RESOURCE_ATTRIBUTES=deployment.environment=dev`, 100 percent sampling on dev and sensitive content recording enabled only on dev.
- **FR-053**: Diagnostic settings MUST send logs and metrics from both AI accounts, Search, Cosmos, Storage and Key Vault to `log-jr-dev`; the Foundry project MUST be connected to `appi-jr-dev` for tracing, with a named warning if the cross-region link is refused.
- **FR-054**: Provision action group `ag-jr-dev` (email to the owner; optional Teams webhook) and the starter alerts: A1 image throttling, A4 guardrail rejections, A5 api replicas below 1 for 5 minutes (severity 1), A6 restarts, A7 api 5xx, A15 MCP 401 spike. Spend is watched by the budget (FR-056), which has no daily grain, so doc 08's A14 daily-spend alert is replaced by the budget's forecast notification. Other alerts from deployment doc 08 are added by the features that emit their signals.
- **FR-055**: Provision workbook `wb-jr-dev` from a versioned JSON definition (placeholder with run volume, run latency, image throttling, safety blocks, spend tiles).
- **FR-056**: Provision budget `budget-jr-dev` on `RG-RnD-JagaRupa`, monthly USD 150 by default (parameter), notifying the owner and `ag-jr-dev` at 50, 80 and 100 percent actual and 100 percent forecast.
- **FR-057**: Cost guardrails MUST include: api and mcp never scale to zero; web minimum 1 on dev (scale to zero after hours is optional and off by default); image capacity kept at the documented defaults unless the Operator raises it; no always-on resources beyond the inventory; image-consuming automation (e2e, evals) serialized with deploys.

**Teardown and template removal**

- **FR-058**: Remove `infra/bicep/**`, `infra/scripts/deploy*.sh`, `.github/workflows/cd.yml`, publish-profile secret references and App Service mentions in `.agent/docs/*`, `AGENTS.md`, `CLAUDE.md` and `GEMINI.md`, replacing them with the azd commands.
- **FR-059**: Provide a teardown script that: exports blob containers, Cosmos containers except `events`, index and knowledge definitions, guardrail and workbook definitions and the month's cost CSV to a local folder; deletes JagaRupa resources only (FR-064); purges soft-deleted AI accounts and the Key Vault; and verifies (no resource tagged `azd-env-name=dev`, no soft-deleted `ai-jr-*` or `kv-jr-*`, budget removed). It MUST ask for confirmation unless `--yes` is passed.
- **FR-060**: Teardown MUST NOT delete the pipeline identity, its federated credential or the app registrations unless `--include-identities` is passed.
- **FR-061**: After teardown, provisioning from scratch MUST succeed with the same names without manual purge.

**Documentation**

- **FR-062**: Update `docs/deployment/00-conventions.md` (Cosmos containers and keys, Key Vault secrets, 001 app settings, new setting names) and the runbook, CI/CD and teardown docs to match what is built, resolving the conflicts listed in Assumptions; add a `infra/README.md` quickstart.
- **FR-063**: Pilot network hardening (deployment doc 11) MUST be listed as out of scope in the docs with a pointer; nothing in `dev` may depend on it.
- **FR-064**: Teardown MUST delete only resources tagged `azd-env-name=dev` (and role assignments it created), then purge soft-deleted AI accounts and the vault. It MUST keep `RG-RnD-JagaRupa`, its tags, its pre-existing role assignments and any untagged resource, and MUST NOT call a whole-group delete (the default `azd down` behavior is not used).

Removed by descope (2026-09-30): none. Rewritten to UMKM-only: FR-010, FR-016, FR-022, FR-023, FR-025, FR-028, FR-029, FR-031, FR-036, FR-038, FR-048, FR-049.

### Key Entities

- **Environment configuration**: the set of values that define `dev` (subscription, resource group, four locations, owner, engine flags and capacities, effort values, sign-in allowlist, Operator object ids, budget amount). Stored as azd environment values locally and as GitHub environment variables for CD; non-secret.
- **Resource inventory**: every Azure resource with name, region, SKU, tags and owner module, as listed in `00-conventions.md`; the check script compares deployed state against it.
- **Model deployment**: name, model, version, format, SKU type, capacity, target account, guardrail, enabled flag. Engine deployments also carry a public engine id (`gpt-image-2`, `gpt-image-2.5-flare`, `FLUX.2-pro`, `MAI-Image-2.6-Flash`, ...) used in `IMAGE_*` settings.
- **Role assignment**: principal (app identity, service identity, Operator, pipeline identity), role, scope; deterministic name.
- **App registration**: purpose (api audience, Entra ID sign-in for all users, pipeline), identifier URI or client id, redirect URIs, credential type (federated or secret with expiry).
- **Secret**: name in Key Vault (`mcp-api-key`, `auth-session-secret`), consumers, rotation rule.
- **Data-plane object**: kind (blocklist, index, knowledge source, knowledge base, connection, seed record), definition file in the repo, owning feature, idempotency key.
- **Seed record**: demo tenant `t-umkm-busari`, its demo owner membership, credit grant, allowlist; tied to 001's data model.
- **Pipeline run**: trigger, commit, services deployed, image tags, provision preview, happy path result, image runs consumed (0 or 1).
- **Alert and budget**: signal, threshold, severity, action group; budget amount, thresholds, recipients.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: From a clean checkout with an empty resource group, an Operator reaches a working dev environment (all resources, data-plane objects, seed data, three apps deployed, demo login works) in under 90 minutes of wall time with no manual portal steps except those explicitly listed in the runbook.
- **SC-002**: A second provisioning run with no input changes reports zero resource changes and finishes in under 15 minutes.
- **SC-003**: 100 percent of the resources, containers, partition keys, model deployments, role assignments and app settings in the conventions are present and correct according to the automated inventory check.
- **SC-004**: 0 keys, passwords or connection strings with secrets appear in app settings, repository files or workflow logs (secret scan and settings inspection); the only secrets are in Key Vault.
- **SC-005**: The api is unreachable from the internet (100 percent of external probes refused) and the mcp app refuses 100 percent of requests without the correct key.
- **SC-006**: Pull request CI completes in under 10 minutes for a typical PR and uses no Azure credentials in 100 percent of runs.
- **SC-007**: A merge to `main` changing one app is live on dev and verified by the happy path in under 20 minutes, and each happy path consumes at most 1 image generation.
- **SC-008**: A preflight failure (quota, policy, effort ceiling, soft-delete conflict) is reported within 3 minutes of starting, before any billable resource is created, with a message naming the fix.
- **SC-009**: A run's telemetry is queryable within 5 minutes; budget notifications fire at each of the 50, 80 and 100 percent thresholds.
- **SC-010**: Idle cost of the dev environment stays under USD 5 per day, and a full teardown leaves 0 billable resources and 0 soft-deleted JagaRupa AI accounts or vaults, verified by the teardown check.
- **SC-011**: After teardown, re-provisioning with the same names succeeds on the first attempt.

## Assumptions

- The resource group `RG-RnD-JagaRupa` exists (created 2026-09-30) and the Operator has Owner, or Contributor plus Role Based Access Control Administrator, on it, plus Cognitive Services Usages Reader at subscription scope for quota checks. The event tenant allows the needed Entra app registrations (UNVERIFIED; if not, the registrations are requested from the tenant admin with the same definitions).
- Single environment `dev` only; `demo` is folded into `dev` and `pilot` is a future separate resource group (`rg-jr-pilot`), out of scope.
- Conflicts across deployment docs are resolved as follows (and the docs are updated per FR-062): resource-group scope (00 wins over 01, 02, 03); api ingress internal (constitution wins over doc 03's external api); Search identity blob role scoped to `playbooks` (04 wins over 05); Search identity gets both OpenAI User and Cognitive Services User on `ai-jr-eus2-*`; post-provision waits up to 10 minutes for roles; SSE setting is 001's `RUN_STREAM_MAX_SECONDS=200`; ten resource providers are checked; `image-mini` RPM 5; FLUX endpoint taken from the account's documented endpoint output (UNVERIFIED format); index name `assets-idx`; project `proj-jr-dev`; account names `ai-jr-eus2-*` and `ai-jr-eus-*`.
- Health endpoints follow 001 (web `/api/v1/health`, api `/health`); the new mcp server uses `/healthz`. The richer smoke suite of deployment doc 07 (`/readyz`, MI probe, simulated runs) is not required here; features add their checks later.
- Images are built by the pipeline runner or by the registry's remote build, whichever the plan selects; both produce `linux/amd64` images tagged with the commit SHA.
- The happy path uses demo login only; Entra ID sign-in is verified manually once per change of registrations (it needs a real account).
- Budget alerts notify only; nothing is stopped automatically (stopping the single api replica would break in-flight runs and the demo).
- The Foundry prompt agent `jr-playbook-agent` and playbook content (feature 008), index content ingestion, eval workflow (`eval.yml`) and the full alert set are delivered by later features on top of the hooks and resources provided here.
- Spikes S1 (model deploys), S4 (cross-region Foundry IQ and trace export), S5 (SSE across the ingress cap), S7 (MCP on Container Apps) and S10 (image quota) are executed against the environment this feature creates; their outcomes change only parameters, flags or documented fallbacks, not the structure of this feature.
- A `gpt-image-2` quota increase request is filed on day 0 outside this feature; until approved, capacity stays at the default 5 per minute.
- Deployment doc 11 pilot hardening (VNet, private endpoints, Front Door and WAF, Defender, CMK, Data Zone, queue and worker, zone redundancy, backups) is out of scope.

## Out of Scope

- Entra External ID (email OTP) and Google sign-in (removed from the product, FR-029); banking / enterprise tenants, roles and per-tenant containers or knowledge bases (descope 2026-09-30).
- Pilot network hardening and everything in deployment doc 11 (noted in docs only).
- `demo` and `pilot` environments, multi-region failover, zone redundancy, backups beyond service defaults.
- Application features that consume the AI layer (generation, Guardian, library ingestion, MCP tools, playbook agent, evals and the golden-set workflow).
- Custom domains and TLS certificates beyond the default container apps domain.
- Paid Search knowledge retrieval plan and quota upgrades (Operator requests).
- Automatic shutdown on budget thresholds.
