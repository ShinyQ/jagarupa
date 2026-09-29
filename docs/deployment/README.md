# Deployment documentation

Deployment guide for JagaRupa (resource prefix `jr`). Documentation only: no infrastructure has been provisioned yet. Region placement was approved by the user on 2026-09-29 ([21-region-placement](../research/technical/21-region-placement.md)); model selection (GPT-6 family, user-selectable image engine) was decided the same day ([22-model-selection](../research/technical/22-model-selection.md)).

## Topology at a glance

Diagram: [overall-flow section 7](../architecture/overall-flow.md#7-azure-topology-and-data-flow).

| Region | Tier | Hosts |
|---|---|---|
| `indonesiacentral` | 1 | Container Apps (`ca-jr-web`, `ca-jr-api`, `ca-jr-mcp`), ACR, Storage, Cosmos DB, Key Vault, Log Analytics, App Insights |
| `eastus2` | 2 | Foundry resource + project, GPT-6 (`gpt-6-luna` for `chat`, `gpt-6-sol` for `vision-judge` and `chat-fallback`; effort Luna `xhigh`, Sol `high` ceiling), `gpt-5.6-luna` (`kb-model` for Foundry IQ), `text-embedding-3-large`, image engines (`gpt-image-2` default, optional `gpt-image-2.5-flare` / `-sunburst`, `FLUX.2-pro`, `FLUX.1-Kontext-pro`, `gpt-image-1-mini`, `gpt-image-1.5`), Content Safety guardrails, evaluations |
| `eastus` | 2 | Vision multimodal embeddings, Read OCR, optional `MAI-Image-2.6-Flash` image engine (`image-mai`, **PREVIEW**) |
| `swedencentral` | 3 | AI Search (semantic ranker, Foundry IQ knowledge base) |

## Reading order

| # | Doc | Use it when |
|---|---|---|
| 00 | [00-conventions.md](00-conventions.md) | Source of truth for names, regions, SKUs, deployments, connections. Read first |
| 01 | [01-overview.md](01-overview.md) | Understanding the topology, data flows, environments and doc map |
| 02 | [02-prerequisites-and-subscription.md](02-prerequisites-and-subscription.md) | Preparing tools, permissions, providers, quotas and the pre-flight checklist |
| 03 | [03-infrastructure-as-code.md](03-infrastructure-as-code.md) | Building or changing `azure.yaml`, Bicep modules (AVM) and hooks |
| 04 | [04-identity-rbac-config-secrets.md](04-identity-rbac-config-secrets.md) | Managed identities, cross-region RBAC matrix, env var catalog, Key Vault |
| 05 | [05-deployment-runbook.md](05-deployment-runbook.md) | First deployment from zero, redeploys, config changes, demo-day checklist |
| 06 | [06-cicd-github-actions.md](06-cicd-github-actions.md) | OIDC setup, CI, deploy and eval workflows, branch strategy for parallel Copilot PRs |
| 07 | [07-verification-and-smoke-tests.md](07-verification-and-smoke-tests.md) | Post-deploy checks (C-01 to C-27) and "demo ready" acceptance criteria |
| 08 | [08-observability-and-operations.md](08-observability-and-operations.md) | Telemetry, KQL, alerts, workbook, operational runbooks |
| 09 | [09-cost-and-teardown.md](09-cost-and-teardown.md) | Cost model, budgets, cost controls, `azd down --purge` teardown |
| 10 | [10-troubleshooting.md](10-troubleshooting.md) | Symptom to cause to fix |
| 11 | [11-security-hardening-for-pilot.md](11-security-hardening-for-pilot.md) | What changes from hackathon to pilot (private networking, Data Zone, Entra, UU PDP) |

## Quick path (first deployment)

1. Complete the pre-flight checklist in [02](02-prerequisites-and-subscription.md) (providers, quota, region access, GPT-6 quota tier, access requests for optional `gpt-image-1.5` / `gpt-image-1-mini` engines).
2. Follow [05](05-deployment-runbook.md) steps in order (`azd provision`, postprovision data-plane setup, `azd deploy`, seed tenants).
3. Run [07](07-verification-and-smoke-tests.md) and do not demo until every "demo ready" criterion passes.

## Open items carried from the deployment docs

| Item | Where | Status |
|---|---|---|
| Foundry IQ knowledge base across regions (Search in Sweden Central, models in East US 2) | 01, 05, 07; spike S4 | UNVERIFIED, fallback: small AIServices account in Sweden Central |
| Foundry project tracing to App Insights in Indonesia Central | 08 | UNVERIFIED |
| `gpt-image-2` default quota 5 to 9 req/min; plan for 5 and request increase (`gpt-image-2.5-*` fixed at 5 RPM) | 02, 08, 10 | Request on day 0 |
| `gpt-image-1.5` / `gpt-image-1-mini` engines are limited access | 02, 03 | Apply on day 0 or leave disabled |
| MAI-Image request route and deployment format; `gpt-image-2.5-*` region availability in `eastus2` | 03, 07 | UNVERIFIED |
| Foundry IQ does not support GPT-6 as KB model: `kb-model` = `gpt-5.6-luna` is the only exception to "GPT-6 for all roles" | 00, 07, 10; [22](../research/technical/22-model-selection.md) | Decided (forced by docs) |
| GPT-6 support in Foundry Agent Service (`jr-brand-agent`) and in Foundry AI-assisted evaluators (judge) | 06, 07, 10 | UNVERIFIED; fallback: `kb-model` (`gpt-5.6-luna`) |
| FLUX has no built-in content filter: Content Safety on every FLUX output (drafts included) | 07 (C-25), 10, 11 | Enforce in the provider base class; whether `jr-guardrail` attaches to FLUX / MAI is UNVERIFIED |
| Semantic ranker Free plan (1,000 queries/month) too small for a pilot | 09, 11 | Switch to Standard plan for pilot |
| Event subscription must allow all 4 regions and role assignments | 02 | Ask organizers |
| Reasoning effort fixed by user decision (Luna `xhigh`, Sol `high` ceiling, never `max`, no premium judge deployment); about 3K reasoning tokens per call and a 30% UMKM escalation rate are planning values | 00, 03, 04, 07 (C-27), 08 (Q14, Q15), 09 | Decided; token counts UNVERIFIED, measure after spike S1 |
