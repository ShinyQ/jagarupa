# Implementation Plan: Infrastructure and Delivery (dev)

**Branch**: `002-infra-deploy` | **Date**: 2026-09-30 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/002-infra-deploy/spec.md`

## Summary

Provision and deliver JagaRupa's single `dev` environment into the existing `RG-RnD-JagaRupa` with azd and resource-group-scope Bicep (AVM where available), one location parameter per regional module: app and data in Indonesia Central, Foundry, models, guardrail and Content Safety in East US 2, Vision (and optional `image-mai`) in East US, AI Search Basic in Sweden Central. Keyless role assignments cross-region; app settings computed from outputs (effort values, image engine maps). Workforce app registrations (`jr-api-dev` audience and `jr-web-dev` sign-in with a managed-identity federated credential) are declared with the Microsoft Graph Bicep extension; `jr-web-dev` is the Entra ID sign-in for every user (External ID and Google sign-in are removed). Pre-provision validates quota, policy, effort ceilings, soft-delete conflicts and permissions; post-provision syncs blocklists, creates Search and the single UMKM playbook Foundry IQ objects (`ks-playbooks`, `kb-umkm-playbook`) and project connections, runs an extension point for later features (008 adds `jr-playbook-agent` there), and seeds 001's demo tenant `t-umkm-busari` and the sign-in allowlist. Dockerfiles for web, api and a minimal key-protected mcp server. CI (no Azure) gains infra, mcp and gate jobs; CD (`deploy.yml`) signs in as `sp-jr-gh-dev` via OIDC, provisions when infra changes, deploys changed apps and runs a quota-safe Playwright happy path against dev. Observability plumbing, action group, starter alerts, workbook placeholder and budget; scripted teardown that keeps the RG. The App Service template infra and `cd.yml` are removed. Decisions: [research.md](research.md).

## Technical Context

**Language/Version**: Bicep (latest CLI, pinned in CI) with the Microsoft Graph extension; Python 3.12 (uv) for hooks, tools and the mcp server; POSIX sh wrappers; TypeScript (Next.js 16) for web instrumentation and Playwright; GitHub Actions YAML.

**Primary Dependencies**: azd >= 1.22.1, az CLI >= 2.60, AVM modules (versions in research R1), Microsoft Graph Bicep extension v1.0, `azure-identity`, `azure-mgmt-cognitiveservices`, `azure-search-documents` or REST via `httpx`, `azure-cosmos` (seeding reuses 001 script), `mcp` 2.2 SDK (mcp server), `azure-monitor-opentelemetry` (api, mcp), `@azure/monitor-opentelemetry` (web, new), `@playwright/test` (existing), `dorny/paths-filter`, `Azure/setup-azd`, `azure/login@v2`, shellcheck, hadolint, actionlint.

**Storage**: Cosmos DB serverless `cosmos-jr-dev` db `jr` (9 containers, data-model section 3), Storage `stjrdev{token}` (7 containers), Key Vault (2 secrets), Search `assets-idx` + `ks-playbooks` + `kb-umkm-playbook`.

**Testing**: CI: Bicep build and lint, convention check against [contracts/resource-inventory.yaml](contracts/resource-inventory.yaml), pytest for hook pure functions and the mcp middleware, shellcheck, hadolint, actionlint, workflow guard. Live (main/manual only): `check_conventions.py --live`, Playwright happy path project `dev` (at most 1 image run), post-provision step summary. 001's contract and cross-tenant tests keep running unchanged; 001's `@pytest.mark.live` tenancy suite runs in CD after deploy.

**Target Platform**: Azure (Container Apps Consumption, Cognitive Services, Search, Cosmos, Storage, Key Vault, Monitor) across `indonesiacentral`, `eastus2`, `eastus`, `swedencentral`; GitHub-hosted Ubuntu runners.

**Project Type**: Infrastructure as code plus delivery pipelines for an existing web app (Next.js at repo root, FastAPI in `services/api`, new `services/mcp`).

**Performance Goals**: clean provision plus deploy under 90 minutes; no-op re-provision under 15 minutes; preflight verdict under 3 minutes; PR CI under 10 minutes; merge-to-verified-dev under 20 minutes.

**Constraints**: RG is pre-existing and never created or deleted; keyless everywhere except `mcp-api-key` and 001's `auth-session-secret`; api internal ingress, exactly 1 replica; image quota about 5 RPM (1 image run per pipeline); no Azure access in PR CI; `linux/amd64` images; no em dashes; pilot hardening (doc 11) excluded.

**Scale/Scope**: 1 environment, 3 container apps, 4 regions, ~20 ARM resources, ~45 role assignments, 5 text + up to 7 image deployments, 2 app registrations, 1 pipeline identity, 2 workflows.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| # | Principle | How this plan complies | Status |
|---|---|---|---|
| I | BFF Boundary and Thin Proxies | `ca-jr-api` ingress internal only, reached by web at `ca-jr-api.internal.<domain>`; only web and the key-protected mcp are public; SSE path unchanged (001), 200 s close under the fixed 240 s cap; no credentials in the web image (runtime settings, Key Vault references). | Pass |
| II | Tenancy From the Token | Infra never passes tenant ids; api trusts only callers in `API_TRUSTED_CALLER_OIDS` with audience `api://jr-api-dev` (001 R1); Cosmos keys start at `/tenantId` (events `/runId`); seed only for the fixed demo tenant `t-umkm-busari`; CD runs 001's live cross-tenant suite against dev. | Pass |
| III | Rules as Data, Code Before Models | Engine catalog, blocklist terms, search and knowledge definitions and alert thresholds are versioned data files; no tier anywhere in infra; one engine allowlist setting (`IMAGE_MODELS_ALLOWED_UMKM`). | Pass |
| IV | Real Product Fidelity | Not touched (no generation); storage containers `originals`, `cutouts` provisioned for it. | N/A |
| V | Brand Guardian Order | Deploys `chat` (Luna `xhigh`) and `vision-judge` (Sol `high`) and the borderline margin setting (`JUDGE_BORDERLINE_MARGIN=8`; escalation is fixed borderline-only policy); Content Safety endpoint and FLUX note enforced by later features. | Pass |
| VI | Exact Text Is Typeset | Not touched. | N/A |
| VII | Anti AI-Slop by Construction | No UI. | N/A |
| VIII | Channel Packs | Not touched. | N/A |
| IX | Model and Cost Ceilings | Only GPT-6 Luna/Sol plus the `kb-model` exception (UMKM playbook KB only); `@allowed` effort params and preflight refuse Sol above `high`, `max` and `gpt-6-astra`; CI convention check forbids `gpt-6-astra`; default engine `gpt-image-2`, preview engines off; per-engine RPM outputs; e2e capped at 1 image run; budget and alerts. | Pass |
| X | Observability and Auditability | OTel exporters in all three apps to `appi-jr-dev`, diagnostic settings to `log-jr-dev`, Foundry project tracing, alerts, workbook; pipeline summary records image tags per deploy. | Pass |
| XI | Security and Privacy (UU PDP) | Managed identities and RBAC for all data planes, local auth disabled on Cosmos, Storage shared key, AI accounts and Search; secrets only in Key Vault (`mcp-api-key`, and `auth-session-secret` per 001's justified deviation); OIDC federated pipeline identity, RG-scoped, no stored secret; workforce sign-in uses a federated credential (no client secret); guardrail `jr-guardrail` plus blocklists on every deployment; data at rest in Indonesia Central; demo login flag kept. | Pass (001 deviation inherited, see Complexity Tracking) |
| XII | Bahasa First, i18n | No new UI copy; happy path asserts Bahasa default. | Pass |
| XIII | Frozen Contracts, Minimal Tests, Real Azure | 001 contract jobs untouched; new infra contracts in `contracts/`; PR CI has no Azure; e2e only on main and dispatch against real dev, at most 1 image run; no mock mode or emulator. | Pass |
| XIV | No Em Dashes | 001's em-dash check covers `infra/`, workflows and docs; hook output strings checked too. | Pass |

Post-design re-check (after Phase 1): unchanged, all Pass. Platform constraints (ACA, azd, RG-scope Bicep AVM, 4-region placement, `jr` names) are followed exactly; App Service infra removed as required.

## Project Structure

### Documentation (this feature)

```text
specs/002-infra-deploy/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── README.md
│   ├── environment.schema.json
│   ├── resource-inventory.yaml
│   ├── image-engines.json
│   ├── role-matrix.md
│   ├── app-settings.md
│   ├── postprovision-step.schema.json
│   └── workflows.md
├── checklists/
└── tasks.md
```

### Source Code (repository root)

```text
azure.yaml                                  # azd project: services web, api, mcp; hooks
Dockerfile.web  .dockerignore               # web image (repo root context)
instrumentation.ts                          # web OTel exporter (server only)

infra/
├── main.bicep                              # targetScope resourceGroup
├── main.parameters.json                    # azd env value mapping
├── bicepconfig.json                        # linter rules, microsoftGraphV1 extension
├── modules/
│   ├── app/{monitoring,identities,registry,keyvault,storage,cosmos,containerapps-env,containerapp}.bicep
│   ├── ai/{foundry,models,guardrail,vision}.bicep
│   ├── search/search.bicep
│   ├── rbac/{foundry,vision,search,cosmos,storage,keyvault,registry}.bicep
│   ├── entra/apps.bicep                    # Graph extension: jr-api-dev, jr-web-dev
│   └── ops/{action-group,alerts,workbook,budget,diagnostics}.bicep
├── data/
│   ├── blocklists/{jr-id-terms,jr-brand-banned}.txt
│   ├── search/{assets-idx,ks-playbooks,kb-umkm-playbook}.json
│   └── foundry/connections.json
├── monitoring/wb-jr.workbook.json
├── hooks/
│   ├── preprovision.sh  postprovision.sh
│   ├── pyproject.toml  uv.lock
│   ├── jrhooks/{preprovision,postprovision,context,azure,quota,blocklists,engines}.py
│   ├── jrhooks/steps/{00_wait_rbac,10_blocklists,20_search_index,30_knowledge,40_connections,90_seed,99_summary}.py
│   ├── postprovision.d/                    # extension point for later features (008 adds jr-playbook-agent)
│   └── tests/
├── bootstrap/create-pipeline-identity.sh
├── scripts/{teardown.sh,rotate-mcp-key.sh,export_cosmos.py}
├── tools/check_conventions.py
└── README.md

services/api/Dockerfile  services/api/.dockerignore
services/mcp/                               # new minimal server
├── pyproject.toml  uv.lock  Dockerfile  .dockerignore
├── app/{main,auth,telemetry,settings}.py
└── tests/

e2e/dev/happy-path.spec.ts  e2e/fixtures/quota-guard.ts   # + `dev` project in playwright.config.ts

.github/workflows/ci.yml                    # + mcp, infra, workflow-guard, ci-gate jobs
.github/workflows/deploy.yml                # new CD (replaces cd.yml)
.github/dependabot.yml                      # actions updates
docs/deployment/{00,03,04,05,06,08,09}-*.md # aligned with what is built
```

Removed: `infra/bicep/**`, `infra/scripts/deploy.sh`, `infra/scripts/deploy-frontend.sh`, `infra/scripts/deploy-backend.sh`, `.github/workflows/cd.yml`, App Service sections of `.agent/docs/azure-deployment.md`, `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`.

**Structure Decision**: azd at the repo root with services pointing at the existing app locations (web at `.`, api at `services/api`) and the new `services/mcp`. All IaC, hooks, data-plane definitions and ops scripts live under `infra/`, grouped by region and concern so each module takes one location parameter. Hooks are a small uv Python package so the same code runs locally and in CD and its pure functions are unit tested in CI without Azure.

## Cross-feature coordination

- 001 T088 owns the `frontend` and `api` CI jobs; this feature only adds jobs and the gate (order: 001 T088 first, else 002 creates `ci.yml` with the same job names).
- 001's `lib/auth/entra.ts` must support a managed-identity client assertion (`ENTRA_ASSERTION_IDENTITY_CLIENT_ID`) instead of `ENTRA_CLIENT_SECRET`; tasks here verify and, if missing, add this small change.
- 001's `seed_demo_tenants.py` (demo tenant `t-umkm-busari` only) is reused by `90_seed`; 002 adds nothing to it except calling it.
- 008 owns the prompt agent `jr-playbook-agent` (on `chat`, `kb-model` fallback) and the playbook documents in `playbooks`, added as a `postprovision.d` step on top of `kb-umkm-playbook` and `jr-kb-playbook-mcp` created here.
- Descope 2026-09-30: no External ID or Google sign-in (removed, no follow-up), no enterprise tenant, containers or knowledge bases. Totals: 64 FRs active (0 removed), 80 tasks active (0 removed).

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| XI: `auth-session-secret` in Key Vault (inherited from 001) | Signed stateless session cookies need a symmetric key | Justified in 001 plan; per-request Key Vault signing or server sessions add latency and a store |
| XI: MCP key copied into the Foundry project connection `jr-mcp` | Foundry Agent Service needs a credential to call the external mcp app (hackathon exception in the constitution) | Entra or APIM auth for MCP is pilot hardening (doc 11), out of scope |
| Two identity paths for Entra apps (`JR_MANAGE_ENTRA_APPS` true locally, false in CD) | Keeps the pipeline identity free of directory write permission | Granting `Application.ReadWrite.OwnedBy` to CI widens blast radius beyond the RG |
