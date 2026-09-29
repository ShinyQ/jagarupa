# 11. Security hardening for the pilot

> Scope: what changes between the hackathon deployment (public endpoints, managed identity, one API key) and a pilot with real UMKM photos and a bank tenant. Every change that touches a name, SKU, region or deployment type must land in [00-conventions](00-conventions.md) first. Researched 2026-09-29 against Microsoft Learn. Flags: **PREVIEW**, **UNVERIFIED**, **NEEDS 00 CHANGE**. Not legal advice; UU PDP items need review by Legal.

## TL;DR

- **Network:** new VNet-integrated Container Apps environment in `indonesiacentral` (workload profiles, internal, `/27` or larger subnet; cannot be added to the existing `cae-jr-{env}`), private endpoints for every data and AI service, public network access disabled, and **Azure Front Door Premium + WAF** as the only public entry (Private Link to the environment).
- **Models:** `chat` (`gpt-6-luna`), `chat-fallback` and `vision-judge` (`gpt-6-sol`), `kb-model` and `embed` move to **Data Zone Standard (US)**; all three GPT-6 models have Data Zone US in `eastus2` ([22 section 1.3](../research/technical/22-model-selection.md#13-region-and-deployment-type-availability)). The default image engine `image-gpt2` stays Global Standard because `gpt-image-2` has no Data Zone option; `gpt-image-2.5-*`, `gpt-image-1-mini` and MAI-Image have none either ([21](../research/technical/21-region-placement.md#6-data-residency)).
- **Identity:** Entra ID for bank users, **Entra External ID** for UMKM users; MCP moves from the `x-api-key` header to **Entra tokens** (optionally through **API Management**); no secrets left in Key Vault except CMK keys if adopted.
- **Protection and compliance:** Defender for Cloud (AI services, Storage malware scanning, Key Vault, Cosmos DB, container registry scanning), UU PDP consent including cross-border processing, retention and deletion pipeline, backups (Cosmos continuous, Blob soft delete and versioning), and an explicit DR stance: zone-redundant in `indonesiacentral`, no regional failover (no paired region).
- Cost of hardening: about USD 250 to 450/month on top of [09 section 2.2](09-cost-and-teardown.md#22-monthly-pilot) (**ESTIMATE**).

## 1. Hackathon vs pilot at a glance

| Area | Hackathon (`dev`, `demo`) | Pilot (`pilot`) |
|---|---|---|
| Ingress | ACA external ingress on `*.azurecontainerapps.io` for `web`, `api` and `mcp` (`mcp` external so Foundry Agent Service can reach it, protected by `x-api-key`, 00) | Front Door Premium + WAF, custom domain, ACA internal via Private Link; `mcp` internal or behind APIM |
| Data plane network | Public endpoints + Entra RBAC | Private endpoints, `publicNetworkAccess: Disabled` |
| Model deployment type | Global Standard | Data Zone Standard (US) for text/vision/embeddings (GPT-6); Global Standard for image engines without a Data Zone option |
| User auth | None or ACA built-in auth | Entra ID (bank), Entra External ID (UMKM) |
| MCP auth | `x-api-key` header on external ingress (Key Vault `mcp-api-key`) | Entra access tokens (Foundry project MI, `id-jr-api`), optional APIM |
| Keys | Microsoft-managed | Microsoft-managed by default; CMK optional (bank requirement) |
| Threat protection | None | Defender for Cloud plans |
| Data | Fictional, consented demo photos | Real UMKM photos with consent, retention schedule, deletion on request |
| Backup | Defaults | Cosmos continuous backup, Blob soft delete + versioning, Key Vault purge protection |
| Run execution | In-process, `api` 1 replica | Queue + worker (Container Apps job) so `api` can scale and survive deploys ([17](../research/technical/17-platform-and-deploy.md#2-sse-and-long-running-image-jobs)) |

## 2. Network isolation

### 2.1 Topology

```
 Internet (UMKM phones, bank users)
     |
 Azure Front Door Premium + WAF (global)  --Private Link-->  cae-jr-pilot (internal, VNet-integrated)
                                                               indonesiacentral, vnet-jr-pilot-idc
                                                               snet-aca (/27+, delegated Microsoft.App/environments)
                                                               snet-pe  (private endpoints)
     vnet-jr-pilot-idc  <== global VNet peering ==>  vnet-jr-pilot-eus2 (eastus2)
                                                        snet-agent (/27+, delegated, Foundry Standard agent injection)
                                                        snet-pe
 Private endpoints (PE) live in the VNet region; the target resource may be in another region:
   IDC snet-pe -> Blob, Cosmos, Key Vault, ACR (Premium), ai-jr-eus2 (EUS2), ai-jr-eus (EUS), srch-jr (SWC)
   Search (SWC) -> shared private links -> Blob (IDC) and ai-jr-eus2 (EUS2)
```

Facts used: a private endpoint must be in the same region and subscription as its VNet, but the Private Link resource can be in a different region ([private endpoint properties](https://learn.microsoft.com/azure/private-link/private-endpoint-overview#private-endpoint-properties)). Container Apps VNet integration needs a dedicated subnet of `/27` or larger for workload profiles environments, and subnet size cannot change after creation ([custom VNet](https://learn.microsoft.com/azure/container-apps/custom-virtual-networks#subnet)). Front Door Premium Private Link to an internal Container Apps environment is supported for workload profiles environments only; approve the private endpoint connection on the environment ([Front Door + ACA](https://learn.microsoft.com/azure/container-apps/front-door-custom-virtual-network-private-link)).

**NEEDS 00 CHANGE:** a new environment (the existing `cae-jr-{env}` has no VNet and cannot be converted), VNet and subnet names (proposed `vnet-jr-{env}-idc`, `vnet-jr-{env}-eus2`, `snet-aca`, `snet-pe`, `snet-agent`), Front Door profile `afd-jr-{env}`, WAF policy `wafjr{env}`.

### 2.2 Disable public network access per service

| Service | Pilot setting | Private access path | Gotchas |
|---|---|---|---|
| Container Apps env `cae-jr-pilot` | Internal VIP, `publicNetworkAccess: Disabled` | Front Door Premium Private Link | Private endpoints add a **Dedicated Plan Management** charge even on Consumption ([billing](https://learn.microsoft.com/azure/container-apps/private-endpoints-with-dns)) |
| Storage `stjrpilot*` | `publicNetworkAccess: Disabled`, `allowBlobPublicAccess: false`, shared key off (already) | PE `blob` in IDC; Search shared private link `blob` | Browser uploads/downloads use user delegation SAS: SAS does not bypass the network rule, so serve files through `api` or Front Door, or keep a narrowly scoped public path. **Design decision needed** |
| Cosmos `cosmos-jr-pilot` | `publicNetworkAccess: Disabled` | PE `Sql` in IDC | Data Explorer in the portal stops working from outside the VNet |
| Key Vault `kv-jr-pilot-*` | `publicNetworkAccess: Disabled`, purge protection on (00) | PE `vault` in IDC | ACA Key Vault references then need the PE (or the environment outbound IPs) ([manage secrets](https://learn.microsoft.com/azure/container-apps/troubleshoot-deployment-errors)) |
| ACR `crjrpilot*` | Premium SKU (private endpoints are Premium only), public disabled, admin user off | PE `registry` in IDC | **NEEDS 00 CHANGE** (Basic to Premium); CI pushes need a self-hosted runner in the VNet or ACR tasks with a dedicated agent pool ([ACR Private Link](https://learn.microsoft.com/azure/container-registry/container-registry-private-endpoints)) |
| Foundry `ai-jr-eus2-*` | `publicNetworkAccess: Disabled`, local auth off (already) | PE `account` from IDC (for `api`) and EUS2 (for agent subnet) | Foundry portal then works only from inside the network (VPN / jump host). Agent Service private networking needs Standard setup with VNet injection into a `/27` delegated subnet in the Foundry region ([Agent Service VNet](https://learn.microsoft.com/azure/foundry/agents/how-to/virtual-networks)) |
| Vision `ai-jr-eus-*` | `publicNetworkAccess: Disabled` | PE `account` from IDC | |
| AI Search `srch-jr-pilot-*` | `publicNetworkAccess: Disabled` | PE `searchService` from IDC; outbound shared private links to Blob and `ai-jr-eus2-*` | Basic supports KB calls to Azure OpenAI and indexers without skillsets over shared private link, but **not private connections to a Foundry resource from skillsets on Basic**; if `ks-brandbooks` ingestion runs a skillset (verbalization, OCR), the pilot needs **S1** (USD 0.336/h) ([Search shared private link limits](https://learn.microsoft.com/azure/search/search-limits-quotas-capacity#shared-private-link-resource-limits)) **UNVERIFIED** which pipeline Foundry IQ creates |
| App Insights / Log Analytics | Keep public ingestion, set `DisableLocalAuth: true` and ingest with Entra (**Monitoring Metrics Publisher**); add Azure Monitor Private Link Scope only if the bank demands it | AMPLS (optional) | AMPLS changes DNS for the whole VNet; Foundry project trace ingestion path with AMPLS is **UNVERIFIED** |
| MCP `ca-jr-mcp` | Internal ingress in the VNet environment | `api` calls it privately; Foundry agents reach it through Standard setup networking, or through APIM | See section 4 |

## 3. Models: Data Zone Standard (US)

| Deployment | Hackathon | Pilot | Why |
|---|---|---|---|
| `chat` (`gpt-6-luna`) | Global Standard | **Data Zone Standard (US)** | Data Zone US available in `eastus2`; processing stays in the US data zone; +10% price (0.11 / 0.55 vs 0.10 / 0.50 per 1M, Retail API) |
| `vision-judge` (`gpt-6-sol`) | Global Standard | **Data Zone Standard (US)** | Data Zone US in `eastus2`; 2.20 / 11.00 vs 2.00 / 10.00 per 1M |
| `chat-fallback` (`gpt-6-sol`) | Global Standard | **Data Zone Standard (US)** | Same as `vision-judge` |
| Reasoning effort (all GPT-6 deployments) | Luna `xhigh`, Sol `high` | **Unchanged** (00; Sol never above `high`, never `max`) | Data Zone adds 10% to reasoning tokens too (billed as output); enterprise tenants use `JUDGE_ESCALATION_MODE` `always`, so budget the Sol line at the Data Zone rate ([09](09-cost-and-teardown.md)) |
| `kb-model` (`gpt-5.6-luna`) | Global Standard | **Data Zone Standard (US)** if offered | Data Zone US for `gpt-5.6-luna` in `eastus2` is **UNVERIFIED** (not in the 22 research); else keep Global Standard with the same consent wording |
| `embed` (`text-embedding-3-large`) | Global Standard | **Data Zone Standard** | Changing the embedding deployment type does not change vectors (same model) |
| `image-gpt2` (`gpt-image-2`, default engine) | Global Standard | **Global Standard** (no Data Zone option) | For bank tenants with stricter terms, restrict `IMAGE_MODELS_ALLOWED_ENTERPRISE` to engines with a Data Zone option (below) |
| `image-flare`, `image-sunburst` (`gpt-image-2.5-*`) | Global Standard | **Global Standard** (no Data Zone meter) | Region availability itself is **UNVERIFIED** ([22 section 3.1](../research/technical/22-model-selection.md#31-status-and-placement)) |
| `image-mini` (`gpt-image-1-mini`, optional) | Global Standard | **Global Standard** (no Data Zone option) | |
| `image-gpt15` (`gpt-image-1.5`, optional) | Global Standard | **Data Zone Standard (US)** if enabled | Offered as Data Zone US in `eastus2`; limited access and retires 2026-12-16 ([21](../research/technical/21-region-placement.md#21-foundry-models-safety-evaluation)) |
| `image-flux` (`FLUX.2-pro`), `image-kontext` (`FLUX.1-Kontext-pro`) | Global Standard | **Data Zone Standard (US)** if enabled | Data Zone US / EU offered; no built-in content filter, so Content Safety on every output stays mandatory |
| `image-mai` (`MAI-Image-2.6-Flash` on `ai-jr-eus-*`, optional, **PREVIEW**) | Global Standard | Keep off for bank tenants, or Global Standard with the same consent wording | No Data Zone option ([22 section 3.1](../research/technical/22-model-selection.md#31-status-and-placement)); `jr-guardrail` must be replicated to `ai-jr-eus-*` (00) |

Data at rest for Global and Data Zone deployments (for example the abuse monitoring store) stays in the resource geography (US for `ai-jr-eus2-*`); only the processing location differs ([data privacy](https://learn.microsoft.com/azure/foundry/responsible-ai/openai/data-privacy), [deployment types](https://learn.microsoft.com/azure/foundry/foundry-models/concepts/deployment-types)). Data Zone quota is separate from Global quota (GPT-6 Data Zone Tier 1: 333K TPM per model, [22 section 1.4](../research/technical/22-model-selection.md#14-default-quota-global-standard--data-zone-standard-per-model-per-subscription-and-region)): request it before the switch. 00 already provides the `textModelSku` switch (GlobalStandard to DataZoneStandard) for text models; image engine SKUs still **NEED A 00 CHANGE** per engine. Image engines without a Data Zone option (`gpt-image-2`, `gpt-image-2.5-*`, `gpt-image-1-mini`, MAI-Image) process globally: cover them in the consent wording or exclude them from the bank tier allowlist. Optional: apply for modified abuse monitoring for the bank tier ([21 section 6](../research/technical/21-region-placement.md#6-data-residency)).

## 4. Identity and authentication

### 4.1 Users

| Tenant type | Identity provider | Integration | Notes |
|---|---|---|---|
| Bank / enterprise (marketing team) | Bank's **Microsoft Entra ID** (workforce), multi-tenant app registration or B2B guests | Next.js with MSAL (or ACA built-in auth, [ACA authentication](https://learn.microsoft.com/azure/container-apps/authentication)); `api` validates the JWT (`iss`, `aud`, `tid`) and maps `tid` to a JagaRupa `tenantId` | Conditional Access stays with the bank |
| UMKM sellers | **Microsoft Entra External ID** (customer tenant) with email OTP and Google sign-in; phone OTP if available in the tenant (**UNVERIFIED** for Indonesia) | User flows with Bahasa Indonesia branding ([External ID](https://learn.microsoft.com/entra/architecture/deployment-external-intro)) | Bank bundle: federate or deep-link from the bank super-app |

Rules: `tenantId` always comes from the validated token, never from the request body; every Cosmos query uses the `/tenantId` partition key and every Search query adds a `tenantId` filter server-side; SAS URLs are user delegation SAS scoped to one blob, 15 minutes max.

### 4.2 MCP: API key to Entra (and optionally APIM)

| Option | How | Pros | Cons |
|---|---|---|---|
| A. Entra tokens directly | App registration `jr-mcp` with an app role (for example `Mcp.Invoke`); `id-jr-api` and the Foundry project managed identity get the role; MCP server validates `aud`, `iss`, `roles`; Foundry connection uses project managed identity (**PREVIEW** connection types, [11 research](../research/technical/11-foundry-iq.md), [15](../research/technical/15-mcp-tools.md)) | No shared secret, no extra service | Token validation code in the MCP server |
| B. API Management in front | MCP server internal; APIM exposes it, validates Entra tokens with `validate-azure-ad-token`, adds rate limits and logging; backend auth with managed identity ([secure MCP in APIM](https://learn.microsoft.com/azure/api-management/secure-mcp-servers), [MCP in APIM](https://learn.microsoft.com/azure/api-management/mcp-server-overview)) | Central policy, quotas per tenant, audit | Cost and one more hop; APIM tier with VNet support needed |

Retire `mcp-api-key` after the switch (delete the secret; purge protection keeps it recoverable for the retention period). **NEEDS 00 CHANGE** (00 names the API key as the only exception).

### 4.3 Workload identity (keep and tighten)

- Keep one UAMI per app (`id-jr-api`, `id-jr-mcp`, `id-jr-web`); scope roles to containers or secrets where possible ([04 section 2.4](04-identity-rbac-config-secrets.md#24-hardening-for-the-pilot)).
- Remove the deployer's data-plane roles after provisioning; CI via GitHub OIDC identity `sp-jr-gh-pilot` with environment protection rules on `pilot` ([06](06-cicd-github-actions.md)).
- App Insights local auth off, Entra ingestion.

## 5. Keys and encryption (optional CMK)

Default: Microsoft-managed keys, TLS 1.2+ everywhere. Customer-managed keys only if the bank requires them.

| Service | CMK support | Pilot note |
|---|---|---|
| Storage | Yes, per account (Key Vault key, UAMI) | Needs Key Vault purge protection ([Key Vault soft delete](https://learn.microsoft.com/azure/key-vault/general/soft-delete-overview)) |
| Cosmos DB | Yes | Plan at account creation; check whether enabling on an existing serverless account is supported (**UNVERIFIED**) |
| Foundry / AIServices | Yes (account-level CMK) | A lost key or identity can leave the account undeletable; keep the vault and identity until the account is purged |
| AI Search | Yes (per index / synonym map, enforcement policy) | Tier support **UNVERIFIED** for Basic |
| Key Vault | Standard (software keys) or Premium (HSM) | Premium only if HSM-backed keys are mandated |

## 6. Edge protection: Front Door Premium + WAF

- Premium tier (Private Link origins are not supported on Standard).
- WAF policy in Prevention mode: Microsoft default rule set, bot manager, custom rate limit on `POST /api/runs` and uploads per client IP, geo filter optional (Indonesia + bank offices).
- Routes: `/` to `ca-jr-web`; `/api/*` to `ca-jr-api` with **caching off** and compression off for `text/event-stream`.
- **UNVERIFIED:** SSE through Front Door (origin response timeout and buffering). Run the S5 SSE spike again through Front Door before go-live; keep the 200 s server-side rotation.

## 7. Defender for Cloud

| Plan | Covers | Why for JagaRupa |
|---|---|---|
| Defender CSPM (foundational, free) | Secure score, recommendations | Baseline; track "public network access should be disabled" findings |
| **Threat protection for AI services** | `ai-jr-eus2-*`, `ai-jr-eus-*`; jailbreak and data exposure alerts, integrates with Prompt Shields ([AI threat protection](https://learn.microsoft.com/azure/defender-for-cloud/ai-threat-protection), [enable](https://learn.microsoft.com/azure/defender-for-cloud/ai-onboarding)) | Brief text is user-controlled; alerts complement our G1 to G3 gates |
| Defender for Storage (malware scanning) | `stjrpilot*` | UMKM uploads are untrusted files |
| Defender for Key Vault, Defender for Cosmos DB | Vault and database anomaly alerts | Low cost, high signal |
| Defender for Containers (registry scanning) | `crjrpilot*` images | Vulnerability assessment of `api`, `web`, `mcp` images |

Enabling a plan needs Owner or Contributor on the subscription; costs per plan are on the Defender pricing page (**ESTIMATE** in [09](09-cost-and-teardown.md#22-monthly-pilot)).

## 8. UU PDP (Law No. 27/2022): consent, cross-border, retention

Not legal advice; validate with Legal and, for the bank tier, the bank's compliance team (OJK expectations).

| Requirement area | JagaRupa implementation |
|---|---|
| Lawful basis and consent | Explicit consent at sign-up (Bahasa Indonesia first) covering: processing of product photos and business text, **processing outside Indonesia** (US for AI inference, EU for the search index of derived metadata, [21 section 6](../research/technical/21-region-placement.md#6-data-residency)), and AI generation. Store consent version and timestamp in `tenants` |
| Data minimization | No faces, phone numbers or addresses in photos sent to models or indexed; client-side hint plus a server-side check (Content Safety / vision) before upload; Search index holds derived metadata only |
| Cross-border transfer | Document the transfer basis and safeguards (Microsoft DPA, encryption, Data Zone for text models); keep originals and outputs at rest in `indonesiacentral` |
| Data subject rights | "Delete my data" job per tenant: Blob (`originals`, `library`, `assets`, `brandkits`, `cutouts`, `raw-generations`), Cosmos (containers partitioned by `/tenantId`; `events` is partitioned by `/runId`, so delete by the tenant's run ids or let the 7-day TTL expire), Search (`assets-idx` docs by `tenantId`, KB sources), App Insights (purge API if identifiers were logged). Target completion within 3 x 24 hours (**verify** the statutory deadline) |
| Breach notification | Runbook: detect (Defender alerts), assess, notify the data subjects and the authority within the UU PDP deadline (commonly cited as 3 x 24 hours, **verify**) |
| Retention (proposal) | `events` TTL 7 days (00); `runs` 12 months; approved `assets` until the tenant deletes them; `originals` 90 days after account closure; `audit` 5 years for the bank tier; logs 30 days (00); Microsoft abuse monitoring data per the Foundry data privacy terms |
| Accountability | Record of processing, DPO contact, DPIA for the bank pilot |

## 9. Backup and recovery

| Data | Mechanism | Setting | Notes |
|---|---|---|---|
| Cosmos `cosmos-jr-pilot` | Continuous backup, point-in-time restore | `Continuous7Days` (free meter) or `Continuous30Days` (0.20 per GB-month in IDC) | Backups are residency-restricted (Local/Zone) in Indonesia. **UNVERIFIED:** continuous backup on a **serverless** account; if not supported, keep periodic backup (default) or move to provisioned autoscale (**NEEDS 00 CHANGE**) ([continuous backup](https://learn.microsoft.com/azure/cosmos-db/continuous-backup-restore-introduction)) |
| Blob `stjrpilot*` | Blob soft delete (14 days), container soft delete (14 days), versioning, optional point-in-time restore for block blobs | ZRS (00) | Versioning roughly doubles storage for edited files; lifecycle rule to delete old versions after 30 days ([soft delete](https://learn.microsoft.com/azure/storage/blobs/soft-delete-blob-overview), [versioning](https://learn.microsoft.com/azure/storage/blobs/versioning-overview)) |
| `raw-generations` (C2PA originals) | Optional time-based immutability policy | 1 year for the bank tier | Provenance evidence |
| AI Search `assets-idx`, `kb-brand` | No backup; rebuild | Re-index script from Blob + Cosmos `assets`; KB definitions in git | Rebuild time is the RTO for search |
| Key Vault | Soft delete + purge protection | Retention 90 days (set at creation) | |
| Config (guardrails, blocklists, index and KB JSON, workbook) | Git + IaC | | `azd provision` is the restore |
| Container images | ACR + git tags | | Rebuild from git |

Test restore once before go-live (Cosmos PITR into a new account, Blob version restore).

## 10. DR stance

- `indonesiacentral` has **3 availability zones and no paired region** ([regions list](https://learn.microsoft.com/azure/reliability/regions-list)).
- **Zonal:** make the pilot zone-redundant: Container Apps environment with zone redundancy (requires a VNet, which the pilot has anyway; min replicas 2 per app, which needs the queue + worker change for `api`) ([ACA reliability](https://learn.microsoft.com/azure/reliability/reliability-container-apps)); Storage ZRS (00); Cosmos zone redundancy (serverless: only at creation, [03](03-infrastructure-as-code.md)); AI Search 2+ replicas for the query SLA ([Search limits](https://learn.microsoft.com/azure/search/search-limits-quotas-capacity#service-limits)).
- **Regional:** no automatic failover. Stance for the pilot: **RTO 1 business day, RPO 24 h for app data, 0 for data at rest once the region returns.** Options during a long `indonesiacentral` outage: redeploy the app tier with `appLocation=eastus2` and serve new work only (existing assets unavailable, and data residency changes: needs consent terms that allow it). AI dependencies follow [08 runbook 7.5](08-observability-and-operations.md#75-regional-outage-fallbacks-per-21-section-10).
- Revisit if the bank requires an RTO under 4 h (would need an in-country or approved secondary region plus data replication).

## 11. Pilot hardening checklist

| # | Control | Hackathon | Pilot target | Effort | 00 change | Ref |
|---|---|---|---|---|---|---|
| 1 | VNet-integrated ACA environment (internal, `/27`+) | No VNet | New `cae-jr-pilot` in `vnet-jr-pilot-idc` | M | Yes | [2.1](#21-topology) |
| 2 | Front Door Premium + WAF, custom domain | ACA FQDNs | AFD Premium, WAF Prevention, Private Link origin | M | Yes | [6](#6-edge-protection-front-door-premium--waf) |
| 3 | Private endpoints: Blob, Cosmos, Key Vault, ACR, AI (x2), Search | None | All in `snet-pe`, private DNS zones linked | M | Yes | [2.2](#22-disable-public-network-access-per-service) |
| 4 | `publicNetworkAccess: Disabled` per service | Enabled | Disabled (App Insights optional) | S | No | [2.2](#22-disable-public-network-access-per-service) |
| 5 | Search shared private links (Blob, `ai-jr-eus2-*`) and tier check | n/a | Approved links; S1 if skillsets need Foundry privately | S to M | Maybe (tier) | [2.2](#22-disable-public-network-access-per-service) |
| 6 | Foundry Standard agent setup with VNet injection (EUS2) | Basic | Standard + `snet-agent` | M | Yes | [2.2](#22-disable-public-network-access-per-service) |
| 7 | ACR Premium, admin off | Basic | Premium | S | Yes | [2.2](#22-disable-public-network-access-per-service) |
| 8 | Data Zone Standard (US) for text, vision, embeddings (GPT-6, `embed`); Data Zone image engines only for the bank tier | Global | Data Zone; quota requested | S | Yes | [3](#3-models-data-zone-standard-us) |
| 9 | User auth: Entra ID (bank), External ID (UMKM) | None / built-in | Enforced on `web` and `api` | M | No | [4.1](#41-users) |
| 10 | Tenant isolation checks (token-derived `tenantId`, partition key, Search filter) | Convention | Automated tests | S | No | [4.1](#41-users) |
| 11 | MCP auth via Entra (or APIM) | `x-api-key` | Entra roles; delete `mcp-api-key` | M | Yes | [4.2](#42-mcp-api-key-to-entra-and-optionally-apim) |
| 12 | App Insights Entra-only ingestion | Connection string | `DisableLocalAuth` + Monitoring Metrics Publisher | S | No | [2.2](#22-disable-public-network-access-per-service) |
| 13 | CMK (only if required) | Microsoft-managed | Storage, Cosmos, AI, Search | M | Yes | [5](#5-keys-and-encryption-optional-cmk) |
| 14 | Defender for Cloud plans | Off | AI services, Storage (malware), Key Vault, Cosmos, Containers | S | No | [7](#7-defender-for-cloud) |
| 15 | Consent (incl. cross-border) and privacy notice in Bahasa | Demo text | Versioned consent in `tenants` | M | No | [8](#8-uu-pdp-law-no-272022-consent-cross-border-retention) |
| 16 | Retention and deletion pipeline | TTL on `events` only | Schedule applied, delete-my-data job tested | M | No | [8](#8-uu-pdp-law-no-272022-consent-cross-border-retention) |
| 17 | Cosmos continuous backup | Default periodic | `Continuous7Days` (or 30) | S | Maybe | [9](#9-backup-and-recovery) |
| 18 | Blob soft delete, container soft delete, versioning, lifecycle | Off | On (14 days), versions pruned at 30 days | S | No | [9](#9-backup-and-recovery) |
| 19 | Key Vault purge protection | Off (dev/demo) | On (00) | S | No | 00 |
| 20 | Zone redundancy (ACA, Cosmos, Search replicas) | Single zone | Zone-redundant, min 2 replicas | M | Yes | [10](#10-dr-stance) |
| 21 | Queue + worker for runs (`api` scalable, deploy-safe) | In-memory, 1 replica | Container Apps job + queue | M | Yes | [17](../research/technical/17-platform-and-deploy.md#2-sse-and-long-running-image-jobs) |
| 22 | Sensitive telemetry off, sampling | Content recording on in dev | `ENABLE_SENSITIVE_DATA=false`, sampling 25% | S | No | [08](08-observability-and-operations.md#12-ca-jr-api-python) |
| 23 | Azure Policy baseline (allowed locations = 4 regions, deny public network access, require tags) | None | Assigned to `rg-jr-pilot` | S | No | [02 section 7](02-prerequisites-and-subscription.md#7-subscription-policy-checks) |
| 24 | Restore drill (Cosmos PITR, Blob version, Search rebuild) | None | Done once before go-live | S | No | [9](#9-backup-and-recovery) |
| 25 | Budget and alerts sized for pilot | USD 150 | USD 700 to 900 + hardening | S | No | [09](09-cost-and-teardown.md#51-budgets-and-alerts) |

Effort: S under half a day, M one to three days.

## 12. Open issues and inconsistencies

- 00 describes the hackathon; items marked "Yes" in the 00 column need 00 updates before pilot IaC work (new environment, VNets, ACR Premium, Data Zone, MCP auth, zone redundancy, queue + worker).
- **UNVERIFIED:** Cosmos continuous backup on serverless; CMK on existing serverless Cosmos; Search Basic CMK; which pipeline Foundry IQ creates for Blob knowledge sources (decides Basic vs S1 under private networking); SSE through Front Door; External ID phone OTP for Indonesia; Foundry trace ingestion with AMPLS.
- Storage with public access disabled breaks direct browser SAS downloads; choose between proxying through `api` / Front Door or a limited public path.

## Sources

- Private endpoint overview (cross-region resources): https://learn.microsoft.com/azure/private-link/private-endpoint-overview
- Container Apps custom VNet: https://learn.microsoft.com/azure/container-apps/custom-virtual-networks
- Container Apps private endpoints and billing: https://learn.microsoft.com/azure/container-apps/private-endpoints-with-dns
- Front Door Premium with Private Link to Container Apps: https://learn.microsoft.com/azure/container-apps/front-door-custom-virtual-network-private-link
- Container Apps reliability (zone redundancy): https://learn.microsoft.com/azure/reliability/reliability-container-apps
- Container Apps authentication: https://learn.microsoft.com/azure/container-apps/authentication
- Foundry Agent Service private networking: https://learn.microsoft.com/azure/foundry/agents/how-to/virtual-networks
- AI Search shared private links: https://learn.microsoft.com/azure/search/search-indexer-howto-access-private ; limits: https://learn.microsoft.com/azure/search/search-limits-quotas-capacity
- AI Search private endpoint: https://learn.microsoft.com/azure/search/service-create-private-endpoint
- ACR Private Link (Premium): https://learn.microsoft.com/azure/container-registry/container-registry-private-endpoints
- Deployment types (Data Zone): https://learn.microsoft.com/azure/foundry/foundry-models/concepts/deployment-types
- Data, privacy and security for Azure OpenAI: https://learn.microsoft.com/azure/foundry/responsible-ai/openai/data-privacy
- API Management MCP servers: https://learn.microsoft.com/azure/api-management/mcp-server-overview ; secure access: https://learn.microsoft.com/azure/api-management/secure-mcp-servers
- Microsoft Entra External ID deployment guide: https://learn.microsoft.com/entra/architecture/deployment-external-intro
- Defender for Cloud AI threat protection: https://learn.microsoft.com/azure/defender-for-cloud/ai-threat-protection ; enable: https://learn.microsoft.com/azure/defender-for-cloud/ai-onboarding
- Cosmos DB continuous backup: https://learn.microsoft.com/azure/cosmos-db/continuous-backup-restore-introduction
- Blob soft delete: https://learn.microsoft.com/azure/storage/blobs/soft-delete-blob-overview ; versioning: https://learn.microsoft.com/azure/storage/blobs/versioning-overview
- Key Vault soft delete and purge protection: https://learn.microsoft.com/azure/key-vault/general/soft-delete-overview
- Azure regions list: https://learn.microsoft.com/azure/reliability/regions-list
