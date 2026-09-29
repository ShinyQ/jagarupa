# 17. Platform and deployment (Azure Container Apps, identity, azd, region, cost, CI)

> Scope: how to host JagaRupa (Next.js + FastAPI with SSE) on Azure Container Apps, keep long image jobs alive, wire managed identity to every data plane, pick a region where every AI dependency exists, start from an azd template, and estimate cost. Researched 2026-09-29 against Microsoft Learn, Azure-Samples, Azure Verified Modules, and the Azure Retail Prices API. Flags: **PREVIEW**, **REGION-LIMITED**, **ACCESS APPROVAL**.

## TL;DR

- **Region: superseded by per-service placement in [21-region-placement.md](21-region-placement.md)** (user priority: Indonesia Central > East US/East US 2 > Sweden Central): ACA, Cosmos, Blob, Key Vault, monitoring, ACR in Indonesia Central; Foundry in East US 2; Vision in East US; AI Search in Sweden Central. Original analysis: **Sweden Central.** It is the only region checked that has all of: gpt-image-1/1-mini/1.5/2 (Global Standard), GPT-5.4 / 5.5 / 5.6 vision models, AI Search **agentic retrieval** (also on free tier), and **every** Content Safety guardrail including groundedness. **East US 2 has the models but AI Search lists it as "high demand, prevents creation of new search services".** ([model regions](https://learn.microsoft.com/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability), [search regions](https://learn.microsoft.com/azure/search/search-region-support), [content safety regions](https://learn.microsoft.com/azure/ai-services/content-safety/region-availability))
- **Two container apps in one ACA environment:** `web` (Next.js, external) and `api` (FastAPI, external with CORS, SSE). Browser opens `EventSource` directly to `api` so Next.js never buffers the stream.
- **ACA HTTP request timeout is 240 s and not configurable** on the default ingress. A 3-channel campaign with 3 refine loops can exceed that. Use a **job pattern**: `POST /campaigns` returns `202 + job_id`, work runs in a background task, events are persisted, and `GET /campaigns/{id}/events` is a **resumable SSE** stream (`Last-Event-ID`, 15 s heartbeats, server closes before ~200 s, browser auto-reconnects). Premium ingress raises idle timeout to max 30 min but needs workload profiles. ([ingress](https://learn.microsoft.com/azure/container-apps/ingress-overview), [premium ingress](https://learn.microsoft.com/azure/container-apps/premium-ingress))
- **Keyless everywhere:** one **user-assigned managed identity** on both apps with data-plane roles on Foundry, Storage, Cosmos (SQL role assignment, not ARM RBAC), Search, Key Vault, ACR. `DefaultAzureCredential` + `AZURE_CLIENT_ID`.
- **Start from** `Azure-Samples/get-started-with-ai-agents` (ACA + Foundry + Search + App Insights + managed identity, `azd up` in 7-15 min) and swap in AVM modules for Cosmos and Key Vault. `Azure-Samples/azd-ai-starter-basic` is the minimal Foundry-only infra alternative.
- **Cost:** about **$25-45 for the 2-day hackathon** (images dominate) and roughly **$350-700/month for a small pilot** (see tables).

## 1. Topology

```text
                 Internet
                    |
     +--------------+------------------------------+
     | ACA environment (Consumption, Sweden Central) |
     |                                               |
     |  web  (Next.js, external ingress, 0.5 vCPU)   |
     |    |  static UI, calls api via fetch/EventSource (CORS allowlist)
     |    v                                          |
     |  api  (FastAPI + Agent Framework, external,   |
     |        min 1 / max 1 replica for hackathon)   |
     +------|----------------------------------------+
            | user-assigned managed identity (keyless)
   +--------+---------+----------+-----------+-----------+-----------+
   v                  v          v           v           v           v
 Foundry resource   Blob       Cosmos DB   AI Search   Key Vault   App Insights
 (gpt-image-2,      (raw +     (serverless: (Basic,    (3rd-party  (+ Log
  GPT-5.x vision,    composed   campaigns,   agentic    secrets     Analytics)
  chat, Content      assets,    job events,  retrieval, only)
  Safety APIs)       brand kit) safetyEvents) Foundry IQ)
```

### One app or two?

| Option | Pros | Cons | Verdict |
|---|---|---|---|
| **Two apps (web + api)** | Independent images/scaling, SSE straight from FastAPI, matches azd multi-service `azure.yaml` | CORS, two FQDNs | **Use this** |
| One app, Next.js proxies `/api` to FastAPI (same container or sidecar) | Single origin | Next.js route-handler proxies can buffer/compress SSE; two runtimes in one image | Avoid |
| Next.js as static export on Azure Static Web Apps + api on ACA | Cheap front end | Another service to wire in 2 days | Pilot option |

## 2. SSE and long-running image jobs

### Facts

- ACA HTTP ingress: HTTP/1.1 and HTTP/2, WebSockets, gRPC; **request timeout 240 s**; ACA "doesn't permit users to specify a custom timeout value". ([ingress overview](https://learn.microsoft.com/azure/container-apps/ingress-overview), [Spring Apps migration table](https://learn.microsoft.com/azure/spring-apps/migration/migrate-to-azure-container-apps-network))
- **Premium ingress** (environment-level, workload profiles): `requestIdleTimeout` default 4 min, **min 4, max 30** minutes. ([premium ingress](https://learn.microsoft.com/azure/container-apps/premium-ingress))
- Image calls take **10-30 s, up to 60 s** each (doc 10), plus critic and copy calls. A full run is typically 1-4 minutes and can pass 240 s.

### Pattern (hackathon grade)

1. `POST /campaigns` validates the brief (guardrail G1), writes the campaign to Cosmos, starts `asyncio.create_task(run_campaign(id))`, returns `202 {"id": ...}`.
2. The orchestrator appends events (`agent.started`, `art.partial`, `guardian.verdict`, `copy.ready`, `asset.composed`, `guardrail.blocked`, `done`) to a Cosmos `events` container with a monotonically increasing `seq`, and to an in-memory `asyncio.Queue` per campaign.
3. `GET /campaigns/{id}/events` (SSE) replays from `Last-Event-ID` out of Cosmos, then tails the queue. Sends `: ping` every 15 s. Closes itself after ~200 s with a `retry: 1000` hint so `EventSource` reconnects before the 240 s cap.
4. Large payloads (partial/final images) are **not** pushed as base64 over SSE after the first preview; upload to Blob and send a short-lived **user delegation SAS** URL instead.
5. `api` runs **min 1 / max 1 replica** so in-process tasks are not killed by scale-in and every SSE client hits the replica that owns the job.

```python
from sse_starlette.sse import EventSourceResponse   # pip install sse-starlette

@app.get("/campaigns/{cid}/events")
async def events(cid: str, request: Request):
    last = int(request.headers.get("last-event-id", 0))
    async def gen():
        async for ev in event_stream(cid, after_seq=last, max_seconds=200):
            yield {"id": ev.seq, "event": ev.type, "data": ev.json()}
    return EventSourceResponse(gen(), ping=15, headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
```

### Pattern (pilot grade)

- Move work off the web replica: `api` enqueues to **Azure Storage Queue / Service Bus**; a `worker` container app (KEDA queue scaler) or **ACA Job** (event-driven) runs the campaign; events still go to Cosmos; SSE readers can be any `api` replica. AVM has `avm/res/app/job`.
- Consider **Cosmos change feed** or Azure Web PubSub if fan-out grows.

## 3. Managed identity and RBAC

Use **one user-assigned identity** (`id-jagarupa`) attached to both apps; set `AZURE_CLIENT_ID` so `DefaultAzureCredential` picks it. Disable local auth/keys where possible.

| Target | Role (scope) | Notes |
|---|---|---|
| Foundry / Azure OpenAI (AIServices account) | **Cognitive Services OpenAI User** (or **Foundry User**, formerly Azure AI User) | Chat, vision, image generate/edit. Token scope `https://cognitiveservices.azure.com/.default` |
| Content Safety | **Cognitive Services User** on the Foundry (AIServices) resource or a separate Content Safety resource | Analyze image/text, Prompt Shields |
| Foundry project / agents (if using Agent Service or Foundry IQ from project) | **Foundry User** on the project | Roles were renamed from "Azure AI *" recently |
| Blob Storage | **Storage Blob Data Contributor** (account or container) | Plus **Storage Blob Delegator** to mint user delegation SAS |
| Cosmos DB (NoSQL) | **Cosmos DB Built-in Data Contributor** via `sqlRoleAssignments` (data plane) | ARM "Contributor" does not grant data access; set `disableLocalAuth: true` |
| AI Search | **Search Index Data Reader** (query) / **Search Index Data Contributor** (push index), **Search Service Contributor** (create KB/index at startup) | Set `authOptions` to allow AAD; **Free tier does not support managed identity**, use Basic |
| AI Search -> Foundry | Search service **system identity** gets **Cognitive Services OpenAI User** on Foundry | For vectorizers and agentic retrieval query planning |
| Key Vault | **Key Vault Secrets User** | Only for third-party secrets; RBAC mode vault |
| Container Registry | **AcrPull** | For image pulls by the apps |
| App Insights | Connection string env var (not a secret) or Entra-based ingestion with **Monitoring Metrics Publisher** | |

Local dev: `az login` / `azd auth login`; grant the same roles to your user principal (the templates do this with a `principalId` parameter).

## 4. azd templates worth starting from

| Template | What it gives | Fit |
|---|---|---|
| [Azure-Samples/get-started-with-ai-agents](https://github.com/Azure-Samples/get-started-with-ai-agents) | Foundry project + model (default gpt-5-mini), ACA web app, ACR, Storage, optional AI Search, App Insights/Log Analytics, managed identity, evaluation and red-teaming samples, `azd up` 7-15 min | **Best starting point**; replace its app with our `web` + `api` services, add Cosmos + Key Vault |
| [Azure-Samples/azd-ai-starter-basic](https://github.com/Azure-Samples/azd-ai-starter-basic) (`azd init -t Azure-Samples/ai-foundry-starter-basic`) | Minimal Foundry account/project, model deployments via `AI_PROJECT_DEPLOYMENTS`, ACR, optional Search, monitoring; no app code | Good if we want clean infra and write ACA ourselves |
| [Azure-Samples/openai-chat-app-quickstart](https://github.com/Azure-Samples/openai-chat-app-quickstart) | Python app on ACA with keyless Azure OpenAI, streaming | Reference for keyless streaming patterns |
| `azd ai agent` extension | Publishes Foundry hosted agents | Only if we move agents into Foundry Agent Service (not planned) |

`azure.yaml` sketch:

```yaml
name: jagarupa
services:
  web:
    project: ./web
    language: js
    host: containerapp
    docker: { path: ./Dockerfile }
  api:
    project: ./api
    language: py
    host: containerapp
    docker: { path: ./Dockerfile }
```

## 5. Bicep with Azure Verified Modules (AVM)

Reference modules from the public registry `br/public:avm/...` ([bicep-registry-modules](https://github.com/Azure/bicep-registry-modules)). Pin versions from each module's `version.json`/CHANGELOG.

| Resource | AVM module |
|---|---|
| Foundry account + project (+ deployments) | `avm/ptn/ai-ml/ai-foundry` (pattern) or `avm/res/cognitive-services/account` |
| ACA environment | `avm/res/app/managed-environment` |
| Container apps | `avm/res/app/container-app` (or `avm/ptn/azd/container-app-upsert` / `acr-container-app` for azd-friendly image swaps) |
| ACA job (pilot worker) | `avm/res/app/job` |
| Whole ACA stack for azd | `avm/ptn/azd/container-apps-stack` |
| Monitoring | `avm/ptn/azd/monitoring` (Log Analytics + App Insights + dashboard) |
| ACR | `avm/res/container-registry/registry` |
| Storage | `avm/res/storage/storage-account` |
| Cosmos DB | `avm/res/document-db/database-account` (serverless capability, `sqlRoleAssignments`) |
| AI Search | `avm/res/search/search-service` |
| Key Vault | `avm/res/key-vault/vault` |
| Identity | `avm/res/managed-identity/user-assigned-identity` |

Image model deployments: `Microsoft.CognitiveServices/accounts/deployments` with `sku.name: GlobalStandard`, model `gpt-image-2`; capacity is in the image-per-minute quota units. Deploy image models **serially** (`@batchSize(1)`) to avoid deployment conflicts on the same account.

## 6. Region selection

> Superseded by per-service placement in [21-region-placement.md](21-region-placement.md) (user priority: Indonesia Central > East US/East US 2 > Sweden Central). The table below is kept as evidence.

| Requirement | Sweden Central | East US 2 | West US 3 | Southeast Asia |
|---|---|---|---|---|
| gpt-image-1 / 1-mini / 1.5 / 2 (Global Standard) | yes | yes | yes | **no** |
| gpt-image-2.5 flare / sunburst | not in table yet | not in table yet | not in table yet | no |
| GPT-5.4 / 5.5 / 5.6 (vision critic) | yes | yes | yes | yes |
| AI Search agentic retrieval | yes (also free tier) | yes, but **new services blocked (high demand)** | yes, but **new services blocked** | yes |
| Content Safety harms, Prompt Shields, protected material | yes | yes | yes | yes |
| Groundedness (**PREVIEW**) | **yes** | yes | no | no |
| Container Apps, Cosmos, Blob, Key Vault | yes | yes | yes | yes |

> **Superseded:** per-service placement in [21-region-placement](21-region-placement.md) (user priority: Indonesia Central > East US/East US 2 > Sweden Central).

~~**Proposal: Sweden Central for everything.**~~ Southeast Asia (closest to Indonesia) has no image models; a split (images in Sweden, everything else in SEA) adds latency and wiring for little benefit in 2 days. Latency from Jakarta (~200+ ms RTT) is negligible next to 10-60 s image calls.

Caveat for a real bank pilot: image models are **Global Standard only**, so prompts and images may be processed outside the EU and outside Indonesia. Check OJK data-residency expectations before a pilot with real customer data (JagaRupa should not need customer data at all).

## 7. Cost estimates

Prices: Azure Retail Prices API (Sweden Central, USD, queried 2026-09-29) where shown; others are rounded list prices, **verify in the [pricing calculator](https://azure.microsoft.com/pricing/calculator/)**.

Unit prices used:

| Meter | Price |
|---|---|
| ACA Consumption vCPU active | $0.000024 / vCPU-s ($0.086/h); idle $0.000003 / vCPU-s |
| ACA memory | $0.000003 / GiB-s ($0.011/h) |
| ACA requests | $0.40 / 1M |
| ACA monthly free grant (per subscription) | 180,000 vCPU-s, 360,000 GiB-s, 2M requests |
| AI Search Basic | $0.101 / h (~$74 / month) |
| Agentic retrieval tokens (after free allowance) | $0.022 / 1M (low/minimal), $0.10 / 1M (medium) |
| gpt-image-1-mini output image tokens | $8 / 1M |
| gpt-image-1 output image tokens | $40 / 1M |
| gpt-image-2 / 2.5 | not in Retail API; assume ~$0.05-0.20 per image, measure |
| GPT-4.1-mini (reference text model) | $0.40 in / $1.60 out per 1M |
| Cosmos DB serverless | ~$0.25 per 1M RU + storage (verify) |
| Content Safety S0 | ~$0.75 per 1K images, ~$0.38 per 1K text records (verify); F0 free tier exists |

### 2-day hackathon (about 48 h, single developer, demo traffic)

| Item | Assumption | Est. cost |
|---|---|---|
| ACA `api` 1 vCPU / 2 GiB, always on | 48 h, mostly idle | ~$2 (likely inside free grant) |
| ACA `web` 0.5 vCPU / 1 GiB | 48 h | ~$1 (free grant) |
| ACR Basic | 2 days | ~$0.35 |
| AI Search Basic | 48 h | ~$5 |
| Cosmos DB serverless | low | < $1 |
| Blob Storage (LRS, few GB) | | < $1 |
| Key Vault | few ops | < $0.10 |
| Log Analytics / App Insights | ~1-2 GB ingest | ~$3-6 |
| Image generation | ~300 dev images at ~$0.01-0.04 + ~60 finals at ~$0.10-0.20 | ~$10-20 |
| Chat + vision critic tokens | ~600 calls, images in | ~$3-8 |
| Content Safety | < 2K calls | ~$1 |
| **Total** | | **~$25-45** |

### Monthly pilot (one marketing team)

Assumptions: 200 campaigns/month x 3 channels x avg 2 loops = ~1,200 generated images, plus ~600 final renders at high quality; ~4K critic/copy LLM calls.

| Item | Assumption | Est. cost / month |
|---|---|---|
| ACA `api` 1 vCPU / 2 GiB, min 1 | 730 h | ~$50-70 |
| ACA `web` 0.5 vCPU / 1 GiB, min 1 | 730 h | ~$25-35 |
| ACA `worker` (queue-scaled) | ~50 active h | ~$5 |
| ACR Basic | | ~$5 |
| AI Search Basic (S1 ~ $245 if index/QPS grows) | | ~$74 |
| Agentic retrieval + query planning tokens | | ~$5-15 |
| Cosmos DB serverless | few M RU | ~$5-15 |
| Blob Storage (hot, ~50 GB + ops) | | ~$3-5 |
| Key Vault | | ~$1 |
| Log Analytics / App Insights | 5-10 GB | ~$15-30 |
| Image generation | 1,200 drafts @ ~$0.02-0.05 + 600 finals @ ~$0.10-0.20 | ~$85-180 |
| Chat + vision critic | 4K calls | ~$30-80 |
| Content Safety | ~10K calls | ~$5-10 |
| **Total** | | **~$310-560**, budget **$700** with headroom |

Image generation and always-on replicas dominate. Levers: masked edits instead of regenerations, `medium` quality in loops, scale `web` to zero, cheaper critic model for first pass.

## 8. CI/CD with GitHub Actions

- `azd pipeline config --provider github` creates a service principal / app registration with **OIDC federated credentials**, sets `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`, `AZURE_ENV_NAME`, `AZURE_LOCATION` as repo variables, and scaffolds a workflow. No client secrets. ([azd pipeline config](https://learn.microsoft.com/azure/developer/azure-developer-cli/configure-devops-pipeline))
- The pipeline identity needs **Owner** or **Contributor + User Access Administrator** (role assignments are in Bicep).

```yaml
name: ci
on:
  pull_request:
  push: { branches: [main] }
permissions: { id-token: write, contents: read }
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12" }
      - run: pip install -r api/requirements.txt ruff pytest && ruff check api && pytest api -q
      - uses: actions/setup-node@v4
        with: { node-version: "22" }
      - run: cd web && npm ci && npm run lint && npm run build
      - run: az bicep build --file infra/main.bicep
  deploy:
    if: github.ref == 'refs/heads/main'
    needs: test
    runs-on: ubuntu-latest
    env:
      AZURE_CLIENT_ID: ${{ vars.AZURE_CLIENT_ID }}
      AZURE_TENANT_ID: ${{ vars.AZURE_TENANT_ID }}
      AZURE_SUBSCRIPTION_ID: ${{ vars.AZURE_SUBSCRIPTION_ID }}
      AZURE_ENV_NAME: ${{ vars.AZURE_ENV_NAME }}
      AZURE_LOCATION: ${{ vars.AZURE_LOCATION }}
    steps:
      - uses: actions/checkout@v4
      - uses: Azure/setup-azd@v2
      - run: azd auth login --client-id "$AZURE_CLIENT_ID" --federated-credential-provider github --tenant-id "$AZURE_TENANT_ID"
      - run: azd provision --no-prompt
      - run: azd deploy --no-prompt
```

Hackathon shortcut: deploy from laptop with `azd up`, add the workflow on day 2 if time allows. PRs can run `azd provision --preview` for a what-if.

## Sources

- ACA ingress overview (240 s timeout, protocols): https://learn.microsoft.com/azure/container-apps/ingress-overview
- ACA premium ingress (idle timeout 4-30 min): https://learn.microsoft.com/azure/container-apps/premium-ingress
- Spring Apps to ACA networking (timeout not configurable): https://learn.microsoft.com/azure/spring-apps/migration/migrate-to-azure-container-apps-network
- Region availability for Foundry Models sold by Azure: https://learn.microsoft.com/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability
- Azure AI Search regions list: https://learn.microsoft.com/azure/search/search-region-support
- Agentic retrieval overview (billing, regions): https://learn.microsoft.com/azure/search/agentic-retrieval-overview
- Foundry IQ FAQ: https://learn.microsoft.com/azure/foundry/agents/concepts/foundry-iq-faq
- Content Safety region availability: https://learn.microsoft.com/azure/ai-services/content-safety/region-availability
- Guardrails overview (Foundry role renames): https://learn.microsoft.com/azure/foundry/guardrails/guardrails-overview
- Image generation how-to (Entra auth, roles): https://learn.microsoft.com/azure/foundry/openai/how-to/dall-e
- azd pipeline config: https://learn.microsoft.com/azure/developer/azure-developer-cli/configure-devops-pipeline
- get-started-with-ai-agents: https://github.com/Azure-Samples/get-started-with-ai-agents
- azd-ai-starter-basic: https://github.com/Azure-Samples/azd-ai-starter-basic
- openai-chat-app-quickstart: https://github.com/Azure-Samples/openai-chat-app-quickstart
- Azure Verified Modules (Bicep): https://github.com/Azure/bicep-registry-modules
- Azure Retail Prices API (queried 2026-09-29): https://prices.azure.com/api/retail/prices
- Container Apps pricing: https://azure.microsoft.com/pricing/details/container-apps/
- AI Search pricing: https://azure.microsoft.com/pricing/details/search/
- Cosmos DB pricing: https://azure.microsoft.com/pricing/details/cosmos-db/
- Content Safety pricing: https://azure.microsoft.com/pricing/details/cognitive-services/content-safety/

## Decisions and open questions

- **Decision:** ~~single region Sweden Central for all resources~~ superseded: per-service placement in [21](21-region-placement.md).
- **Decision:** two container apps (`web`, `api`) in one Consumption environment; `api` pinned to 1 replica for the hackathon.
- **Decision:** job + resumable SSE pattern with Cosmos-persisted events; no reliance on a single long HTTP request.
- **Decision:** one user-assigned managed identity, no keys; Key Vault only for third-party secrets.
- **Decision:** start from `get-started-with-ai-agents`, swap in AVM modules for Cosmos, Key Vault, and the second container app.
- **Decision:** AI Search **Basic** (Free tier lacks managed identity support).
- Open: can the hackathon subscription create a Search service and get image quota in Sweden Central on day 0 (capacity can change)?
- Open: do we need premium ingress (longer idle timeout), or is reconnecting SSE enough? Default: reconnecting SSE.
- Open: is Foundry IQ knowledge base creation scripted in a postprovision hook or done by the `api` at startup?
- Open: authentication for the demo UI: ACA built-in auth (Entra) or none behind an obscure URL?
- Open: gpt-image-2 real unit cost to firm up the pilot table.

## Risks

- **240 s ingress cap** silently cuts long SSE streams if the reconnect logic is wrong.
- **Scale-in kills in-process jobs** if `api` max replicas > 1 or min = 0.
- **Capacity:** Search "high demand" regions and image quota can block `azd provision` on day 0; have a fallback region (Poland Central for images, UK South or France Central for Search) ready as parameters.
- **RBAC propagation delay** (minutes) after `azd provision` causes early 403s; add retries on startup.
- **Cosmos data-plane roles** are commonly forgotten (ARM roles do not work), leading to 403s with managed identity.
- **Data residency:** Global Standard image processing for an Indonesian bank pilot.
- **Cost surprises:** gpt-image-2 / 2.5 pricing unmeasured; always-on replicas and Search Basic bill even when idle; remember `azd down` after the event.
- **Preview dependencies** (agentic retrieval features, groundedness, agent guardrails) may change behavior mid-build.
