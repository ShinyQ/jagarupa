# Validation: 002 infra-deploy (dev)

Live results against `RG-RnD-JagaRupa` (subscription `IUR-AI-ML-9K`) on 2026-09-30, Operator `kurniadi.ahmad` (Contributor on the subscription, no `Microsoft.Authorization/*/write`). Everything below ran with `JR_DEPLOY_ROLE_ASSIGNMENTS=false`; items that need ARM role assignments are marked **blocked (RBAC)** and tracked in the `needs-owner-rbac` issue.

## Preflight (T027, SC-008)

19 checks, 0 failed, 56 s (target under 3 minutes): tools, subscription and RG, env schema, 10 providers registered, no allowed-locations policy on the RG, no soft-deleted conflicts, quota for all 8 deployments, effort and engine rules, Entra app creation allowed, role assignments WARN (off), operator principal, secrets generated.

## What-if (azd provision --preview)

21 creates, all inside `RG-RnD-JagaRupa`, no role assignments (flag off), no subscription-scope change. Log kept in the session artifacts.

## Foundation (T029, quickstart B)

| Check | Result |
|---|---|
| Resources and names match `resource-inventory.yaml` | `check_conventions.py --live` passed |
| Cosmos `jr`: 9 containers, keys and TTL | tenants `/tenantId`, users `/userId`, runs/usage_ledger/audit/brands/assets/approvals `/tenantId,/id`, events `/runId` TTL 604800 |
| Storage: 7 containers, shared key off, ZRS | pass |
| `ca-jr-api` internal ingress, 1/1 replicas | pass; public request to the internal FQDN returns 404 from the environment edge |
| No-op re-provision | `azd provision` 2 min 1 s to 2 min 56 s with no resource changes (target under 15 min) |
| Preflight negatives | covered by unit tests (`test_preflight.py`, `test_contracts.py`): wrong subscription, `JUDGE_REASONING_EFFORT=xhigh`, `CHAT_REASONING_EFFORT=high`, sunburst default, disabled default engine, quota shortfall |

Issues found and fixed during provisioning: AI Search Basic unavailable in `swedencentral` (moved to `southeastasia`, user approved); ARM preflight rejects a guardrail that references blocklists before they exist (two-phase `JR_GUARDRAIL_BLOCKLISTS_READY`); concurrent child writes on one AI account (`@batchSize(1)`); Container Apps exchanges the registry token even for a public placeholder image (registry entry only once RBAC is in place); existing-image lookup must be a separate deployment (circular reference).

## AI layer (T045, partial)

| Check | Result |
|---|---|
| Deployments | `chat` gpt-6-luna 2026-09-22 (200), `vision-judge` and `chat-fallback` gpt-6-sol 2026-09-22 (150, 100), `kb-model` gpt-5.6-luna 2026-07-09 (50), `embed` text-embedding-3-large (100), `image-gpt2` gpt-image-2 2026-04-21 (5), `image-flare` gpt-image-2.5-flare 2026-09-08 (5), `image-flux` FLUX.2-pro (1); all GlobalStandard |
| Guardrail | `jr-guardrail` on every deployment including FLUX.2-pro (no override needed); blocklists referenced on Prompt and Completion |
| Blocklist items | 8 + 5 items synced with deterministic ids; re-run reports 0 changes |
| Content Safety text blocklists | blocked (RBAC: Cognitive Services User) |
| `assets-idx` | created (201), re-run 204; 003's `31_library_index` merge reports no changes |
| `ks-playbooks` / `kb-umkm-playbook` | blocked (RBAC: S1, the Search identity cannot read `playbooks`) |
| Project connections `jr-mcp`, `jr-kb-playbook-mcp`, App Insights | created |
| Vision `ai-jr-eus-*` | created, no project, local auth disabled; `image-mai` off |

## Apps and sign-in (T055, blocked)

Container apps run the placeholder image; `azd deploy` waits for AcrPull and Key Vault Secrets User (RBAC). Entra: `jr-api-dev` (`api://jr-api-dev`, AzureADMyOrg, Azure CLI pre-authorized) and `jr-web-dev` (AzureADMultipleOrgs, federated credential `mi-id-jr-web` trusting `id-jr-web`, no secret) exist. Demo tenant `t-umkm-busari` seeded (create-if-absent; second run "already present").

Caller trust channel (001 issue #19), local path against dev Cosmos with `az login`: trusted oid 200, missing token 401, wrong audience 401, untrusted oid 401, foreign tenant header 403 `TENANT_FORBIDDEN`. Found and fixed: v2 access tokens carry the app id as `aud`, so the api `API_AUDIENCE` is now `api://jr-api-dev,<app id>`.

Live tenancy suite (001 issue #21): `JR_LIVE_TESTS=1 pytest -m live` 1 passed (tenancy), 2 skipped (003 placeholders); `sync_cosmos --dry-run` layout matches.

## Later-feature follow-ups folded in

- #24 (003): `assets` container, Blob Delegator and AI/Search roles in the plan, api settings, segmenter weights in the api image, base index aligned with the library fields; `31_library_index` and `60_seed_library` run through the extension point.
- #31 (004): `brands` container, `brandkits` covered by the api Blob roles and web-origin CORS, fonts and brand config shipped in the api image (`COPY . .`), `COSMOS_CONTAINER_BRANDS` and `BRAND_RECONCILER_ENABLED`, `61_seed_brand` runs after `60_seed_library` (warns until library seed images exist).

## CI and CD (T056 to T064)

Local: actionlint, shellcheck, hadolint, Bicep build and lint, convention check, 24 hook tests, 9 mcp tests, 170 api tests, typecheck, lint, build, seller bundle, i18n, MCP lint, em dash check all pass. `sp-jr-gh-dev` created (appId `f83745c9-a38b-468f-ae3b-e69aa4638845`) with federated credential for `environment:dev`; GitHub environment `dev` (main only) and variables set; its RG roles are blocked (RBAC), so CD is gated by `JR_CD_ENABLED=false`. T064 blocked.

## Observability and cost (T070, partial)

`log-jr-dev`, `appi-jr-dev`, diagnostic settings, `ag-jr-dev`, alerts A1, A4, A5, A6, A7, A15, workbook `wb-jr-dev`, `budget-jr-dev` (150 USD monthly, 50/80/100 actual, 100 forecast) exist. Telemetry from the apps waits for the deploy.

## Teardown (T075)

Not run: it would delete the environment that the RBAC grant and 001 validation are waiting for. `teardown.sh` is shellcheck clean and keeps the RG.
