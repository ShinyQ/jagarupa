# 22. Model selection: GPT-6 for text and vision, user-selectable image engine

> Scope: apply the user decision of 2026-09-29 (1) GPT-6 family for every chat, reasoning and vision role and (2) the image model becomes a user-selectable option. Verify GPT-6 on Microsoft Foundry (names, versions, lifecycle, access, features, deployment types, regions, quota, price), map roles to variants, recompute cost per run, catalog every image model deployable today, design the selectable "Image engine" with a provider abstraction, and list the exact changes to [00-conventions](../../deployment/00-conventions.md) and the deployment docs. Researched 2026-09-29 against Microsoft Learn (fetched that day) and the Azure Retail Prices API (queried that day, `serviceName eq 'Foundry Models'`, `armRegionName eq 'eastus2'`). Flags: **PREVIEW**, **ACCESS** (registration or quota request), **UNVERIFIED** (not confirmed on Learn or by a price meter), **ESTIMATE**.

## TL;DR

- **GPT-6 is on Foundry and in East US 2.** Three models ship under codenames, not `gpt-6` / `gpt-6-mini`: `gpt-6-astra` (2026-09-03, excluded by user decision), **`gpt-6-sol` (2026-09-22)**, **`gpt-6-luna` (2026-09-22)**. All three: text + image input, text output, structured outputs, reasoning effort (`none` to `max`), verbosity, Chat Completions and Responses API, tools, 1,050,000-token context (922K in / 128K out). No access form for any of them; Astra may need a quota request below quota Tier 5 (irrelevant: excluded by user decision). ([models sold by Azure, GPT-6](https://learn.microsoft.com/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure#gpt-6), [reasoning models](https://learn.microsoft.com/azure/foundry/openai/how-to/reasoning#availability))
- **Regions:** Global Standard in `eastus2`, `eastus` and `swedencentral` for all three. Data Zone Standard US in `eastus2` / `eastus` for all three; Data Zone EU in `swedencentral` for Luna and Sol only (no Astra; Astra is excluded by user decision). **No Regional Standard** anywhere for our regions. **Nothing in `indonesiacentral`** (no Foundry there at all, see [21](21-region-placement.md)). **No placement change needed:** keep `locationAi = eastus2`. ([region availability](https://learn.microsoft.com/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability))
- **Prices (Retail API, Global Standard, short context, per 1M tokens in / out):** Luna **0.10 / 0.50**, Sol **2.00 / 10.00** (Astra 10.00 / 50.00, excluded by user decision). Data Zone is +10%. Long-context requests (input above a threshold, 272K per third-party pages, **UNVERIFIED** on Learn) cost 2x input and 1.5x output.
- **Role mapping (user decision 2026-09-29, source of truth [00 Model deployments](../../deployment/00-conventions.md#model-deployments)):** `chat` = **`gpt-6-luna` at `xhigh`** on every call (Brief, Copywriter, captions, Brand Kit, Guardian and Slop Detector *first pass*), `vision-judge` = **`gpt-6-sol` at `high`** (final Brand Guardian verdict, Slop Detector escalation, eval judge), `chat-fallback` = **`gpt-6-sol` at `high`** (own TPM allocation). The ceiling is Sol at `high`: never `max`, never `xhigh` on Sol. `gpt-6-astra` is **excluded by user decision** (too pricey): no `judge-premium` deployment.
- **Blocker found: Foundry IQ knowledge bases do not list GPT-6 as a supported KB model** (latest list stops at `gpt-5.6-sol/-terra/-luna`, Search API `2026-08-01-preview`). The KB model therefore stays outside GPT-6: new deployment **`kb-model` = `gpt-5.6-luna`**. ([create a knowledge base, supported models](https://learn.microsoft.com/azure/search/agentic-retrieval-how-to-create-knowledge-base))
- **Cost per UMKM run (ESTIMATE, reasoning tokens bill as output, about 3K reasoning tokens per call assumed and UNVERIFIED):** about **USD 0.192** (IDR 3,440) with `gpt-image-2` and a Sol final verdict on every run (was 0.148 at `low`/`medium` effort); **about 0.173** with the UMKM iteration cap of 2. Text, vision and platform rise from 0.035 to about **0.079** per run.
- **Recommended default to hold the USD 0.14 target:** UMKM tier uses `JUDGE_ESCALATION_MODE=borderline` (Sol `high` only when the Luna `xhigh` first pass is within `JUDGE_BORDERLINE_MARGIN`, for example 8 rubric points, of the threshold or fails a hard gate; assume 30% of runs): **about USD 0.141** (IDR 2,520) with cap 2. Bank / enterprise tier uses `always` (Sol `high` final verdict on every run).
- **Image engine options for the hackathon:** default **`gpt-image-2`** (GA, all features we use), plus **`gpt-image-2.5-flare`** ("Cepat", GA, region **UNVERIFIED**), **`FLUX.2-pro`** ("Gaya alternatif", GA, multi-reference, no built-in content filter) and **`MAI-Image-2.6-Flash`** ("Eksperimental", **PREVIEW**, East US only, separate resource `ai-jr-eus-*`). Enterprise tier can add `gpt-image-2.5-sunburst`. `gpt-image-1.5` and `gpt-image-1-mini` stay optional because the image how-to still lists them as limited access preview (ACCESS) and 1.5 retires 2026-12-16.
- New finding versus [10](10-foundry-image-models.md): `gpt-image-2`, `gpt-image-2.5-*`, `gpt-image-1.5` and MAI-Image prices are **now in the Retail Prices API**, and **FLUX outputs carry Content Credentials** (Learn provenance table). `gpt-image-2.5-*` and `MAI-Image-2.6*` are **not** in that provenance table (**UNVERIFIED**).

## 1. GPT-6 on Microsoft Foundry

### 1.1 Models, versions, lifecycle, access

| Model ID | Version | Lifecycle | Access | Retirement | Positioning (from Learn signals) |
|---|---|---|---|---|---|
| `gpt-6-astra` (**Excluded by user decision** 2026-09-29, too pricey; catalog fact only) | 2026-09-03 | GA (listed as **NEW**, not marked preview) | No registration. **Quota request required depending on quota tier; Tier 5 and 6 have quota by default** (ACCESS) | Not yet in the retirement schedule (**UNVERIFIED**) | Top tier: highest price, lowest throughput (PTU latency target 99% > 40 TPS, 600 input TPM per PTU). "May apply enhanced safety controls when safety systems identify elevated risk" (classifier thresholds changed at inference, system safety instructions added) |
| `gpt-6-sol` | 2026-09-22 | GA (not marked preview) | No registration, no quota caveat on the reasoning page | Not yet listed (**UNVERIFIED**) | Balanced: 5x cheaper than Astra (excluded by user decision), 99% > 80 TPS, supports priority processing and Global / Data Zone / Regional provisioned |
| `gpt-6-luna` | 2026-09-22 | GA (not marked preview) | No registration | Not yet listed (**UNVERIFIED**) | Cheapest: 20x cheaper than Sol; no provisioned offer; training data to May 2026 |

Sources: [models sold by Azure, GPT-6](https://learn.microsoft.com/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure#gpt-6), [reasoning availability](https://learn.microsoft.com/azure/foundry/openai/how-to/reasoning#availability), [retirement schedule](https://learn.microsoft.com/azure/foundry/openai/concepts/model-retirement-schedule), [PTU sizing](https://learn.microsoft.com/azure/foundry/openai/how-to/provisioned-throughput-sizing#deployment-parameters-and-throughput-values-by-model). The "Model highlights" table on the models page lists only `gpt-6-astra` (excluded by user decision) under GPT-6 while the capability tables list all three: docs are one week old and still settling.

### 1.2 Features (identical across the three)

| Feature | Value | Notes for JagaRupa |
|---|---|---|
| Context window | 1,050,000 tokens (max input 922,000, max output 128,000); input and output share the budget | Far above our needs (runs use under 10K per call) |
| Input / output | Text and images in, text out | Vision judge works on all three; Luna can do a cheap first pass |
| Structured outputs | Yes | Guardian verdict JSON, Brief schema, Brand Kit schema |
| Reasoning effort | Supported values for GPT-6: `none`, `low`, `medium`, `high`, `xhigh`, `max` (`max` only with the Responses API; `minimal` is GPT-5-only). Default effort for GPT-6 is **UNVERIFIED**: always set it explicitly | User policy: `xhigh` on every Luna call, `high` on Sol (ceiling); never `max`, never `xhigh` on Sol |
| `reasoning.mode` | `standard` (default) or `pro` (Responses API; more work, more tokens) | Do not use `pro` |
| `reasoning.context` | GPT-6 defaults to `all_turns` | Keep default |
| Verbosity | Yes | `low` for captions |
| Sampling params | `temperature`, `top_p`, `logprobs` supported on all three per the GPT-6 feature table; the "unsupported parameters" note says only Astra (excluded by user decision) among reasoning models accepts them. **Conflict**: do not send `temperature` to Sol or Luna until tested | Keep prompts deterministic via schema, not temperature |
| Tools | Functions, parallel tool calls, computer use, multi-agent orchestration (**PREVIEW**) | MCP / function tools in Agent Framework |
| Prompt caching | Sol (and Astra, excluded by user decision) support explicit cache breakpoints | Put brand kit + policy at the start of the prompt for cached-input pricing (Sol cached input 0.20 per 1M) |
| APIs | Chat Completions, Responses | Agent Framework uses Responses |

Source: [reasoning, API and feature support](https://learn.microsoft.com/azure/foundry/openai/how-to/reasoning#api-and-feature-support).

### 1.3 Region and deployment type availability

| Deployment type | indonesiacentral | eastus | eastus2 | swedencentral |
|---|---|---|---|---|
| Global Standard (Astra excluded by user decision, Sol, Luna) | **N** | Y / Y / Y | **Y / Y / Y** | Y / Y / Y |
| Data Zone Standard (Astra excluded by user decision, Sol, Luna) | **N** | Y / Y / Y (US) | **Y / Y / Y** (US) | **N** / Y / Y (EU) |
| Regional Standard | **N** | N | N | N |
| Global Provisioned (Astra excluded by user decision, Sol) | **N** | Y / Y | Y / Y | Y / Y |
| Data Zone Provisioned US (Astra excluded by user decision, Sol) | **N** | Y / Y | Y / Y | not listed |
| Regional Provisioned (Sol) | **N** | N | N | N (only `uaenorth`) |
| Priority processing (Sol, Global) | **N** | Y | Y | Y |

Source: [region availability](https://learn.microsoft.com/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability) (Global Standard, Data Zone Standard, Standard/Regional and provisioned tables), [priority processing](https://learn.microsoft.com/azure/foundry/openai/concepts/priority-processing#priority-processing-availability-by-deployment-type). Astra columns are catalog facts only (Astra is excluded by user decision). Data Zone **APAC** exists but lists only GPT-5.x (no GPT-6), and not for any of our four regions.

**Verdict:** GPT-6 (all three) is available in `eastus2` as Global Standard and Data Zone Standard (US). The approved placement in [21](21-region-placement.md) stays: Foundry models in `eastus2`. No fallback region is needed for GPT-6. `indonesiacentral` still has no Foundry offering; re-check quarterly as 21 already says. For a pilot that wants EU processing, Sweden Central Data Zone EU has Sol and Luna (Astra is absent there and excluded by user decision anyway).

### 1.4 Default quota (Global Standard / Data Zone Standard, per model, per subscription and region)

| Quota tier | Global Standard RPM / TPM | Data Zone Standard RPM / TPM |
|---|---|---|
| Tier 1 | 1,000 / 1,000,000 | 333 / 333,000 |
| Tier 2 | 2,000 / 2,000,000 | 667 / 667,000 |
| Tier 3 | 4,000 / 4,000,000 | 1,333 / 1,333,000 |
| Tier 4 | 7,000 / 7,000,000 | 2,333 / 2,333,000 |
| Tier 5 | 10,000 / 10,000,000 | 3,333 / 3,333,000 |
| Tier 6 | 15,000 / 15,000,000 | 5,000 / 5,000,000 |

Same numbers for Sol and Luna (and Astra, excluded by user decision) ([quotas and limits, quota tiers](https://learn.microsoft.com/azure/foundry/openai/quotas-limits#quota-tiers)). **Conflict:** the quota table shows Tier 1 to 4 allocations for Astra, while the models page says "some quota tiers require quota requests for the GPT-6 family" and the reasoning page attaches that caveat to Astra only. Treat Sol and Luna as deployable on day 0; Astra would be ACCESS but is excluded by user decision. Even Tier 1 (1M TPM) is about 100x what a demo needs (a run uses under 60K tokens).

### 1.5 Pricing (USD per 1M tokens, Standard pay-as-you-go, Retail Prices API, eastus2, 2026-09-29)

| Meter | Luna Global | Luna DZ | Sol Global | Sol DZ | Astra Global (excluded by user decision) | Astra DZ (excluded by user decision) |
|---|---|---|---|---|---|---|
| Short-context input | **0.10** | 0.11 | **2.00** | 2.20 | **10.00** | 11.00 |
| Short-context cached input | 0.01 | 0.011 | 0.20 | 0.22 | 1.00 | 1.10 |
| Short-context cache write | 0.125 | 0.1375 | 2.50 | 2.75 | 12.50 | 13.75 |
| Short-context output | **0.50** | 0.55 | **10.00** | 11.00 | **50.00** | 55.00 |
| Long-context input / output | 0.20 / 0.75 | 0.22 / 0.825 | 4.00 / 15.00 | 4.40 / 16.50 | 20.00 / 75.00 | 22.00 / 82.50 |
| Priority processing (short in / out) | none | none | 4.00 / 20.00 | 4.40 / 22.00 | none | none |

- Meters: product "Azure OpenAI GPT6", e.g. `6-sol ShortCo Inp Std Gl 1M Tokens`. Sol (and Astra, excluded by user decision) short-context prices match the Learn PTU sizing page exactly ([normalized token pricing](https://learn.microsoft.com/azure/foundry/openai/how-to/provisioned-throughput-sizing)). Luna appears only in the Retail API.
- The short/long threshold is on the [pricing page](https://azure.microsoft.com/pricing/details/azure-openai/); Learn only says "the number of input tokens in an individual request determines the category". Third-party pages cite 272K (**UNVERIFIED**). Irrelevant for us: every call is short context.
- Reasoning tokens bill as output. With the user effort policy (Luna `xhigh`, Sol `high`) this dominates text cost: section 2.2 assumes about 3K reasoning tokens per call (**UNVERIFIED**, measure in spikes S1 and S3).
- Comparison with the models we drop: `gpt-5-mini` 0.25 / 2.00, `gpt-5.4` 2.50 / 15.00, `gpt-4.1` 2.00 / 8.00 ([09](../../deployment/09-cost-and-teardown.md)). `gpt-4.1` is also **Deprecated** now (retires 2027-04-14), which supports removing it.

## 2. Role-to-model mapping

### 2.1 Mapping

Effort policy (user decision 2026-09-29, [00 Model deployments](../../deployment/00-conventions.md#model-deployments)): every `gpt-6-luna` call uses `xhigh`; `gpt-6-sol` runs at `high`, which is the ceiling (never `max`, never `xhigh` on Sol); `gpt-6-astra` is excluded by user decision.

| Role | Deployment | Model | Effort / settings | Why |
|---|---|---|---|---|
| Brief agent | `chat` | `gpt-6-luna` | `xhigh`, structured output | Cheapest GPT-6; schema-bound task |
| Copywriter (ID/EN), captions, naming | `chat` | `gpt-6-luna` | `xhigh`, verbosity `low` | Short outputs; quality lever is the Brand Kit context, not model size |
| Brand Kit extraction (logo / photo colors, tone from samples) | `chat` | `gpt-6-luna` | `xhigh` (runs once per tenant) | Needs image input; one-off |
| Brand Guardian + Slop Detector **first pass** (every iteration) | `chat` | `gpt-6-luna` | `xhigh`, image input, JSON verdict | Filters obvious fails cheaply; this is the cost lever proposed in 09 section 3.3 |
| Brand Guardian **final verdict** (approve / reject before delivery) and Slop Detector escalation | `vision-judge` | `gpt-6-sol` | `high` (ceiling) | `JUDGE_ESCALATION_MODE=always` (enterprise / bank): every run. `borderline` (UMKM default): only when the Luna first pass is within `JUDGE_BORDERLINE_MARGIN` (for example 8 rubric points) of the pass threshold or fails a hard gate (assume 30% of runs) |
| Eval judge (Foundry evaluations, golden set) | `vision-judge` | `gpt-6-sol` | `high` | Same judge as production for consistency; GPT-6 support in Foundry AI-assisted evaluators is **UNVERIFIED** (test in the eval spike) |
| Foundry prompt agent `jr-brand-agent` | `chat` | `gpt-6-luna` | `xhigh` | GPT-6 support in Agent Service is **UNVERIFIED**: Learn points to the portal catalog filter (`capabilities=agentsv2`); if absent, point the agent at `kb-model` |
| Foundry IQ KB model (query planning, answer synthesis) | `kb-model` | **`gpt-5.6-luna`** (not GPT-6) | KB retrieval effort `low` | **GPT-6 is not a supported KB model** (list ends at GPT-5.6, API `2026-08-01-preview`). `gpt-5.6-luna` is the cheapest supported current model (0.20 / 1.20 Global) |
| Fallback for `chat` (429, 5xx, timeout) | `chat-fallback` | `gpt-6-sol` | `high` | Separate deployment with its own TPM so routine traffic cannot starve `vision-judge`; different model means a separate quota pool from Luna |
| Fallback for `vision-judge` | `chat` | `gpt-6-luna` | `xhigh` | Degraded but available; flag `judge.degraded=true` on the run |

No premium judge: `gpt-6-astra` (and any `judge-premium` deployment) is excluded by user decision; the enterprise tier gets stronger judging through `JUDGE_ESCALATION_MODE=always`, not a bigger model.

Out-of-family emergency option (not deployed): if GPT-6 deployment is blocked on day 0 (quota tier gating or a regional incident), set the `chat` and `chat-fallback` model parameters to `gpt-5.6-luna` / `gpt-5.6-sol` (same capability surface, GA, retire 2028-01-11). This keeps the code unchanged because deployments are addressed by name.

### 2.2 Cost per UMKM run (1 hero + 3 code-composited channel resizes)

Same assumptions as [09 section 3.1](../../deployment/09-cost-and-teardown.md) so the numbers compare directly, plus the user effort policy (Luna `xhigh`, Sol `high`). Reasoning tokens bill as output; **ESTIMATE:** about 3K reasoning tokens per call at Luna `xhigh` and at Sol `high` (**UNVERIFIED**, measure in spikes S1 and S3). Image lines use `gpt-image-2` (price confirmed in the Retail API: image output 30.00, image input 8.00, text input 5.00 per 1M tokens; per-image token counts remain **ESTIMATE**).

| Component | Old (09) | Old USD | New assumption | New USD |
|---|---|---|---|---|
| `chat`: brief, brand kit lookup, copy ID/EN, captions | `gpt-5-mini`, 5 calls x 2.5K in / 0.8K out | 0.011 | `gpt-6-luna` `xhigh`, 5 calls: 12.5K in x 0.10 + 19K out (incl. reasoning) x 0.50 | **0.011** |
| Guardian + Slop first pass | (all on `gpt-5.4`) | | `gpt-6-luna` `xhigh`, 3.6 calls (1.8 iterations x 2) x 3K in / 3.5K out (incl. reasoning) | **0.007** |
| Guardian final verdict | `gpt-5.4`, 1.8 x 2 calls x 3K / 0.5K | 0.054 | `gpt-6-sol` `high`, 1 call x 3K in / 4K out (incl. reasoning) | **0.046** (always) / **0.014** (borderline, 30% of runs) |
| `image` drafts, final, refine edits | `gpt-image-2` | 0.113 | unchanged (2 x low 0.005, 1 x medium 0.053, 0.8 x medium edit 0.050) | 0.113 |
| KB model | `gpt-5-mini` | < 0.001 | `gpt-5.6-luna` | < 0.001 |
| Embed, Content Safety, Vision, Search, Cosmos, Blob | as 09 | 0.014 | unchanged | 0.014 |
| **Total** | | **about 0.19** | | **about 0.192 (IDR 3,440)** always-escalate; **about 0.160** borderline |

- Text, vision and platform share: about **0.079** per run with `JUDGE_ESCALATION_MODE=always`, about **0.047** with `borderline` (was 0.035 at `low` / `medium` effort).
- Range: about **0.09** (`borderline`, pass at iteration 1, no refine, no escalation; 0.14 with `always`) to about **0.43** (3 iterations, 2 refines, `high` image final, Sol verdict); was 0.10 to 0.38.
- If every Guardian and Slop call ran on Sol `high` (no Luna first pass): about 0.20 for judging alone, total about 0.34. The two-stage design is mandatory at this effort level.
- **UMKM iteration cap of 2** (expected refines 0.5 instead of 0.8, image 0.094): about **0.173** with `always`.
- **Recommended default to meet the USD 0.14 target (IDR 2,500) without breaking the model policy:** UMKM tier `JUDGE_ESCALATION_MODE=borderline` with `JUDGE_BORDERLINE_MARGIN=8` (rubric points): escalate to Sol `high` only when the Luna `xhigh` first pass is borderline or fails a hard gate (assume 30% of runs, Sol expected 0.014). With cap 2: **about USD 0.141 (IDR 2,520)**. Bank / enterprise tier: `always` (Sol `high` final verdict on every run). Choosing a cheaper image engine (section 3.4) lowers it further.
- FX: IDR 17,900 per USD, same as 09.

## 3. Image model catalog (everything deployable in Foundry today)

### 3.1 Status and placement

| Model | Version | Lifecycle / access | Retires | Global Standard in eastus2 / eastus / swedencentral | Data Zone | API surface |
|---|---|---|---|---|---|---|
| `gpt-image-2` | 2026-04-21 | GA, no form | 2027-10-21 | Y / **N** / Y | No | Azure OpenAI Images API (`/openai/v1/images/generations`, `/images/edits`), Responses image tool |
| `gpt-image-2.5-flare` | 2026-09-09 | GA | 2027-09-09 | **UNVERIFIED** (absent from region tables; Global meters and quota rows exist) | No meter | Images API (**UNVERIFIED** details; the how-to only documents the capability table) |
| `gpt-image-2.5-sunburst` | 2026-09-09 | GA | 2027-09-09 | **UNVERIFIED** (same) | No meter | Same |
| `gpt-image-1.5` | 2025-12-16 | GA in retirement schedule, **limited access preview** in how-to (ACCESS, form) | **2026-12-16** | Y / N / Y | US (eastus2), EU (swedencentral) | Images API |
| `gpt-image-1-mini` | 2025-10-06 | GA in schedule, limited access in how-to (ACCESS) | 2027-04-07 | Y / N / Y | No | Images API |
| `gpt-image-1` | 2025-04-15 | **PREVIEW**, ACCESS | **2026-10-23** | Y / N / Y | No | Excluded |
| `FLUX.2-pro` | 1 | GA | none listed | Y / Y / Y | US / EU | BFL provider API only (`/providers/blackforestlabs/v1/flux-2-pro?api-version=preview`) |
| `FLUX.2-flex` | 1 | GA | none listed | Y / Y / Y | not listed | BFL provider API only |
| `FLUX.1-Kontext-pro` | 1 | GA | none listed | Y / Y / Y | US / EU | Images API (`services.ai.azure.com/openai/v1/images/generations` and `/edits`, `api-version=preview`) or BFL API |
| `FLUX-1.1-pro` | 1 | GA | none listed | Y / Y / Y | US / EU | Images API (generate only) or BFL API |
| `MAI-Image-2.6` / `-2.6-Flash` | 2026-07-31 | **PREVIEW** | not listed | **N** / Y / Y | No | MAI API (`/mai/v1/images/generations`, `/mai/v1/images/edits`) |
| `MAI-Image-2.5` / `-Flash` / `-Pro` | 2026-06 | **PREVIEW** | **2026-10-01** (in 2 days) | N / Y / Y | No | Excluded |
| Stable Diffusion 3.5 Large, Stable Image Core / Ultra | 1 | **Retired 2026-07-31** | | | | Excluded |
| `dall-e-3` | | Retired 2026-03-04 | | | | Excluded |

Sources: [image how-to, models table](https://learn.microsoft.com/azure/foundry/openai/how-to/dall-e#models-and-capabilities), [retirement schedule](https://learn.microsoft.com/azure/foundry/openai/concepts/model-retirement-schedule), [region availability](https://learn.microsoft.com/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability), [FLUX how-to](https://learn.microsoft.com/azure/foundry/foundry-models/how-to/use-foundry-models-flux), [MAI image how-to](https://learn.microsoft.com/azure/foundry/foundry-models/how-to/use-foundry-models-mai-image).

### 3.2 Capability matrix (hackathon candidates)

| Capability | gpt-image-2 | gpt-image-2.5-flare / -sunburst | gpt-image-1.5 / 1-mini | FLUX.2-pro | FLUX.1-Kontext-pro | MAI-Image-2.6-Flash / 2.6 |
|---|---|---|---|---|---|---|
| Generate | Yes | Yes | Yes | Yes | Yes | Yes |
| Edit (image-to-image) | Yes, "improved" | Yes, sunburst "best when editing precision matters" | Yes | Yes (reference-based) | Yes (in-context, 1 image) | Yes |
| Mask (inpainting) | Yes (`mask`, alpha 0 = editable) | Yes (inpainting) | Yes | No mask parameter documented | No mask parameter documented | No mask parameter ("inpainting" named as a capability, via prompt) |
| Reference images per request | Up to 16 (each < 50 MB, PNG/JPG) | Up to 16 (**UNVERIFIED**, assumed same edit API) | Up to 16 | Up to 8 (API only, not playground) | 1 | Up to 5 |
| Transparent background | **Conflict**: how-to says "GPT-image-1 only" in one place and lists gpt-image-2 in another: **UNVERIFIED** | **UNVERIFIED** | 1.5 **UNVERIFIED**, 1-mini **UNVERIFIED** | No | No | No (PNG, no background param) |
| Sizes | Any WxH, both multiples of 16, long edge up to 3,840, aspect up to 3:1, 655,360 to 8,294,400 px | Same; above 2560x1440 experimental; aspect 1:3 to 3:1 | 1024x1024, 1024x1536, 1536x1024 only | Up to 4 MP, `width`/`height` or `aspect_ratio` | Up to 1 MP | Each edge at least 768; W x H up to 2,359,296 (2.6) |
| 1080x1080 feed | `1088x1088`, crop 4 px | same | `1024x1024`, upscale 5.5% | `1088x1088` (multiple-of-16 rule **UNVERIFIED**) | about 1024x1024, upscale 5.5% | **Native `1080x1080`** (1,166,400 px; arbitrary integers **UNVERIFIED**) |
| 1080x1920 story | `1088x1920`, crop 4 px each side | same | `1024x1536`, scale to 1280x1920, crop | `1088x1920` (2.09 MP) | about 752x1344, upscale 43% (soft) | **Native `1080x1920`** (2,073,600 px) |
| Quality knob | `low` / `medium` / `high` | `low` to `max`, `auto` | `low` / `medium` / `high` | `guidance`, `steps`, `seed` | `seed` | none documented |
| Text rendering | Good for short English; weak for Bahasa, numbers | Not stated | Weaker | FLUX.2-flex is the one marketed for text-heavy layouts | Not stated | "Accurate text rendering", 2.6 "stronger text rendering" |
| Streaming partial images | Yes (`partial_images` 0 to 3) | **UNVERIFIED** (how-to names gpt-image-1 series and gpt-image-2 only) | Yes | No | No | No |
| Latency | Typically 10 to 30 s, up to 60 s; "higher latency" | flare "fastest"; sunburst **UNVERIFIED** | 1.5 "improved latency"; 1-mini "faster" | "Higher response times" than Kontext / flex | Not stated | Flash "faster" (no numbers) |
| Output | base64 PNG/JPEG | base64 (**UNVERIFIED** format list) | base64 PNG/JPEG | URL or base64, PNG/JPEG | URL (Images API sample) or base64 | base64 PNG |
| C2PA Content Credentials | **Yes** | **UNVERIFIED** (not in provenance table) | Yes | **Yes** | Yes | **UNVERIFIED** for 2.6 (table lists 2.5 family and 2e only) |
| Built-in content filter | Yes: input and output moderation, deployment guardrail (`jr-guardrail`), photoreal minors blocked by default | Yes (Azure OpenAI) | Yes | **No**: "Foundry doesn't provide built-in content filtering for FLUX models at deployment time" | **No** | Platform classifiers mentioned; photoreal edits of minors blocked; whether `jr-guardrail` attaches is **UNVERIFIED** |
| Default rate limit | 5 images/min per deployment (how-to); quota table Tier 1 = 6, Tier 4 = 24 | **5 RPM at every tier** | 1.5: Tier 1 = 9; 1-mini: Tier 1 = 12 | 15 RPM (low tier), 30, 100 | 6 RPM | 6 RPM Tier 1, 24 Tier 4 |

Sources: image how-to (models table, edit API, streaming, quotas), [quota tiers](https://learn.microsoft.com/azure/foundry/openai/quotas-limits#quota-tiers), FLUX how-to (models, quotas, RAI), MAI how-to (parameters, quotas, RAI), [content provenance for Foundry models](https://learn.microsoft.com/azure/foundry/responsible-ai/content-safety/provenance-disclosure#what-is-currently-covered).

### 3.3 Price per image (Retail Prices API, eastus2, Global, 2026-09-29)

| Model | Meters | Per-image estimate (square about 1 MP) |
|---|---|---|
| `gpt-image-2` | text in 5.00, image in 8.00, cached image in 2.00, **image out 30.00** per 1M tokens | low about 0.005 to 0.006, medium about 0.053, high about 0.211 (**ESTIMATE**: OpenAI token counts; portrait about 1.5x) |
| `gpt-image-2.5-flare` / `-sunburst` | Same meters as gpt-image-2 (30.00 image out) | Token counts per quality level **UNVERIFIED**; `xhigh` / `max` will cost more. Plan: same as gpt-image-2 until measured |
| `gpt-image-1.5` | text in 5.00, image in 8.00, image out 32.00, text out 10.00 | low about 0.009, medium about 0.034, high about 0.13 (**ESTIMATE**, gpt-image-1 token counts) |
| `gpt-image-1-mini` | text in 2.00, image in 2.50, image out 8.00 | low about 0.002, medium about 0.0085, high about 0.033 (**ESTIMATE**) |
| `FLUX.2-pro` | 0.03 first MP + 0.015 per extra MP; reference images 0.015 per MP | 1088x1088 about 0.045; 1088x1920 about 0.06 (**ESTIMATE**: rounding of partial MP unverified) |
| `FLUX.2-flex` | 0.05 per MP (reference 0.05 per MP) | about 0.06 to 0.10 |
| `FLUX.1-Kontext-pro` / `FLUX-1.1-pro` | **0.04 per image** flat (Data Zone 0.044) | 0.04 |
| `MAI-Image-2.6-Flash` | text in 1.75, image in 2.50, **image out 19.00** per 1M tokens | Output tokens per image **UNVERIFIED**; measure |
| `MAI-Image-2.6` | text in 5.00, image in 8.00, **image out 38.00** per 1M tokens | **UNVERIFIED** |

### 3.4 Per-run cost by image engine (UMKM default pattern: 2 low drafts, 1 medium final, 0.8 refine edits; run USD = image + 0.079 with `JUDGE_ESCALATION_MODE=always`, image + about 0.047 with `borderline`)

| Engine | Image USD | Run USD `always` (IDR) | Run USD `borderline` (IDR) | vs 0.14 target |
|---|---|---|---|---|
| `gpt-image-2` | 0.113 | **0.192** (3,440) | **0.160** (2,860) | Above; with iteration cap 2 (image 0.094): 0.173 `always`, **0.141** `borderline` (recommended UMKM default) |
| `gpt-image-2.5-flare` | about 0.113 (**UNVERIFIED** tokens) | about 0.19 (3,440) | about 0.16 (2,860) | Same as `gpt-image-2` until measured |
| `gpt-image-1.5` | about 0.089 | about 0.168 (3,010) | about 0.136 (2,430) | Under only with `borderline`; ACCESS and retires 2026-12-16 |
| `gpt-image-1-mini` | about 0.023 | about 0.102 (1,830) | about 0.070 (1,250) | Well under, but ACCESS and fixed sizes |
| `FLUX.2-pro` | about 0.185 (no `low` tier for drafts, plus Content Safety on every draft) | about 0.264 (4,730) | about 0.232 (4,150) | Above; use for style, not economy |
| `FLUX.1-Kontext-pro` | about 0.152 | about 0.231 (4,130) | about 0.199 (3,560) | Above |
| `MAI-Image-2.6-Flash` | **UNVERIFIED** | **UNVERIFIED** | **UNVERIFIED** | Measure in spike |

## 4. Selectable image engine: design

### 4.1 UX

- **Per run:** "Image engine" select on the Create screen, pre-filled with the tenant default. Each option shows a label in Bahasa Indonesia, a speed badge, capability badges (for example "Edit presisi", "Referensi produk", "Preview"), and the **estimated cost for this run in IDR** computed from the planned channels, quality and iteration cap. A tooltip explains when the workflow will use the composite path instead of model edits.
- **Per tenant:** `tenants/{id}.settings.imageEngineDefault` and `settings.imageEnginesAllowed` (subset of the tier allowlist), editable by the tenant admin. The run document stores `imageEngine`, `imageEngineRequested`, `imageEngineFallbackFrom`.
- **Fallback consent:** tenant setting `imageAutoFallback` (default `true` for UMKM): if the chosen engine is throttled beyond a wait budget, the run switches to the next allowed engine and the SSE stream emits `image.engine_switched` with the new cost estimate.

### 4.2 Provider abstraction

```python
from typing import AsyncIterator, Literal, Protocol
from pydantic import BaseModel

class ImageCapabilities(BaseModel):
    engine_id: str                      # "gpt-image-2", "flux-2-pro", ...
    provider: Literal["aoai", "bfl", "mai"]
    deployment: str                     # "image-gpt2"
    resource: str                       # "ai-jr-eus2-*" or "ai-jr-eus-*"
    preview: bool
    generate: bool
    edit: bool
    mask: bool
    max_reference_images: int           # 0 = text-to-image only
    transparent_background: Literal["yes", "no", "unverified"]
    size_mode: Literal["multiple_of_16", "fixed", "pixel_budget"]
    fixed_sizes: list[tuple[int, int]] = []
    min_edge: int = 0
    max_pixels: int
    max_aspect: float = 3.0
    quality_levels: list[str] = []
    streaming_partials: bool
    builtin_content_filter: bool
    c2pa: Literal["yes", "unverified"]
    rpm: int

class ImageEvent(BaseModel):
    kind: Literal["partial", "final"]
    png_bytes: bytes
    usage: dict | None = None           # tokens or MP, for cost reconciliation

class ImageProvider(Protocol):
    def capabilities(self) -> ImageCapabilities: ...
    def plan_size(self, target_w: int, target_h: int) -> tuple[int, int]: ...
    def estimate_cost(self, plan: "RenderPlan") -> float: ...
    def generate(self, prompt: str, size: tuple[int, int], quality: str | None) -> AsyncIterator[ImageEvent]: ...
    def edit(self, prompt: str, images: list[bytes], mask: bytes | None,
             size: tuple[int, int]) -> AsyncIterator[ImageEvent]: ...
```

Adapters: `AoaiImagesProvider` (OpenAI SDK, v1 endpoint, Entra token; covers gpt-image-* and, with `base_url` on `services.ai.azure.com`, FLUX.1-Kontext-pro / FLUX-1.1-pro), `BflProvider` (JSON POST to the BFL provider route, handles URL or base64 results), `MaiProvider` (JSON for generate, multipart for edit). All use `DefaultAzureCredential` with scope `https://cognitiveservices.azure.com/.default` and the api identity `id-jr-api` (needs **Cognitive Services User** or **Cognitive Services OpenAI User** on `ai-jr-eus-*` too when MAI is enabled).

### 4.3 How the workflow adapts to capabilities

| Capability missing | Workflow behavior |
|---|---|
| `mask = false` (FLUX, MAI) | Guardian "fix only region X" becomes: regenerate the background only with the product cutout from `cutouts` as reference (if `max_reference_images > 0`), else **composite-in-code**: generate a clean scene with reserved negative space, then Pillow places the segmented product and logo |
| `max_reference_images = 0` (FLUX-1.1-pro) | Always composite-in-code for product fidelity; references used only as prompt text |
| `max_reference_images` below needed | Priority order: product cutout, style reference, mascot |
| `size_mode = fixed` (1.5, 1-mini) | Nearest fixed size, then scale and crop (rules in [10](10-foundry-image-models.md#channel-sizes-how-to-get-them)) |
| `size_mode = pixel_budget` (MAI, FLUX) | Request the exact target when within budget, else the largest same-aspect size, then scale |
| `streaming_partials = false` | SSE emits synthetic progress events (`art.progress` every 3 s) instead of partial images |
| `builtin_content_filter = false` (FLUX) | **Mandatory** Azure AI Content Safety image analysis on every generated image (drafts included) before storage or display; prompt screening with Prompt Shields and blocklists before the call |
| `c2pa = unverified` | Same provenance path as today: keep raw output in `raw-generations`, write IPTC `DigitalSourceType = trainedAlgorithmicMedia` into composed files, record lineage in Cosmos |
| `preview = true` (MAI) | Hidden unless `IMAGE_ALLOW_PREVIEW_MODELS=true` and the tenant opted in; labeled "Eksperimental" |
| `transparent_background != yes` | Cutouts always via the segmentation path (`cutouts` container), never via the model |

### 4.4 Allowlist per tier

| Tier | Allowed engines | Default | Quality cap | Iteration cap |
|---|---|---|---|---|
| UMKM (`t-umkm-busari`) | `gpt-image-2`, `gpt-image-2.5-flare`, `flux-2-pro`; plus `gpt-image-1-mini` if deployable | `gpt-image-2` (switch to `gpt-image-1-mini` for "Hemat" if access is granted) | `medium` final, `low` drafts | 2 |
| Enterprise / bank (`t-bank-nusantara-prima`) | All enabled engines including `gpt-image-2.5-sunburst` and `mai-image-2.6-flash` (if preview allowed) | `gpt-image-2` | `high` final | 3 |

### 4.5 Rate limiting, quota, cost display, telemetry

- **Per-engine limiter** in `ca-jr-api` (single replica, so in-memory is fine): token bucket at the deployment RPM plus an `asyncio.Semaphore` for concurrency (3). Config from `IMAGE_RATE_LIMITS_RPM`. On 429: honor `retry-after`, jittered backoff, 2 retries, then the fallback order if the tenant allows it.
- **Quota check at start-up:** read `az cognitiveservices usage list` values in the preprovision hook (existing pattern in 03) for every enabled image deployment; refuse to enable an engine whose capacity is 0.
- **Cost before run:** `estimate_cost(plan)` per engine from a static price table in code (seeded from section 3.3), multiplied by planned drafts, finals and the iteration cap; shown in IDR next to each option and stored on the run as `costEstimateUsd`. After the run, reconcile with returned `usage` (Azure OpenAI) or MP count (FLUX) into `jagarupa.cost_usd_est_total`.
- **Telemetry (OpenTelemetry span attributes on every image call):** `image.model` (for example `gpt-image-2`), `image.engine_id`, `image.provider` (`aoai` / `bfl` / `mai`), `image.deployment`, `image.region`, `image.operation` (`generate` / `edit`), `image.quality`, `image.size_requested`, `image.size_delivered`, `image.reference_count`, `image.masked`, `image.fallback_from`, `image.cost_usd_est`, `image.throttled` (bool), plus `gen_ai.usage.*` when available. Text calls keep `gen_ai.request.model` (`gpt-6-luna`, `gpt-6-sol`, `gpt-5.6-luna`) and add `gen_ai.request.reasoning_effort`.

### 4.6 Recommended shortlist for the hackathon

| Option (UI label) | Engine | Deployment | Resource / region | Status | Why include |
|---|---|---|---|---|---|
| **Standar (default)** | `gpt-image-2` | `image-gpt2` | `ai-jr-eus2-*` / eastus2 | GA | Every feature the workflow uses (mask, 16 refs, exact sizes, streaming, C2PA, built-in filter) |
| Cepat | `gpt-image-2.5-flare` | `image-flare` | `ai-jr-eus2-*` / eastus2 (**UNVERIFIED**, try on day 0) | GA | "Fastest high-quality everyday"; same token prices; fixed 5 RPM |
| Gaya alternatif | `FLUX.2-pro` | `image-flux` | `ai-jr-eus2-*` / eastus2 | GA | Different look, 8 references, higher RPM (15); needs Content Safety on every output |
| Eksperimental (opt-in) | `MAI-Image-2.6-Flash` | `image-mai` | `ai-jr-eus-*` / **eastus** (not in eastus2) | **PREVIEW** | Microsoft first-party, native 1080x1920, strong text rendering; demo of provider flexibility |
| Premium (enterprise only, optional) | `gpt-image-2.5-sunburst` | `image-sunburst` | eastus2 (**UNVERIFIED**) | GA | Editing precision for bank assets |

**Separate AI resources / regions:** only MAI needs another resource: deploy `image-mai` into the existing Vision account `ai-jr-eus-*` (East US) and replicate `jr-guardrail` there, as 00 already allows. All other engines live in `ai-jr-eus2-*`. No Sweden Central model account is needed.

## 5. Required changes (proposals; this file changes nothing else)

### 5.1 Model deployments (replaces the table in 00)

| Deployment | Model (version) | Resource | Type | Capacity proposal | Deploy by default |
|---|---|---|---|---|---|
| `chat` | `gpt-6-luna` (2026-09-22) | `ai-jr-eus2-*` | GlobalStandard (`textModelSku` switch to DataZoneStandard for pilot) | 200K TPM | Yes |
| `vision-judge` | `gpt-6-sol` (2026-09-22) | `ai-jr-eus2-*` | GlobalStandard | 150K TPM | Yes |
| `chat-fallback` | `gpt-6-sol` (2026-09-22) | `ai-jr-eus2-*` | GlobalStandard | 100K TPM | Yes (replaces `gpt-4.1`) |
| `kb-model` (new) | `gpt-5.6-luna` (2026-07-09) | `ai-jr-eus2-*` | GlobalStandard | 50K TPM | Yes (Foundry IQ KB `kb-brand` points here instead of `chat`) |
| `embed` | `text-embedding-3-large` (1) | `ai-jr-eus2-*` | GlobalStandard | unchanged | Yes |
| `image-gpt2` (renamed from `image`) | `gpt-image-2` (2026-04-21) | `ai-jr-eus2-*` | GlobalStandard | 5 req/min (raise after quota grant) | Yes |
| `image-flare` (new) | `gpt-image-2.5-flare` (2026-09-09) | `ai-jr-eus2-*` | GlobalStandard | 5 req/min | `JR_DEPLOY_IMAGE_FLARE=true` |
| `image-sunburst` (new) | `gpt-image-2.5-sunburst` (2026-09-09) | `ai-jr-eus2-*` | GlobalStandard | 5 req/min | `false` |
| `image-flux` (new) | `FLUX.2-pro` (1) | `ai-jr-eus2-*` | GlobalStandard | 1 unit (15 RPM low tier) | `JR_DEPLOY_IMAGE_FLUX=true` |
| `image-kontext` (optional) | `FLUX.1-Kontext-pro` (1) | `ai-jr-eus2-*` | GlobalStandard | 1 unit (6 RPM) | `false` |
| `image-mini` (optional) | `gpt-image-1-mini` (2025-10-06) | `ai-jr-eus2-*` | GlobalStandard | 5 req/min | `false` (ACCESS) |
| `image-gpt15` (renamed from `image-fallback`) | `gpt-image-1.5` (2025-12-16) | `ai-jr-eus2-*` | GlobalStandard | 5 req/min | `false` (ACCESS, retires 2026-12-16) |
| `image-mai` | `MAI-Image-2.6-Flash` (2026-07-31) | `ai-jr-eus-*` | GlobalStandard | 1 unit (6 RPM Tier 1) | `JR_DEPLOY_IMAGE_MAI=true` (renamed from `JR_DEPLOY_MAI_FALLBACK`) |

Removed: `gpt-5.4`, `gpt-5-mini`, `gpt-4.1` deployments. No `gpt-6-astra` deployment (excluded by user decision 2026-09-29).

### 5.2 App settings for `ca-jr-api` (extends [04](../../deployment/04-identity-rbac-config-secrets.md))

| Setting | Value | Source |
|---|---|---|
| `AOAI_DEPLOYMENT_CHAT` | `chat` | unchanged name, now Luna |
| `AOAI_DEPLOYMENT_VISION_JUDGE` | `vision-judge` | unchanged name, now Sol |
| `AOAI_DEPLOYMENT_CHAT_FALLBACK` | `chat-fallback` | unchanged name, now Sol |
| `AOAI_DEPLOYMENT_KB_MODEL` | `kb-model` | new |
| `CHAT_REASONING_EFFORT` | `xhigh` | new (every Luna call) |
| `JUDGE_REASONING_EFFORT` | `high` | new (Sol ceiling; api rejects anything above `high` for Sol, never `max`) |
| `FALLBACK_REASONING_EFFORT` | `high` | new (`chat-fallback` on Sol) |
| `GUARDIAN_FIRST_PASS_DEPLOYMENT` | `chat` | new (two-stage Guardian) |
| `JUDGE_ESCALATION_MODE` | `borderline` (UMKM tenants, default) or `always` (enterprise / bank tenants) | new; per-tenant override |
| `JUDGE_BORDERLINE_MARGIN` | `8` (rubric points around the pass threshold that trigger Sol) | new (replaces the proposed `GUARDIAN_ESCALATION_MARGIN`) |
| `IMAGE_MODELS_ENABLED` | `gpt-image-2,gpt-image-2.5-flare,flux-2-pro,mai-image-2.6-flash` (only engines actually deployed) | azd (from `JR_DEPLOY_IMAGE_*`) |
| `IMAGE_MODEL_DEFAULT` | `gpt-image-2` | azd `JR_IMAGE_MODEL_DEFAULT` |
| `IMAGE_MODELS_ALLOWED_UMKM` | `gpt-image-2,gpt-image-2.5-flare,flux-2-pro` | lit |
| `IMAGE_MODELS_ALLOWED_ENTERPRISE` | `*` (all enabled) | lit |
| `IMAGE_MODEL_FALLBACK_ORDER` | `gpt-image-2,gpt-image-2.5-flare,flux-2-pro,mai-image-2.6-flash` | lit |
| `IMAGE_ALLOW_PREVIEW_MODELS` | `false` (set `true` for the demo if MAI is shown) | azd |
| `IMAGE_AUTO_FALLBACK` | `true` | lit |
| `IMAGE_DEPLOYMENTS` | JSON map, for example `{"gpt-image-2":"image-gpt2","gpt-image-2.5-flare":"image-flare","flux-2-pro":"image-flux","mai-image-2.6-flash":"image-mai"}` | azd output |
| `IMAGE_ENDPOINTS` | JSON map engine to endpoint (`https://ai-jr-eus2-*.openai.azure.com/openai/v1/`, `https://ai-jr-eus2-*.api.cognitive.microsoft.com`, `https://ai-jr-eus-*.services.ai.azure.com`) | azd output |
| `IMAGE_RATE_LIMITS_RPM` | `gpt-image-2=5,gpt-image-2.5-flare=5,flux-2-pro=15,mai-image-2.6-flash=6` (replaces `IMAGE_RATE_LIMIT_RPM`) | azd |
| Removed | `AOAI_DEPLOYMENT_IMAGE`, `AOAI_DEPLOYMENT_IMAGE_FALLBACK`, `VISION_DEPLOYMENT_IMAGE_MAI` (superseded by the maps) | |

azd / Bicep parameters: `JR_IMAGE_MODEL_DEFAULT`, `JR_DEPLOY_IMAGE_FLARE`, `JR_DEPLOY_IMAGE_SUNBURST`, `JR_DEPLOY_IMAGE_FLUX`, `JR_DEPLOY_IMAGE_KONTEXT`, `JR_DEPLOY_IMAGE_MINI`, `JR_DEPLOY_IMAGE_GPT15`, `JR_DEPLOY_IMAGE_MAI`, `JR_IMAGE_GPT2_CAPACITY` (renamed from `JR_IMAGE_CAPACITY`), `JR_CHAT_CAPACITY`, `JR_JUDGE_CAPACITY`.

### 5.3 Docs to update after approval

| Doc | Change |
|---|---|
| [00-conventions](../../deployment/00-conventions.md) | Deployment table from 5.1; `image-mai` becomes an engine, not a fallback |
| [03-infrastructure-as-code](../../deployment/03-infrastructure-as-code.md) | Loop over an `imageEngines` array param; GPT-6 model names and versions; `kb-model`; FLUX and MAI use `model.format` `Black Forest Labs` / `Microsoft` (**UNVERIFIED** exact format string for FLUX) |
| [04-identity-rbac-config-secrets](../../deployment/04-identity-rbac-config-secrets.md) | Settings from 5.2; RBAC for `id-jr-api` on `ai-jr-eus-*` when MAI is enabled |
| [05-deployment-runbook](../../deployment/05-deployment-runbook.md), [07-verification](../../deployment/07-verification-and-smoke-tests.md) | New `azd env set` flags; smoke test one generate per enabled engine; GPT-6 quota check |
| [08-observability](../../deployment/08-observability-and-operations.md) | `image.model` attribute, per-engine throttling alert, fallback runbook uses `IMAGE_MODEL_FALLBACK_ORDER` |
| [09-cost-and-teardown](../../deployment/09-cost-and-teardown.md) | Price table (GPT-6, gpt-image-2 now in Retail API, FLUX, MAI); per-run 0.192 (`always`) / 0.141 (`borderline` + cap 2); reasoning tokens as output; per-engine table |
| [10-foundry-image-models](10-foundry-image-models.md) | gpt-image-2 price confirmed; 2.5 quota fixed at 5 RPM; FLUX provenance now documented; MAI-Image-2.5 retiring 2026-10-01 |
| [11-foundry-iq](11-foundry-iq.md) | KB model = `kb-model` (`gpt-5.6-luna`), GPT-6 unsupported |
| [21-region-placement](21-region-placement.md) | Matrix rows for GPT-6 and gpt-image-2.5 |

## Decisions and open questions

- **Decision (user, 2026-09-29):** `chat` = `gpt-6-luna` at `xhigh` on every call, `vision-judge` = `gpt-6-sol` at `high`, `chat-fallback` = `gpt-6-sol` at `high`; Sol `high` is the ceiling (never `max`, never `xhigh` on Sol); `gpt-6-astra` excluded by user decision (no `judge-premium`). Two-stage Guardian (Luna first pass, Sol final verdict).
- **Decision (proposed):** keep `locationAi = eastus2`; Global Standard for the hackathon, Data Zone US via `textModelSku` for a pilot. No change to [21](21-region-placement.md).
- **Decision (forced by docs):** Foundry IQ KB model stays outside GPT-6: `kb-model` = `gpt-5.6-luna`. This is the only deviation from "GPT-6 for all roles".
- **Decision (proposed):** image engine is a per-run choice with a tenant default; default `gpt-image-2`; shortlist flare, FLUX.2-pro, MAI-Image-2.6-Flash (opt-in preview); sunburst for enterprise.
- **Decision (proposed, recommended default):** UMKM tier `JUDGE_ESCALATION_MODE=borderline` (`JUDGE_BORDERLINE_MARGIN=8`) plus iteration cap 2 to land at about USD 0.141 per run; enterprise / bank tier `always` (about USD 0.192 per run with `gpt-image-2`, before enterprise quality settings).
- Open Q1: which quota tier is the hackathon subscription? (Decides the image RPM: Tier 1 gpt-image-2 = 6.)
- Open Q2: does `gpt-image-2.5-flare` / `-sunburst` deploy in eastus2, and what are its real output tokens per quality level? (Region tables silent.)
- Open Q3: does Foundry Agent Service accept GPT-6 for the prompt agent `jr-brand-agent`, and do Foundry AI-assisted evaluators accept GPT-6 as judge?
- Open Q4: is `temperature` accepted by Sol / Luna (feature table says yes, parameter note says only Astra, which is excluded by user decision)?
- Open Q9: real reasoning tokens per call at Luna `xhigh` and Sol `high` (assumed 3K), and the share of UMKM runs that hit the borderline band (assumed 30%); measure in S1 and S3.
- Open Q5: does `jr-guardrail` attach to MAI and FLUX deployments, or only to Azure OpenAI deployments?
- Open Q6: `gpt-image-1-mini` access in our subscription (retirement schedule says GA, how-to says limited access). If deployable, it is the obvious UMKM "Hemat" engine (about USD 0.058 per run).
- Open Q7: MAI-Image-2.6-Flash tokens per image and whether arbitrary integer sizes (1080x1920) are accepted.
- Open Q8: will the judges accept showing a PREVIEW engine (MAI) in the demo, or keep it behind the flag?

## Risks

- **Brand-new models:** Sol and Luna are 7 days old. Learn pages disagree (highlights table, quota caveat, sampling params). Behavior and prices may shift; pin versions and keep the out-of-family `gpt-5.6-*` switch ready.
- **Foundry IQ gap:** GPT-6 unsupported as KB model today; if the team points the KB at `chat`, KB creation or queries fail.
- **`xhigh` latency and reasoning-token cost:** Luna at `xhigh` on every call (and Sol at `high`) raises latency per call and output-billed reasoning tokens; the 3K-per-call figure is **UNVERIFIED**. A 2x miss moves the UMKM run from about 0.141 to about 0.17. Measure first-pass latency and tokens in spikes S3 and S1; keep the borderline escalation and iteration cap; the user policy forbids lowering Luna below `xhigh`, so the levers are fewer calls, shorter prompts (cached brand kit prefix) and the image engine.
- **Image quota:** `gpt-image-2.5-*` fixed at 5 RPM at every tier; `gpt-image-2` 5 to 6 at low tiers. Three channels x iterations can still throttle; the per-engine limiter and fallback order are required, not optional.
- **Multi-provider complexity:** three API surfaces (Azure OpenAI Images, BFL, MAI), two response formats (URL vs base64), different size rules. Budget about half a day for adapters and contract tests; ship the default engine first.
- **FLUX safety gap:** no built-in content filter; missing a Content Safety call on a draft would show unfiltered output. Enforce in the provider base class.
- **Preview and retirement churn:** MAI-Image-2.5 family retires 2026-10-01 (do not select it), MAI-2.6 is PREVIEW, `gpt-image-1` retires 2026-10-23, `gpt-image-1.5` 2026-12-16.
- **Provenance gaps:** C2PA not documented for `gpt-image-2.5-*` or MAI-2.6; our provenance record and IPTC tagging must not depend on the model manifest.
- **Cost estimates:** per-image token counts remain estimates for every token-billed engine; the UI cost preview can be off by 2x until spike measurements replace the table.
- **Residency:** unchanged from 21: all model inference outside Indonesia; MAI adds East US processing for images.

## Sources

- Foundry Models sold by Azure, GPT-6 section and model highlights: https://learn.microsoft.com/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure#gpt-6
- Azure OpenAI reasoning models (availability, GPT-6 feature table, reasoning effort, unsupported parameters): https://learn.microsoft.com/azure/foundry/openai/how-to/reasoning
- Region availability for Foundry Models sold by Azure (Global, Data Zone, Regional, provisioned): https://learn.microsoft.com/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability
- Azure OpenAI quotas and limits, quota tiers: https://learn.microsoft.com/azure/foundry/openai/quotas-limits#quota-tiers
- PTU sizing (GPT-6 normalized token pricing, latency targets, gpt-image-2 PTU): https://learn.microsoft.com/azure/foundry/openai/how-to/provisioned-throughput-sizing
- Priority processing: https://learn.microsoft.com/azure/foundry/openai/concepts/priority-processing
- Model retirement schedule: https://learn.microsoft.com/azure/foundry/openai/concepts/model-retirement-schedule
- Create a knowledge base in Azure AI Search (supported KB models): https://learn.microsoft.com/azure/search/agentic-retrieval-how-to-create-knowledge-base
- Foundry Agent Service limits, quotas, and regional support: https://learn.microsoft.com/azure/foundry/agents/concepts/limits-quotas-regions
- Azure OpenAI image generation how-to (models table, edit API, streaming, quotas, transparency): https://learn.microsoft.com/azure/foundry/openai/how-to/dall-e
- Deploy and use FLUX models in Microsoft Foundry: https://learn.microsoft.com/azure/foundry/foundry-models/how-to/use-foundry-models-flux
- Deploy and use MAI image models in Microsoft Foundry (preview): https://learn.microsoft.com/azure/foundry/foundry-models/how-to/use-foundry-models-mai-image
- Content provenance for Foundry models: https://learn.microsoft.com/azure/foundry/responsible-ai/content-safety/provenance-disclosure
- Azure Retail Prices API (queried 2026-09-29, eastus2, `serviceName eq 'Foundry Models'`; meters "Azure OpenAI GPT6", "Azure OpenAI Media", "Azure BFL Flux Models", "MAI Models", "Azure OpenAI GPT5"): https://prices.azure.com/api/retail/prices
- Azure OpenAI pricing page (short/long context thresholds): https://azure.microsoft.com/pricing/details/azure-openai/
- Third-party, **UNVERIFIED**, used only for the long-context threshold and gpt-image-2 per-image token estimates: https://www.azurespeed.com/AzureAiModelPricing/Models/openai-gpt-6-luna , https://costgoat.com/pricing/openai-images
- Internal: [10](10-foundry-image-models.md), [11](11-foundry-iq.md), [21](21-region-placement.md), [00](../../deployment/00-conventions.md), [09](../../deployment/09-cost-and-teardown.md)
