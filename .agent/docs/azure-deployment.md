# Azure Deployment (feature 002)

Last updated: 2026-09-30

JagaRupa deploys with the Azure Developer CLI (`azd`) and Bicep to Azure Container Apps in the existing resource group `RG-RnD-JagaRupa` (subscription `IUR-AI-ML-9K`, one environment `dev`). The inherited MII template App Service guide, its `infra/bicep/` modules, ZIP-deploy scripts, publish profiles and `cd.yml` are removed.

Sources of truth: names and settings in `docs/deployment/00-conventions.md`, quickstart in `infra/README.md`, spec in `specs/002-infra-deploy/`, detailed docs in `docs/deployment/03` to `09`.

## What gets provisioned

| Tier (region) | Resources |
|---|---|
| App and data (`indonesiacentral`) | `log-jr-dev`, `appi-jr-dev`, `crjrdev{token}`, `cae-jr-dev`, `ca-jr-web` (external, 0.5 vCPU / 1 Gi), `ca-jr-api` (internal ingress, 1 vCPU / 2 Gi, min 1 max 1), `ca-jr-mcp` (external, `x-api-key`), `stjrdev{token}`, `cosmos-jr-dev` (db `jr`), `kv-jr-dev-{token5}`, identities `id-jr-web`, `id-jr-api`, `id-jr-mcp` |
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

`JR_DEPLOY_ROLE_ASSIGNMENTS` (default `false`) gates every ARM role assignment, because the operator currently has Contributor only. Cosmos SQL role assignments are always created. With the flag off, apps run placeholder images without Key Vault references or ACR pull. To finish: an Owner either grants the operator Role Based Access Control Administrator on the RG (then `azd env set JR_DEPLOY_ROLE_ASSIGNMENTS true && azd provision`) or runs `infra/scripts/grant-rbac.sh` (reads the `JR_ROLE_ASSIGNMENT_PLAN` output). Keys are never a fallback.

## Sign-in

Entra ID workforce plus demo login only. `jr-web-dev` has no client secret: federated credential `mi-id-jr-web` trusts `id-jr-web`, and the web sets `ENTRA_ASSERTION_IDENTITY_CLIENT_ID`. The web gets its api token for `api://jr-api-dev`; the api trusts `id-jr-web` plus `JR_OPERATOR_OIDS`.

## CI/CD

- `.github/workflows/ci.yml`: `frontend`, `api`, `mcp`, `infra`, `workflow-guard`, `ci-gate`. `ci-gate` is the single required check.
- `.github/workflows/deploy.yml`: OIDC as `sp-jr-gh-dev` (bootstrap once with `infra/bootstrap/create-pipeline-identity.sh`), environment `dev`, provision when `infra/` changed, deploy changed services, Playwright `e2e/dev/` happy path and the live cross-tenant suite.

## Teardown and operations

- `infra/scripts/teardown.sh --env dev`: export, delete `azd-env-name=dev` resources, purge soft-deleted AI accounts and vault, keep the RG. Never `azd down` (it deletes the RG).
- `infra/scripts/rotate-mcp-key.sh`: dual-key MCP key rotation.
- `infra/tools/check_conventions.py [--live]`: naming and policy checks.

Pilot network hardening (`docs/deployment/11-security-hardening-for-pilot.md`) is out of scope for feature 002.
