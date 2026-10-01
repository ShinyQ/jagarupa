# Azure Deployment (feature 002)

Last updated: 2026-09-30

JagaRupa deploys with the Azure Developer CLI (`azd`) and Bicep to Azure Container Apps in the existing resource group `RG-RnD-JagaRupa` (subscription `IUR-AI-ML-9K`, one environment `dev`). The inherited MII template App Service guide, its `infra/bicep/` modules, ZIP-deploy scripts, publish profiles and `cd.yml` are removed.

Sources of truth: names and settings in `docs/deployment/00-conventions.md`, quickstart in `infra/README.md`, spec in `specs/002-infra-deploy/`, detailed docs in `docs/deployment/03` to `09`.

## What gets provisioned

| Tier (region) | Resources |
|---|---|
| App and data (`indonesiacentral`) | `log-jr-dev`, `appi-jr-dev`, `crjrdev{token}`, `cae-jr-dev`, `ca-jr-web` (external, 0.5 vCPU / 1 Gi), `ca-jr-api` (internal ingress, 1 vCPU / 2 Gi, min 1 max 1), `ca-jr-mcp` (external, `x-api-key`, max 1 replica on `dev` since 011), `stjrdev{token}`, `cosmos-jr-dev` (db `jr`), `kv-jr-dev-{token5}`, identities `id-jr-web`, `id-jr-api`, `id-jr-mcp` |
| AI (`eastus2`) | Foundry `ai-jr-eus2-{token}` + project `proj-jr-dev`, deployments `chat`, `vision-judge`, `chat-fallback`, `kb-model`, `embed`, image engines, guardrail `jr-guardrail` |
| Vision (`eastus`) | `ai-jr-eus-{token}` (optional `image-mai`) |
| Search (`swedencentral`) | `srch-jr-dev-{token}` (`assets-idx`, Foundry IQ `ks-playbooks`, `kb-umkm-playbook`) |
| Tenant | App registrations `jr-api-dev` (`api://jr-api-dev`) and `jr-web-dev` |
| Ops | `ag-jr-dev`, alert rules, `wb-jr-dev`, `budget-jr-dev`, diagnostic settings |

Bicep uses native resource types (no AVM registry modules), one location param per regional module, resource-group scope. Container Apps environment logs reach Log Analytics through an Azure Monitor diagnostic setting (no shared key). Image engine ids equal the model names (`gpt-image-2`, `gpt-image-2.5-flare`, `FLUX.2-pro`, `FLUX.1-Kontext-pro`, `gpt-image-1-mini`, `gpt-image-1.5`, `MAI-Image-2.6-Flash`).

## Commands

```bash
azd env new dev --subscription c0f8e8db-df85-4636-89a4-6f7f749a9791 --location indonesiacentral
azd env set AZURE_RESOURCE_GROUP RG-RnD-JagaRupa
azd env set JR_OWNER you@company
azd env set JR_SELLER_ALLOWLIST "you@company"
azd provision --preview && azd provision
azd deploy --all              # or azd deploy web | api | mcp
```

The `preprovision` hook (`infra/hooks/jrhooks/preprovision.py`) runs a preflight table and generates `JR_MCP_API_KEY` and `JR_AUTH_SESSION_SECRET` into Key Vault. The `postprovision` hook runs the idempotent data-plane steps (blocklists, Search index, Foundry IQ, project connections, demo seed).

## Role assignments

**Keys mode (dev-only exception, constitution XI v2.3.0, issue #30).** `JR_AUTH_MODE=keys` lets `dev` run without the Owner RBAC grant: ACR admin user (Container Apps `registries` with `acr-password`), storage shared key, local auth on `ai-jr-eus2-*`, `ai-jr-eus-*` and `srch-jr-*` (`aadOrApiKey`), and a second vault `kv-jr-{env}-{token5}-k` with access policies (api, mcp, web identities, the operator and `sp-jr-gh-dev`) because a Contributor cannot switch the RBAC vault's permission model. Bicep reads the keys with `listKeys()` / `listAdminKeys()` / `listCredentials()` straight into Container App secrets (`AZURE_AI_API_KEY`, `AZURE_VISION_API_KEY`, `AZURE_SEARCH_API_KEY`, `AZURE_STORAGE_ACCOUNT_KEY`, `acr-password`); no output carries them. The api picks credentials through one factory (`services/api/app/core/azure_auth.py`), the hooks through `jrhooks.azure.auth_headers`, the MCP server through `services/mcp/app/credentials.py` (Entra only). Cosmos DB and Key Vault stay Entra ID. Off in keys mode: the UMKM playbook (Foundry IQ `kb-umkm-playbook`, `jr-playbook-agent`, step 35), Log Analytics trace view. Switch back: `docs/deployment/05-deployment-runbook.md` Part E2b.

`JR_DEPLOY_ROLE_ASSIGNMENTS` (default `false`) gates every ARM role assignment, because the operator currently has Contributor only. Cosmos SQL role assignments are always created. With the flag off, apps run placeholder images without Key Vault references or ACR pull. To finish: an Owner either grants the operator Role Based Access Control Administrator on the RG (then `azd env set JR_DEPLOY_ROLE_ASSIGNMENTS true && azd provision`) or runs `infra/scripts/grant-rbac.sh` (reads the `JR_ROLE_ASSIGNMENT_PLAN` output). Keys are never a fallback outside the explicit dev-only `JR_AUTH_MODE=keys` above.

## Sign-in

Entra ID workforce plus demo login only. `jr-web-dev` has no client secret: federated credential `mi-id-jr-web` trusts `id-jr-web`, and the web sets `ENTRA_ASSERTION_IDENTITY_CLIENT_ID`. The web gets its api token for `api://jr-api-dev`; the api trusts `id-jr-web` plus `JR_OPERATOR_OIDS`.

## CI/CD

- `.github/workflows/ci.yml`: `frontend`, `api`, `mcp`, `infra`, `workflow-guard`, `ci-gate`. `ci-gate` is the single required check.
- `.github/workflows/deploy.yml`: OIDC as `sp-jr-gh-dev` (bootstrap once with `infra/bootstrap/create-pipeline-identity.sh`), environment `dev`, provision when `infra/` changed, deploy changed services, Playwright `e2e/dev/` happy path, the live cross-tenant suite and (011) `scripts.mcp_live_check`.

## Teardown and operations

- `infra/scripts/teardown.sh --env dev`: export, delete `azd-env-name=dev` resources, purge soft-deleted AI accounts and vault, keep the RG. Never `azd down` (it deletes the RG).
- `infra/scripts/rotate-mcp-key.sh`: dual-key rotation of the MCP workflow key `mcp-api-key`.
- `infra/scripts/mcp-tenant-key.sh create|rotate|cleanup|list <tenantId>` (011): per-tenant MCP connection keys `mcp-key-<tenantId>` (24 hour `new,old` window; values never printed except once with `create --show`).
- `infra/tools/check_conventions.py [--live]`: naming and policy checks.

Pilot network hardening (`docs/deployment/11-security-hardening-for-pilot.md`) is out of scope for feature 002.

## Feature 011 (campaign library + MCP)

- Key Vault key `mcp-tenant-context-signer` (EC P-256, sign/verify, non-exportable; `infra/modules/app/keyvault-mcp.bicep`) and secrets `mcp-key-<tenantId>` (post-provision step 34, default tenant `t-umkm-busari` from `JR_MCP_KEY_TENANTS`).
- Role matrix: `id-jr-mcp` data roles M1 to M5 removed (clean up existing ones with `infra/scripts/grant-rbac.sh --prune-mcp`); added A13 (api Crypto User on the key), M8 (mcp Crypto User on the key), M9 (mcp Secrets User per `mcp-key-<tenantId>`, granted once `JR_MCP_TENANT_KEYS_READY=true`, i.e. on the provision after step 34), D9 (deployers Crypto User on the key, `dev` only). All still gated by `JR_DEPLOY_ROLE_ASSIGNMENTS`.
- App settings: mcp `MCP_TENANT_KEY_SECRETS`, `MCP_SIGNER_KEY_ID`, `INTERNAL_API_URL`, `API_AUDIENCE`, `AZURE_KEY_VAULT_ENDPOINT` (Search, Storage and Cosmos settings removed); api `API_TOOL_CALLER_OIDS` (object id of `id-jr-mcp`), `MCP_SIGNER_KEY_ID`, `AZURE_KEY_VAULT_ENDPOINT`.
- Post-provision: `33-campaign-index` (additive index fields), `34-mcp-tenant-keys`, `35-foundry-jr-mcp` (owns connection `jr-mcp` with the tenant key; attaches `jagarupa_campaigns` to `jr-playbook-agent` with approval `always` when 008 created it). Alerts A17 (tool list drift) and A18 (fallback burst).
## Feature 016 (eval and observability)

- Alerts as data: `infra/monitoring/alert-rules.yaml` (A2, A9, A10, A14, A16 per engine, A17 to A23) loaded by `infra/modules/ops/alerts.bicep` with `loadYamlContent`, deployed as `Microsoft.Insights/scheduledQueryRules@2023-12-01` on `appi-jr-dev` routed to `ag-jr-dev`; params `enabledEngineIds` and `budgetAmount` from `main.bicep`. The 002 starter rules, the 011 MCP rules and the budget are unchanged. Workbook queries exclude eval traffic.
- Role assignments: A14 `id-jr-api` Log Analytics Reader on `log-jr-dev` (ARM, gated by `JR_DEPLOY_ROLE_ASSIGNMENTS`, module `infra/modules/rbac/loganalytics.bicep`, listed in `JR_ROLE_ASSIGNMENT_PLAN` so `grant-rbac.sh` creates it; role id added to the pipeline identity ABAC list); G5 `sp-jr-gh-dev` Cosmos DB Built-in Data Reader on `/dbs/jr` (Cosmos SQL, always created; `grant-rbac.sh` ensures it too).
- App settings: api `EVAL_*`, `LOG_ANALYTICS_WORKSPACE_ID` (workspace customer id), `PLATFORM_OPS_ALLOWLIST`, `ENABLE_SENSITIVE_DATA=false`; web `PLATFORM_OPS_ALLOWLIST`; `CODE_VERSION` is a build arg (`azure.yaml`, from `JR_IMAGE_TAG`). azd value `JR_PLATFORM_OPS_ALLOWLIST`.
- Storage lifecycle: `assets/platform/eval/runs/` deleted after 365 days (FR-031).
- CD: `deploy.yml` step "Eval gate" runs `scripts.eval_gate_wait --code-version <sha>` after an api deploy; skipped with a notice until `vars.JR_EVAL_GATE_ENABLED=true`.
