# infra: JagaRupa on Azure (feature 002)

Azure Developer CLI (`azd`) plus Bicep for the single environment `dev` in the existing resource group `RG-RnD-JagaRupa` (subscription `IUR-AI-ML-9K`, `c0f8e8db-df85-4636-89a4-6f7f749a9791`, tenant `4d237fc5-b1dd-42ef-a9e2-64887cb44b21`). Names, regions and settings: [docs/deployment/00-conventions.md](../docs/deployment/00-conventions.md). Spec: [specs/002-infra-deploy](../specs/002-infra-deploy/). Real Azure only: there is no mock mode.

## Layout

| Path | What |
|---|---|
| `../azure.yaml` | azd project `jr`: services `web` (`Dockerfile.web`), `api` (`services/api/Dockerfile`), `mcp` (`services/mcp/Dockerfile`), all `host: containerapp`; `preprovision` and `postprovision` hooks |
| `main.bicep`, `main.parameters.json` | Resource-group scope (`targetScope = 'resourceGroup'`) into the pre-existing RG; parameters map azd env values (`JR_*`, `AZURE_*`) with defaults |
| `modules/app/` | Log Analytics + App Insights, identities `id-jr-{web,api,mcp}`, ACR, Key Vault (plus the 011 signer key `mcp-tenant-context-signer` in `keyvault-mcp.bicep`), Container Apps environment, Storage, Cosmos (db `jr`), Container Apps (`containerapp.bicep`) |
| `modules/ai/` | Foundry account `ai-jr-eus2-*` + project `proj-jr-dev`, Vision `ai-jr-eus-*`, model deployments, guardrail `jr-guardrail` |
| `modules/search/` | AI Search `srch-jr-dev-*` (swedencentral) |
| `modules/entra/` | App registrations `jr-api-dev` and `jr-web-dev` (Microsoft Graph Bicep), federated credential `mi-id-jr-web` |
| `modules/rbac/` | ARM role assignments (only when `JR_DEPLOY_ROLE_ASSIGNMENTS=true`) |
| `modules/ops/` | Action group `ag-jr-dev`, alerts, workbook `wb-jr-dev`, budget `budget-jr-dev`, diagnostic settings |
| `contracts/` | Copies of the frozen 002 contracts read by Bicep and the hooks (`image-engines.json`, `environment.schema.json`, `resource-inventory.yaml`, `postprovision-step.schema.json`) |
| `hooks/` | `jrhooks` Python package (uv project): preflight (`preprovision.py`), data-plane steps (`postprovision.py`, `steps/`), tests; `postprovision.d/` for later features' extension steps |
| `data/` | Blocklists, Search index and Foundry IQ definitions, Foundry objects used by the post-provision steps |
| `monitoring/` | `wb-jr.workbook.json` (013: doc 08 section 5 rows, parameters TimeRange, Tenant, Engine; resource ids substituted by `modules/ops/workbook.bicep`; linted by `services/api/tests/contract/test_workbook.py`), `alert-rules.yaml` (016 alert rules as data, loaded by `modules/ops/alerts.bicep`) |
| `bootstrap/create-pipeline-identity.sh` | One-time CD identity `sp-jr-gh-dev` and GitHub environment `dev` |
| `scripts/` | `grant-rbac.sh` (011: `--prune-mcp`; 016: also Cosmos Data Reader G5 for `sp-jr-gh-dev`), `teardown.sh` + `export_cosmos.py`, `rotate-mcp-key.sh` (workflow key), `mcp-tenant-key.sh` (011 per-tenant connection keys) |
| `tools/check_conventions.py` | Naming and policy checks (CI and `--live` against Azure) |

Implementation notes: Bicep uses native resource types (no Azure Verified Modules registry references), each regional module takes one explicit location parameter (`locationApp` indonesiacentral, `locationAi` eastus2, `locationVision` eastus, `locationSearch` swedencentral), and the Container Apps environment sends logs to Log Analytics through an Azure Monitor diagnostic setting (no workspace shared key, no `listKeys`). `ca-jr-api` has internal ingress and exactly one replica; `ca-jr-web` and `ca-jr-mcp` are external (`ca-jr-mcp` requires the `x-api-key` header).

## Prerequisites

- `az` >= 2.60, `azd` >= 1.22.1, Bicep CLI, `uv`, `bun` 1.3.9, Node 22, `gh`, and Docker (or `azd env set JR_REMOTE_BUILD true` to build in ACR).
- At least Contributor on `RG-RnD-JagaRupa` and permission to create app registrations (or reuse existing ones with `JR_MANAGE_ENTRA_APPS=false`). Role assignments need more, see [Role assignments](#role-assignments).
- Sign in: `az login --tenant 4d237fc5-b1dd-42ef-a9e2-64887cb44b21` and `azd auth login`.
- Model quota in eastus2 (checked 2026-09-30, free units): `gpt-6-luna` 5780K TPM, `gpt-6-sol` 6350K, `gpt-5.6-luna` 3750K, `text-embedding-3-large` ample, `gpt-image-2` 8, `gpt-image-2.5-flare` 10, `FLUX.2-pro` 4. `MAI-Image-2.6-Flash` stays off. All providers were registered and no allowed-locations policy applies.

## Provision

```bash
azd env new dev --subscription c0f8e8db-df85-4636-89a4-6f7f749a9791 --location indonesiacentral
azd env set AZURE_RESOURCE_GROUP RG-RnD-JagaRupa
azd env set JR_OWNER you@company                       # owner tag, budget and alert email (required)
azd env set JR_SELLER_ALLOWLIST "you@company,@company" # emails and @domain entries that get a UMKM tenant
azd env set JR_PLATFORM_OPS_ALLOWLIST "u-..."          # optional (013, 016): MII operator user ids for /ops
azd env set JR_OPERATOR_OIDS "$(az ad signed-in-user show --query id -o tsv)"  # extra trusted api callers (dev)
azd provision --preview
azd provision
```

Optional values (defaults in `main.parameters.json`): `JR_DEPLOY_ROLE_ASSIGNMENTS` (`false`), `JR_MANAGE_ENTRA_APPS` (`true`; when `false` set `JR_API_APP_ID` and `JR_WEB_APP_CLIENT_ID`), `JR_BUDGET_AMOUNT` (`150` USD), `JR_DEMO_LOGIN_ENABLED` (`true`), `JR_IMAGE_MODEL_DEFAULT` (`gpt-image-2`), `JR_IMAGE_GPT2_CAPACITY` (`5`), `JR_DEPLOY_IMAGE_{FLARE,FLUX}` (`true`), `JR_DEPLOY_IMAGE_{KONTEXT,MINI,GPT15,MAI}` (`false`), `JR_CHAT_CAPACITY`, `JR_JUDGE_CAPACITY`, `JR_FALLBACK_CAPACITY`, `JR_KB_CAPACITY`, `JR_EMBED_CAPACITY`, `CHAT_REASONING_EFFORT` (`xhigh`), `JUDGE_REASONING_EFFORT` / `FALLBACK_REASONING_EFFORT` (`high`), `JR_ALERT_TEAMS_WEBHOOK`, `JR_PLATFORM_OPS_ALLOWLIST` (013 and 016 operator area, JagaRupa user ids, empty). Image engine ids equal the model names (`gpt-image-2`, `gpt-image-2.5-flare`, `FLUX.2-pro`, `FLUX.1-Kontext-pro`, `gpt-image-1-mini`, `gpt-image-1.5`, `MAI-Image-2.6-Flash`), see `contracts/image-engines.json`.

`preprovision` prints a pass/warn/fail table (subscription and RG, env schema, providers, location policy, soft-deleted names, quota, effort and engine rules, Entra permission, role-assignment permission) and fails before any change. It records `AZURE_PRINCIPAL_ID` and generates `JR_MCP_API_KEY` and `JR_AUTH_SESSION_SECRET` once (read back from Key Vault afterwards, never printed). `postprovision` runs the idempotent data-plane steps (Cosmos SQL role assignments are in Bicep; blocklists and the guardrail blocklist reference (`JR_GUARDRAIL_BLOCKLISTS_READY` is set after the first run because ARM preflight rejects references to blocklists that do not exist yet), Search index, Foundry IQ `ks-playbooks` / `kb-umkm-playbook`, project connection `jr-kb-playbook-mcp`, demo seed), then the `postprovision.d/` extension steps (011: `33-campaign-index`, `34-mcp-tenant-keys` which sets `JR_MCP_TENANT_KEYS_READY` so the next provision grants row M9, `35-foundry-jr-mcp` which owns the `jr-mcp` connection and its tenant key; 013: `70-ops-workbook-url` which writes `OPS_WORKBOOK_URL` for the operator view) and prints a step summary.

## Role assignments

**Keys mode (dev-only exception, constitution XI v2.2.0, issue #30).** `JR_AUTH_MODE=keys` lets `dev` run without the Owner RBAC grant: ACR admin user (Container Apps `registries` with `acr-password`), storage shared key, local auth on `ai-jr-eus2-*`, `ai-jr-eus-*` and `srch-jr-*` (`aadOrApiKey`), and a second vault `kv-jr-{env}-{token5}-k` with access policies (api, mcp, web identities, the operator and `sp-jr-gh-dev`) because a Contributor cannot switch the RBAC vault's permission model. Bicep reads the keys with the ARM list functions (keys, admin keys, registry credentials) straight into Container App secrets (`AZURE_AI_API_KEY`, `AZURE_VISION_API_KEY`, `AZURE_SEARCH_API_KEY`, `AZURE_STORAGE_ACCOUNT_KEY`, `acr-password`); no output carries them. The api picks credentials through one factory (`services/api/app/core/azure_auth.py`), the hooks through `jrhooks.azure.auth_headers`, the MCP server through `services/mcp/app/credentials.py` (Entra only). Cosmos DB and Key Vault stay Entra ID. Off in keys mode: the UMKM playbook (Foundry IQ `kb-umkm-playbook`, `jr-playbook-agent`, step 35), Log Analytics trace view. Switch back: `docs/deployment/05-deployment-runbook.md` Part E2b.

`JR_DEPLOY_ROLE_ASSIGNMENTS` (default `false`) gates every ARM role assignment of the role matrix (rows A, M, W, S, P and D in [specs/002-infra-deploy/contracts/role-matrix.md](../specs/002-infra-deploy/contracts/role-matrix.md)), because the current operator has Contributor only (no `Microsoft.Authorization/*/write`). Cosmos SQL data-plane role assignments are always created (Contributor can). With the flag off the apps run placeholder images without a registry entry (Container Apps exchanges the identity token for the registry at every revision) or Key Vault references, so `azd deploy` waits for one of:

1. An Owner grants the operator **Role Based Access Control Administrator** (or User Access Administrator) on `RG-RnD-JagaRupa`, then: `azd env set JR_DEPLOY_ROLE_ASSIGNMENTS true && azd provision`.
2. An Owner runs `infra/scripts/grant-rbac.sh` (add `--dry-run` to list the commands first): it reads the `JR_ROLE_ASSIGNMENT_PLAN` azd output and runs an idempotent `az role assignment create` for each entry (all scopes inside the RG). Then the operator runs `azd env set JR_RBAC_READY true && azd provision` so the apps get the ACR registry and Key Vault references without Bicep re-creating the assignments.

Keys are never used as a fallback (constitution XI).

## Deploy

```bash
azd deploy --all            # or: azd deploy web | api | mcp
azd env get-values | grep -E 'SERVICE_(WEB|MCP)_URI'
```

Open `SERVICE_WEB_URI` and choose demo login (tenant `t-umkm-busari`) or sign in with Microsoft. The api has no public URL.

## Sign-in

Microsoft Entra ID (workforce) plus demo login only; no External ID and no Google. The web app registration `jr-web-dev` has no client secret: its federated credential `mi-id-jr-web` trusts the managed identity `id-jr-web`, and the web container sets `ENTRA_ASSERTION_IDENTITY_CLIENT_ID` to that identity's client id. The api audience is `api://jr-api-dev` (`jr-api-dev`). `ENTRA_CLIENT_SECRET` is only for a developer's localhost registration.

## CD pipeline identity

```bash
infra/bootstrap/create-pipeline-identity.sh --repo ShinyQ/jagarupa --env dev [--dry-run] [--with-usages-reader]
```

Creates (or reuses) `sp-jr-gh-dev` with federated credential `gh-env-dev` (`repo:ShinyQ/jagarupa:environment:dev`), RG-scoped Contributor, Role Based Access Control Administrator (ABAC-limited to the role-matrix role ids and service principals) and AcrPush, and the GitHub environment `dev` with non-secret variables. The subscription-scope Cognitive Services Usages Reader is skipped unless `--with-usages-reader` (no changes outside the RG by default); without it the CD quota preflight only warns. If the caller cannot write role assignments the script prints the commands for an Owner. `.github/workflows/deploy.yml` then deploys on push to `main` (and `workflow_dispatch`); `ci-gate` in `ci.yml` is the single required check. See [06](../docs/deployment/06-cicd-github-actions.md).

## Operations

- Rotate the MCP workflow key: `infra/scripts/rotate-mcp-key.sh` (dual-key window: `new,old`, restart revisions, then `new` only).
- Tenant connection keys (011): `infra/scripts/mcp-tenant-key.sh create|rotate|cleanup|list <tenantId>` (Key Vault `mcp-key-<tenantId>`, 24 hour `new,old` window, rotating `t-umkm-busari` also refreshes the Foundry connection `jr-mcp`; values are never printed except once with `create --show`).
- Conventions: `uv run --project infra/hooks python infra/tools/check_conventions.py [--live]`.
- Hook tests: `uv run --project infra/hooks pytest -q infra/hooks/tests`.

## Teardown

```bash
infra/scripts/teardown.sh --env dev          # asks for confirmation unless --yes
```

Exports Cosmos (`export_cosmos.py`) and blobs, deletes only resources tagged `azd-env-name=dev` in dependency order, purges soft-deleted AI accounts and the vault, force-deletes the workspace, then verifies. It keeps `RG-RnD-JagaRupa`, its tags and role assignments, the app registrations and `sp-jr-gh-dev` (identities only with `--include-identities`). Rebuild with `azd provision && azd deploy --all`.

## Out of scope

Pilot network hardening in [docs/deployment/11-security-hardening-for-pilot.md](../docs/deployment/11-security-hardening-for-pilot.md) (VNet, private endpoints, APIM) is not part of feature 002.
