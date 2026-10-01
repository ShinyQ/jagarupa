# JagaRupa: overall flow diagrams

> **Descoped 2026-09-30:** banking/enterprise removed, see [constitution v2.0.0](../../.specify/memory/constitution.md). Diagram 6 (enterprise tier) and all bank labels are historical and out of scope. Do not implement bank, enterprise-tier or OJK features from this document.

Visual summary of how JagaRupa works end to end. Diagrams are Mermaid (render on GitHub and in VS Code); rendered SVGs are in [diagrams/](diagrams). Source decisions: [99-synthesis](../research/99-synthesis.md), [00-conventions](../deployment/00-conventions.md), [21-region-placement](../research/technical/21-region-placement.md), [22-model-selection](../research/technical/22-model-selection.md), [09-channel-image-specs](../research/business/09-channel-image-specs.md).

| # | Diagram | Question it answers |
|---|---|---|
| 1 | [Big picture](#1-big-picture) | What goes in, what happens, what comes out |
| 2 | [UMKM seller journey](#2-umkm-seller-journey) | What the seller does, screen by screen |
| 3 | [Agent workflow](#3-agent-workflow-campaign-engine) | How the agents, Guardian loop and gates work |
| 4 | [Guardian decision detail](#4-guardian-decision-detail) | How a candidate image passes, gets fixed or escalates |
| 5 | [Run lifecycle](#5-run-lifecycle-request-job-and-resumable-sse) | How the UI talks to the api without the 240 s timeout |
| 6 | [Enterprise tier](#6-enterprise-tier-bank-flow) | How the bank uses the same engine |
| 7 | [Azure topology](#7-azure-topology-and-data-flow) | Which service runs in which region, what leaves Indonesia |
| 8 | [UMKM playbook](#8-umkm-playbook-guidance-and-tanya-aturan-feature-008) | How findings get cited guidance and how "Tanya aturan" answers |

---

## 1. Big picture

```mermaid
%%{init: {"flowchart": {"wrappingWidth": 260}}}%%
flowchart LR
    subgraph IN["Inputs"]
        A1["Seller photos<br/>(products, store, props)"]
        A2["Logo + 5 quick questions"]
        A3["Brief<br/>(form)"]
        A4["Bank brand book PDF<br/>(enterprise tier)"]
    end

    subgraph JR["JagaRupa engine"]
        B1["Smart Asset Library<br/>tag, dedupe, quality score"]
        B2["Brand Kit / Brand book<br/>profile + rubric + rules packs"]
        B3["Agent workflow<br/>Brief > Art Director > Guardian loop<br/>> Copywriter > Composer"]
        B4["Guardrails<br/>Content Safety, Prompt Shields,<br/>Slop Detector, compliance rules"]
    end

    subgraph OUT["Outputs"]
        C1["Channel-ready images<br/>Shopee, TikTok Shop, IG, WA, Google"]
        C2["Captions ID/EN<br/>with required disclaimers"]
        C3["Audit trail + C2PA provenance"]
        C4["Brand health dashboard"]
    end

    A1 --> B1
    A2 --> B2
    A4 --> B2
    A3 --> B3
    B1 --> B3
    B2 --> B3
    B4 -. checks every step .- B3
    B3 --> C1
    B3 --> C2
    B3 --> C3
    B3 --> C4
    C3 --> C4
```

### 1.1 Brand health dashboard sources (feature 013)

The "Brand health dashboard" node is read-only: it recomputes aggregates on request from records the engine already writes, with tenant-prefixed partition queries, and caches them in the api process (300 s per tenant and filter set, 900 s for the operator view; single api replica). Telemetry in App Insights feeds only the operator workbook.

```mermaid
%%{init: {"flowchart": {"wrappingWidth": 260}}}%%
flowchart LR
    subgraph COSMOS["Cosmos DB jr (tenant partitions)"]
        D1["runs<br/>run, guardian_verdict, composed_asset,<br/>image_generation, rule_confirmation"]
        D2["usage_ledger<br/>credits and usage entries"]
        D3["approvals<br/>seller approvals (assets made)"]
        D4["audit<br/>refusals (rules.precheck_refused),<br/>safety blocks"]
        D5["tenants, partition _platform<br/>eval_summary (016, eval-summary.v1)"]
    end
    CFG["services/api/config<br/>health_metrics, value_model, ops_budget"]
    API["api slice health<br/>GET /api/v1/brand-health/* (seller)<br/>GET /api/v1/ops/brand-health/* (operator)"]
    D1 --> API
    D2 --> API
    D3 --> API
    D4 --> API
    D5 --> API
    CFG --> API
    API --> H1["Seller home card<br/>credits, assets made,<br/>X dari Y aset lolos, money saved"]
    API --> H2["/app/health Kesehatan Brand<br/>rules drill-down, eval tile,<br/>CSV / Excel / PDF export (browser)"]
    API --> H3["/ops/health (MII operators only)<br/>cross-tenant aggregates, engine quota,<br/>month-to-date cost vs budget"]
    AI[("appi-jr-dev<br/>jagarupa.*, image.*, gen_ai.* spans")] --> WB["Workbook wb-jr-dev<br/>TimeRange, Tenant, Engine"]
    H3 -. OPS_WORKBOOK_URL .-> WB
```

Sellers see only their own tenant (demo sessions read only). Operators are listed in `PLATFORM_OPS_ALLOWLIST` (checked by the web at Entra ID sign-in and again by the api on every `/api/v1/ops/*` call) and only ever see aggregates without content fields. Exports and operator views write audit entries (`health.exported`, `health.ops_viewed`, `health.ops_refused`).

---

## 2. UMKM seller journey

```mermaid
%%{init: {"flowchart": {"wrappingWidth": 260}}}%%
flowchart TD
    S0(["Seller opens JagaRupa PWA on phone"]) --> S1["Upload logo + 3 to 20 photos"]
    S1 --> S2["Library ingest<br/>auto-categorize, SKU clusters,<br/>dedupe, blur/light score"]
    S2 --> S2a{"Photo quality OK?"}
    S2a -- "No" --> S2b["Bahasa retake tip<br/>(e.g. 'foto ulang dekat jendela')"] --> S1
    S2a -- "Yes" --> S3["Auto Brand Kit<br/>palette (code), fonts, tone,<br/>photo style, do/don't"]
    S3 --> S4{"Seller confirms kit card?"}
    S4 -- "Edit" --> S3
    S4 -- "OK" --> S5["Create campaign<br/>brief (form), SKU,<br/>channels, image engine (default gpt-image-2),<br/>estimated cost in IDR"]
    S5 --> S6["Live run timeline (SSE)<br/>agents, partial images, Guardian findings"]
    S6 --> S7["Pick 1 of 4 + reason chips"]
    S7 --> S8{"Approve?"}
    S8 -- "Revise" --> S5
    S8 -- "Approve" --> S9["Export listing pack per channel pack<br/>marketplace main (no overlay), gallery,<br/>IG 4:5, WA Status 9:16"]
    S9 --> S10(["Share to WhatsApp / upload to marketplace"])
    S9 --> S11[("Asset saved to library<br/>+ audit record")]
```

Library ingest (feature 003) runs as run kind `library_ingest` (0 credits) on the shared run lifecycle: per asset normalize, Content Safety screen, code metrics, `chat` verbalization, Vision and `embed` vectors, rembg cutout for products, quality band with Bahasa retake tips and dedupe; then SKU clustering and push indexing into `assets-idx` with the tenant filter always injected.

Auto Brand Kit (feature 004) runs as run kind `brand_kit` (0 credits, 1 active and 5 per 24 h per tenant). It starts automatically after the first successful library ingest (`followUpRunId`) or from the setup screen: code logo cleanup and palette in parallel with one photo analysis call, then one kit synthesis call, a code validator and the UMKM rubric, then preset previews. The kit card fills live through `brandkit.section_ready` events. Confirming creates an immutable version (rollback creates a new version with old content) and renders `brandbook.{id,en}.md` into the `brandkits` container; campaign runs pin `{brandId, kitVersion, regulatedRevision}`.

Food delivery channels (ShopeeFood, GoFood, GrabFood) skip generation: only crop and light correction of the seller's real photo ([09](../research/business/09-channel-image-specs.md)).

---

## 3. Agent workflow (campaign engine)

```mermaid
%%{init: {"flowchart": {"wrappingWidth": 260}}}%%
flowchart TD
    R0(["POST /api/runs<br/>brief + tenant + engine"]) --> G1["G1 input gate<br/>Prompt Shields, text moderation,<br/>blocklists jr-id-terms, jr-brand-banned"]
    G1 -- "blocked" --> X1(["Refuse with Bahasa reason"])
    G1 -- "ok" --> Q["Credits check + fair queue<br/>background job, returns 202"]
    Q --> BR["Brief agent<br/>gpt-6-luna xhigh<br/>structured brief JSON"]
    BR --> BK["Brand Knowledge<br/>UMKM: Brand Kit from Cosmos<br/>Bank: Foundry IQ kb-brand (kb-model)"]
    BK --> LIB["Pick references via MCP<br/>find_similar, product cutouts,<br/>store/props from library"]
    LIB --> AD["Art Director<br/>shot spec: angle, lens, light,<br/>props, negative space for text"]
    AD --> CAP{"Engine capabilities?<br/>ImageProvider.capabilities()"}
    CAP -- "edit + refs" --> IMG1["Edit with reference images<br/>scene only"]
    CAP -- "generate only" --> IMG2["Generate scene"]
    IMG1 --> SEG["Composite-back<br/>paste original product pixels<br/>(rembg / BiRefNet cutout)"]
    IMG2 --> SEG
    SEG --> SAFE{"Engine has built-in filter?"}
    SAFE -- "no (FLUX)" --> CS["Content Safety image analysis<br/>mandatory"]
    SAFE -- "yes" --> GU
    CS --> GU["Brand Guardian + Slop Detector<br/>see diagram 4"]
    GU -- "fail, loops left<br/>(max 2 UMKM, 3 bank)" --> AD
    GU -- "fix in post" --> CO
    GU -- "pass" --> CW["Copywriter<br/>gpt-6-luna xhigh<br/>Bahasa first, EN optional,<br/>banned phrases, disclaimers"]
    GU -- "fail, no loops left" --> BEST["Return best candidate<br/>with violations flagged"]
    CW --> CO["Composer (Pillow)<br/>exact text, logo, halal mark if certified,<br/>legal footer, LUT + grain,<br/>crop per channel pack, JPEG fit"]
    BEST --> CO
    CO --> FG["Final gate<br/>contrast, OCR text diff,<br/>CH-xxx channel checks,<br/>C2PA re-sign, keep AI metadata"]
    FG --> SV["save_asset via MCP<br/>Blob + Cosmos + AI Search index"]
    SV --> HA(["Human approval<br/>seller (010)"])
```

Feature 006 implementation note: after composite-back the engine renders N quota-aware drafts (default 4, low quality), emits `pick.requested` and waits up to 10 minutes for the seller's pick 1 of N (auto-pick of the default-preset candidate at expiry, skipped when N = 1); only the picked draft is refined at final quality and enters the Guardian loop (cap 2 for every tenant). Channels marked `real_photo_only` or `cutout_on_white` skip image, pick and loop.

Every model call passes the `jr-guardrail` deployment filter (G2). Tool and MCP outputs pass G3 middleware (schema validation + Prompt Shields for indirect injection). Details: [13-guardrails-and-safety](../research/technical/13-guardrails-and-safety.md).

---

## 4. Guardian decision detail

Cheapest checks first; the expensive judge runs only when needed ([20-anti-ai-slop](../research/technical/20-anti-ai-slop.md), [22-model-selection](../research/technical/22-model-selection.md)).

```mermaid
%%{init: {"flowchart": {"wrappingWidth": 260}}}%%
flowchart TD
    C0(["Candidate image + brief + rubric + rules packs"]) --> C1["Code checks (fast, deterministic)<br/>palette CIEDE2000, saturation,<br/>OCR gibberish (Vision Read),<br/>product fidelity pHash/embedding,<br/>sameness, composition"]
    C1 -- "regenerate gate fails<br/>(stray text in base image)" --> F["FAIL + fix instructions"]
    C1 --> C2["Text checks<br/>claims (BPOM, halal, OJK),<br/>banned phrases, disclaimer present"]
    C2 --> C3["Vision first pass<br/>chat = gpt-6-luna, effort xhigh<br/>JSON rubric score + findings"]
    C3 --> D1{"Brand score vs rubric pass (75)<br/>slop score vs 75"}
    D1 -- "clear pass" --> P["PASS"]
    D1 -- "clear fail" --> F
    D1 -- "borderline (within 8 pts)<br/>or vision gate failed" --> C4["Final verdict<br/>vision-judge = gpt-6-sol, effort high"]
    C4 -- "pass" --> P
    C4 -- "fail" --> F
    F --> D2{"Fixable in post?<br/>(color, grain, crop, footer)"}
    D2 -- "yes" --> POST["Route to Composer fix<br/>(does not use a loop)"]
    D2 -- "no" --> LOOP["Back to Art Director<br/>with rule ids + fix hints"]
```

Escalation is fixed to borderline (feature 007, constitution v2.0.0): the final judge runs only when the brand or slop score is within `JUDGE_BORDERLINE_MARGIN` (8, overridable in `config/guardian_calibration.yaml`) of its pass mark or a vision-decided hard gate failed. Post-fixable hard gate failures (product fidelity `SLP-G02`, route `post`) do not short-circuit: the image still goes to the vision phase and the fix goes to the Composer without using a loop. At the final gate, open post findings trigger at most one re-compose. Sol never runs above `high`; Astra is not used.

Feature 008 note: the text checks come from the run's pinned rules packs (`RulesHook.text_checks` on the OCR text at `in_loop` and `final`; at `final` every required disclaimer and the registration text must be readable under the disclaimer's OCR profile), and the pack vision rules (`RulesHook.vision_rules`: rule ids, severities, English instructions, official halal mark reference) are added to the 007 first-pass and final-judge prompts. Generation constraints from the packs (for example "no halal logo") go into the Art Director shot spec.

---

## 5. Run lifecycle: request, job and resumable SSE

Container Apps ingress cuts HTTP requests at 240 s, so runs are background jobs with a reconnectable event stream ([12](../research/technical/12-agent-framework-and-service.md), [17](../research/technical/17-platform-and-deploy.md)).

```mermaid
sequenceDiagram
    autonumber
    actor U as Seller (PWA)
    participant W as web (Next.js)
    participant A as api (FastAPI)
    participant J as Workflow job (Agent Framework)
    participant E as Cosmos events
    participant F as Foundry (East US 2)

    U->>W: Create campaign (brief, engine)
    W->>A: POST /api/runs
    A->>J: start background job
    A-->>W: 202 {runId}
    W->>A: GET /api/runs/{runId}/events (SSE)
    loop each agent step
        J->>F: model / image call
        F-->>J: result
        J->>E: append event (seq n)
        A-->>W: event n (agent, partial image, Guardian finding)
    end
    Note over W,A: stream closes at about 200 s or network drops
    W->>A: reconnect with Last-Event-ID = n
    A->>E: read events after n
    A-->>W: replay missed events, continue live
    J->>E: run.completed
    A-->>W: final assets + audit link
```

### 5a. Campaign planner (feature 014)

A plan is a set of drafts (moment x product) confirmed with a total estimate; nothing is reserved at
confirmation. The in-process dispatcher admits due items one at a time through the normal 006
admission on behalf of the plan owner, so credits, the fair queue and the image rate limits apply
unchanged. Progress reuses the run events SSE; each item still needs its own seller approval.

```mermaid
sequenceDiagram
    autonumber
    actor U as Seller (PWA)
    participant W as web (Server Actions)
    participant A as api planner slice
    participant D as PlanDispatcher (60 s tick)
    participant R as 001 RunService + 006 admission
    participant C as Cosmos runs (campaign_plan)

    U->>W: pick moments, products, channels, look
    W->>A: POST /planner/plans (draft, briefs with candidateCount 1)
    W->>A: POST estimate, precheck, confirm (estimateKey, If-Match)
    A->>C: plan active, items scheduled, nextDueAt
    loop every tick or run end
        D->>C: due plans (nextDueAt <= now)
        D->>D: skip busy tenants, global cap 1, owner membership re-check
        D->>C: claim item (etag)
        D->>R: start_linked(owner ctx, brief, plan link)
        R-->>D: runId (credits reserved per item)
        R->>A: terminal callback: item ready, retry once or needs_attention
    end
    U->>W: review each item (010 approval), series check advice
```
**Eval runs and trace links (feature 016).** Golden-set eval runs use this same lifecycle: an in-process eval runner in the api admits real campaign runs for the platform tenant `t-jr-eval` at background priority (one at a time, never ahead of a waiting seller run), picks the top candidate and scores the final asset with an independent judge; results roll up into the published eval summary. Admission records the run `traceId` (W3C trace id carried from the web through `internalFetch`), so every run, live or eval, links to its end-to-end trace: sellers see a short "Kode jejak", allowlisted operators open `/ops/traces/<runId>`. Eval spans carry `jagarupa.eval_run` and are excluded from live alerts.

---

## 6. Enterprise tier (bank flow)

```mermaid
%%{init: {"flowchart": {"wrappingWidth": 260}}}%%
flowchart LR
    subgraph ON["Onboarding (once)"]
        E1["Brand book PDF"] --> E2["Blob brandbooks"] --> E3["Foundry IQ knowledge source<br/>ks-brandbooks"] --> E4["Knowledge base kb-brand<br/>(kb-model gpt-5.6-luna)"]
        E5["Curated rubric YAML<br/>+ OJK / LPS rules pack"]
    end

    subgraph ASK["Ask the brand book"]
        Q1["Marketer question"] --> Q2["Foundry prompt agent<br/>jr-brand-agent"] --> Q3["KB as MCP tool<br/>jr-kb-brand-mcp"] --> Q4["Answer with citations"]
    end

    subgraph RUN["Campaign (same engine)"]
        R1["Brief, e.g. QRIS promo<br/>featuring a UMKM merchant"] --> R2["Agent workflow<br/>(diagram 3)"] --> R3["Guardian: Sol high every run<br/>exact OJK text: 'berizin dan diawasi<br/>oleh Otoritas Jasa Keuangan'"]
        R3 --> R4["Seller approval<br/>(010 state machine)"] --> R5["Audit export"]
    end

    E4 --> Q3
    E4 --> R2
    E5 --> R3
```

The bank also distributes JagaRupa to its UMKM/KUR borrowers (B2B2C), so both tiers share tenants, engine and dashboard.

---

## 7. Azure topology and data flow

Per-service placement approved by the user: Indonesia Central first, then East US / East US 2, then Sweden Central ([21](../research/technical/21-region-placement.md)).

```mermaid
%%{init: {"flowchart": {"wrappingWidth": 260, "nodeSpacing": 40, "rankSpacing": 70}}}%%
flowchart LR
    USER(["Users in Indonesia<br/>phone PWA / desktop"])

    subgraph IDC["Indonesia Central: app + data (tier 1)"]
        direction TB
        WEB["ca-jr-web<br/>Next.js"]
        API["ca-jr-api<br/>FastAPI + Agent Framework + segmenter"]
        MCP["ca-jr-mcp<br/>MCP server, x-api-key"]
        DATA[("cosmos-jr, stjr<br/>tenants, brands, assets, runs, events, audit<br/>originals, library, cutouts, raw-generations")]
        OPS["kv-jr, appi-jr, log-jr, crjr"]
        WEB --> API
        API -- "x-api-key + tenant context token (workflow)" --> MCP
        MCP -- "internal tool hop: POST /internal/v1/tools/{tool}<br/>id-jr-mcp token" --> API
        API --> DATA
        API -.-> OPS
    end

    subgraph US["United States (tier 2)"]
        direction TB
        subgraph EUS2["East US 2: Foundry"]
            FDY["ai-jr-eus2 + proj-jr<br/>chat gpt-6-luna (xhigh), vision-judge gpt-6-sol (high),<br/>kb-model gpt-5.6-luna, embed,<br/>image engines: image-gpt2 (default), flare, flux<br/>jr-guardrail, Content Safety, evaluations"]
            AGT["jr-brand-agent<br/>(Ask the brand book)"]
        end
        subgraph EUS["East US: Vision"]
            VIS["ai-jr-eus<br/>multimodal embeddings, Read OCR,<br/>optional image-mai (preview)"]
        end
    end

    subgraph SWC["Sweden Central: Search (tier 3)"]
        SRCH["srch-jr<br/>assets-idx, semantic ranker,<br/>Foundry IQ kb-brand"]
    end

    USER --> WEB
    API -- "prompts, photos, images" --> FDY
    API -- "pixels for embeddings, OCR" --> VIS
    API -- "queries, index docs" --> SRCH
    AGT -- "MCP over HTTPS, tenant key (connection)" --> MCP
    SRCH -- "KB model, vectorizer" --> FDY
    SRCH -. "reads brand books" .-> DATA
```

**MCP caller classes (feature 011).** `ca-jr-mcp` is a thin facade with no data roles:

| Caller class | Who | Credential | Tenant from | Tools |
|---|---|---|---|---|
| `workflow` | the api campaign workflow (save step, style memory) | workflow key `mcp-api-key` plus header `X-JR-Tenant-Context` (ES256 token signed by the api with Key Vault key `mcp-tenant-context-signer`, 5 minutes) | the token | all four (`find_similar_assets`, `list_campaigns`, `validate_channel_spec`, `save_asset`) |
| `connection` | Foundry connection `jr-mcp` on `jr-playbook-agent` (tool `jagarupa_campaigns`, approval `always`, denied by the 008 in-app client) | per-tenant key `mcp-key-<tenantId>` (only `t-umkm-busari` is placed in a connection) | the key mapping | the three read tools |

Every tool call then takes the internal tool hop: the MCP server calls `POST {INTERNAL_API_URL}/internal/v1/tools/{tool}` over the Container Apps internal network with an Entra token of `id-jr-mcp` (accepted only from `API_TOOL_CALLER_OIDS`) and `X-JR-Tool-Tenant`, `X-JR-Tool-Caller-Class`, forwarding `X-JR-Tenant-Context` for workflow calls, and the api runs the same tenant-scoped services as the seller app (Search, Cosmos, Blob). If MCP is unavailable the workflow calls those services in process (`jagarupa.mcp.fallback=true`, alert A18).
What stays in Indonesia: originals, final assets, Cosmos records, logs. What leaves: prompts and images processed by models (East US 2, Global Standard), pixels for embeddings and OCR (East US), index content in Sweden Central. A pilot needs UU PDP consent text and should switch text models to Data Zone US ([11-security-hardening-for-pilot](../deployment/11-security-hardening-for-pilot.md)).

---

## 8. UMKM playbook: guidance and "Tanya aturan" (feature 008)

The shared UMKM playbook (six Markdown files in `infra/data/playbook/umkm/`, headings tagged with pack rule ids, platform content only) is uploaded by post-provision step `55-umkm-playbook` to Blob `playbooks/umkm/` and indexed by the Foundry IQ knowledge source `ks-playbooks` into `kb-umkm-playbook`. Guidance is advisory: it never creates, clears or changes a finding, severity or verdict.

```mermaid
%%{init: {"flowchart": {"wrappingWidth": 240}}}%%
flowchart TD
    subgraph RUN["Run: copy, in-loop and final checks"]
        F["Rule findings<br/>(pack rule ids)"] --> PG["PlaybookRetriever.guidance_for_findings<br/>1 retrieve, effort minimal, at most 5 rule ids<br/>24 h cache per (ruleId, playbookVersion)"]
        PG --> G3A["G3 screening<br/>Prompt Shields documents"]
        G3A --> CIT["Up to 3 citations per rule id<br/>tag filter + resolved-set filter"]
        CIT --> CW["Copywriter rewrite<br/>(passages as delimited documents)"]
        CIT --> REP["Guardian report and finding cards<br/>'Panduan JagaRupa' chips"]
        PG -. "KB down or 10 s timeout" .-> DEG["status degraded<br/>'Panduan aturan tidak tersedia'<br/>same findings and verdict"]
    end

    subgraph ASK["Tanya aturan (seller panel)"]
        Q(["Question 1 to 1,000 chars<br/>+ last 6 turns kept in the tab"]) --> BFF["BFF route app/api/v1/playbook/ask<br/>(transport-only stream)"]
        BFF --> ADM["POST /api/v1/playbook/ask<br/>rate limits 10/user/min, 200/tenant/h<br/>G1 input gate"]
        ADM --> AG["jr-playbook-agent (chat, or kb-model)<br/>Responses stream, store=false"]
        AG -- "MCP knowledge_base_retrieve<br/>via jr-kb-playbook-mcp" --> KB[("kb-umkm-playbook")]
        AG -- "approval request for any other tool<br/>(011 jagarupa_campaigns)" --> REF["api answers approve=false<br/>before the tool runs; ask.tool refused"]
        AG --> MAP["Stream map: [ref:N] to {{cite:N}},<br/>ask.citation after G3, uncited flag"]
        AG -. "fails before first token" .-> DIR["Direct mode: retrieve low (ga_minimal fallback),<br/>G3, chat completion or extractive answer"]
        DIR --> MAP
        MAP --> OUT(["SSE playbook-ask-event.v1<br/>90 s cap, not stored"])
    end

    PG --> KB
    DIR --> KB
```

Nothing of the question or answer is stored: telemetry `jr.playbook.ask` and `jr.playbook.retrieve` carry ids, enums and counts only, and the usage ledger gets a `playbook_usage` entry with 0 credits. Queries carry rule ids or the seller's own question, never tenant ids.

Approval states and transitions are frozen in `contracts/approval/approval-state-machine.v1.json` (feature 010, single seller-confirm policy; the enterprise workflow was removed by the 2026-09-30 descope).
